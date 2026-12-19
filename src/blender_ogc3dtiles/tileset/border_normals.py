"""Normals that agree across the borders of neighbouring tiles.

A tile without normals has them worked out from its own triangles, so a vertex on its border is shaded from the half
of the surface that the tile holds, and its neighbour shades the same place from the other half: a line shows under a
raking light. Here both sides get the normal of the whole surface around the vertex.

* ``prepare`` runs in the load thread: the tile's border vertices (on an edge that has one face, and on no sharp
  edge), where they are on Earth, and the sum of the face normals around each, in Earth's axes.
* ``Registry.add`` runs there too: the tile is matched with the tiles already known by the place of its border
  vertices, and both sides of a match add the other's sum to their own. Blender's main thread only writes the
  result (``flush``, once per step of the stream, for the tiles that are built).

Tiles meet in two ways, and both are handled:

* a shared border (rusty-tiles, most tilers that cut one mesh): both tiles hold the same vertices along it. The
  two sums are added: the normal of the whole surface around the vertex.
* an overlap (RealityCapture): each tile runs a few triangles into its neighbour, with triangles of its own, so
  no vertex is shared; a tile's border vertex lies on the neighbour's surface, away from the neighbour's border.
  It takes the normal the neighbour has there, from the neighbour's inner vertices nearby (``table``: their
  normals summed per cell of a grid about one and a half border edges wide).

Only neighbours of about the same size are matched: a tile and its own parent share border vertices too, and cover
the same ground. Two sides that meet at more than the sharp angle stay apart: a real corner on a border. A tile that
leaves is forgotten, and its neighbours keep the normals they have: the surface is still there.

No bpy here: ``io`` writes what ``flush`` returns.
"""
from __future__ import annotations

import threading
import time

import numpy as np

GRID = 1e-3                 # metres: two border vertices are the same place when they round to the same millimetre
SIZE_RATIO = 1.67           # neighbours: radii within this ratio (a parent has twice its child's)
APART = 1.05                # ... and neither centre inside the other: further apart than this many times the
#                             larger of the two distances from a tile's centre to its nearest border vertex
UNBUILT_S = 120.0           # a tile made ready and not built after this long is forgotten
MAX_VERTS = 20000           # a tile with more border vertices than this is left alone (a soup, a cloud of shards)
MIN_OVERLAP = 8             # fewer border vertices than this on a neighbour's surface: a touch, not an overlap
CELL_EDGES = 1.5            # the grid of a tile's inner normals: cells this many border edges wide (a power of 2 mm)

_MIX = np.array((73856093, 19349663, 83492791), dtype=np.int64)
_BLOCK = np.array([(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)], dtype=np.int64)


def _near(points, b):
    """For ECEF ``points`` (n, 3): tile ``b``'s inner normals around each, from the 8 grid cells about it and
    weighted by how near each cell is (as an image is read between its pixels). Zero where ``b`` has no inner
    vertex within a cell of the point: the point is not on ``b``'s surface, or is past its border."""
    keys = b["table_keys"]
    out = np.zeros((len(points), 3))
    if keys is None or not len(keys) or not len(points):
        return out
    g = points / b["cell_m"] - 0.5
    base = np.floor(g)
    frac = g - base
    base = base.astype(np.int64)
    for off in _BLOCK:
        k = ((base + off) * _MIX).sum(axis=1)
        at = np.searchsorted(keys, k)
        at[at == len(keys)] = 0
        hit = keys[at] == k
        w = np.where(off == 1, frac[hit], 1.0 - frac[hit]).prod(axis=1)
        out[hit] += b["table_sum"][at[hit]] * w[:, None]
    return out


def prepare(V, F, edges, corner_edge, sharp_edge, M, sharp_deg: float = 50.0):
    """What the registry needs of one tile, or None when it has no border to join.

    ``V`` (n, 3) float32 in the tile's own space, ``F`` (m, 3), ``edges`` / ``corner_edge`` / ``sharp_edge`` as
    ``native_mesh._topology`` leaves them, ``M`` the tile's own space to ECEF (4 x 4, float64)."""
    if V is None or F is None or edges is None or corner_edge is None or not len(F) or not len(edges):
        return None
    F = np.asarray(F).reshape(-1, 3)
    n_v = len(V)
    edges = np.asarray(edges)
    uses = np.bincount(corner_edge, minlength=len(edges))
    rim = np.zeros(n_v, dtype=bool)
    rim[edges[uses == 1].ravel()] = True
    on_sharp = np.zeros(n_v, dtype=bool)
    if sharp_edge is not None and len(sharp_edge) == len(edges):
        on_sharp[edges[np.asarray(sharp_edge, dtype=bool)].ravel()] = True
    verts = np.flatnonzero(rim & ~on_sharp)
    if not len(verts) or len(verts) > MAX_VERTS:
        return None
    M = np.asarray(M, dtype=np.float64).reshape(4, 4)
    R = M[:3, :3]
    scale = float(np.cbrt(abs(np.linalg.det(R)))) or 1.0
    R = R / scale                                    # a rotation: tiles are not sheared
    # the sum of the face normals (twice their area) around each vertex
    Vd = np.asarray(V, dtype=np.float64)
    fn = np.cross(Vd[F[:, 1]] - Vd[F[:, 0]], Vd[F[:, 2]] - Vd[F[:, 0]])
    vn = np.zeros((n_v, 3))
    for k in range(3):
        for axis in range(3):
            vn[:, axis] += np.bincount(F[:, k], weights=fn[:, axis], minlength=n_v)
    slot = np.full(n_v, -1, dtype=np.int64)
    slot[verts] = np.arange(len(verts))
    corner_slot = slot[F.ravel()]
    corners = np.flatnonzero(corner_slot >= 0)
    corner_slot = corner_slot[corners]
    world = Vd[verts] @ M[:3, :3].T + M[:3, 3]
    cell = np.rint(world / GRID).astype(np.int64)
    keys = (cell * _MIX).sum(axis=1)                 # wraps: a hash, checked against the place itself on a match
    centre = Vd.mean(axis=0) @ M[:3, :3].T + M[:3, 3]
    mid = Vd.mean(axis=0)
    radius = float(np.sqrt(((Vd - mid) ** 2).sum(axis=1).max())) * scale
    inner = float(np.sqrt(((Vd[verts] - mid) ** 2).sum(axis=1).min())) * scale
    # the inner vertices' normals on a grid, for a neighbour that overlaps this tile without sharing its vertices
    be = edges[uses == 1]
    edge_m = float(np.median(np.sqrt(((Vd[be[:, 0]] - Vd[be[:, 1]]) ** 2).sum(axis=1)))) * scale
    cell_m = GRID * 2.0 ** np.ceil(np.log2(max(CELL_EDGES * edge_m, 2 * GRID) / GRID))
    table_keys = table_sum = None
    inside = np.flatnonzero(~rim & ~on_sharp)
    if len(inside):
        ci = np.floor((Vd[inside] @ M[:3, :3].T + M[:3, 3]) / cell_m).astype(np.int64)
        table_keys, inv = np.unique((ci * _MIX).sum(axis=1), return_inverse=True)
        ni = vn[inside] @ R.T
        table_sum = np.stack([np.bincount(inv, weights=ni[:, a], minlength=len(table_keys)) for a in range(3)],
                             axis=1).astype(np.float32)
    return {
        "keys": keys, "cell": cell, "acc": vn[verts] @ R.T, "rot": R, "corners": corners.astype(np.int64),
        "corner_slot": corner_slot, "n_corners": int(F.size), "centre": centre, "radius": radius, "inner": inner,
        "cos": float(np.cos(np.radians(sharp_deg))), "cell_m": float(cell_m), "table_keys": table_keys,
        "table_sum": table_sum,
    }


class _Tile:
    __slots__ = ("key", "name", "b", "total", "merged", "near", "near_hit", "seen", "out", "born", "bucket")

    def __init__(self, key, b):
        self.key, self.name, self.b = key, None, b
        self.total = b["acc"].copy()                 # own sum, plus each neighbour's
        self.merged = np.zeros(len(b["keys"]), dtype=bool)
        self.near = np.zeros_like(b["acc"])          # an overlapping neighbour's normals at this tile's border
        self.near_hit = np.zeros(len(b["keys"]), dtype=bool)
        self.seen = set()                            # neighbours already added (one that leaves and comes back)
        self.out = None                              # (corner numbers, normals): what the main thread writes
        self.born = time.monotonic()
        self.bucket = None


def _bucket(centre, level):
    cell = 8.0 * 2.0 ** level
    return level, int(centre[0] // cell), int(centre[1] // cell), int(centre[2] // cell)


_AROUND = [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)]


class Registry:
    """``add`` is called by the load threads, so that the matching and its numpy stay off Blender's main thread
    (a numpy call there waits for the load threads to give Python's lock back); ``built``, ``remove`` and ``flush``
    by the main thread. One lock around all of them."""

    def __init__(self):
        self.lock = threading.Lock()
        self.tiles: dict = {}                        # tile key -> _Tile
        self.buckets: dict = {}                      # (size class, cell) -> keys of the tiles centred there
        self.dirty: set = set()
        self.stats = {"tiles": 0, "matched": 0, "written": 0}

    def clear(self) -> None:
        with self.lock:
            self.tiles.clear()
            self.buckets.clear()
            self.dirty.clear()
            self.stats = {"tiles": 0, "matched": 0, "written": 0}

    def _neighbours(self, a, b) -> bool:
        ra, rb = a.b["radius"], b.b["radius"]
        small = min(ra, rb)
        if small <= 0 or max(ra, rb) > SIZE_RATIO * small:
            return False
        d = a.b["centre"] - b.b["centre"]
        d2 = float(d @ d)
        return (APART * max(a.b["inner"], b.b["inner"])) ** 2 < d2 <= (ra + rb) ** 2      # ... and they touch

    def _take(self, t, o, free, shared: int = 0) -> int:
        """``t``'s border vertices marked ``free`` take ``o``'s inner normals where ``o`` has some at their place,
        unless the two surfaces meet there at more than the sharp angle. How many did: none when they are no
        more than the ``shared`` vertices of the two tiles, or fewer than ``MIN_OVERLAP`` (two tiles that only
        touch: a custom normal attribute on a mesh for a vertex or two is not worth its cost)."""
        if o.b["table_keys"] is None:
            return 0
        slots = np.flatnonzero(free)
        at = t.b["cell"][slots] * GRID
        d = at - o.b["centre"]
        inside = np.einsum("ij,ij->i", d, d) <= o.b["radius"] ** 2      # most of a border faces other tiles
        slots, at = slots[inside], at[inside]
        if not len(slots):
            return 0
        got = _near(at, o.b)
        own = t.b["acc"][slots]
        dot = np.einsum("ij,ij->i", own, got)
        size = np.einsum("ij,ij->i", got, got)
        ok = (size > 0) & (dot > t.b["cos"] * np.sqrt(np.einsum("ij,ij->i", own, own) * size))
        if int(ok.sum()) <= max(shared, MIN_OVERLAP - 1):
            return 0
        slots = slots[ok]
        t.near[slots] += got[ok]
        t.near_hit[slots] = True
        return int(len(slots))

    def _output(self, t) -> None:
        slots = np.flatnonzero(t.merged | t.near_hit)
        n = np.where(t.merged[slots, None], t.total[slots], t.near[slots])     # a shared vertex first
        n /= np.maximum(np.sqrt(np.einsum("ij,ij->i", n, n)), 1e-30)[:, None]
        local = (n @ t.b["rot"]).astype(np.float32)              # ECEF back to the tile's own axes
        table = np.full(len(t.merged), -1, dtype=np.int64)
        table[slots] = np.arange(len(slots))
        pick = table[t.b["corner_slot"]]
        hit = pick >= 0
        t.out = (np.ascontiguousarray(t.b["corners"][hit]), np.ascontiguousarray(local[pick[hit]]))
        self.dirty.add(t.key)

    def add(self, key, border) -> None:
        """A tile whose mesh is ready, not built yet. ``key``: what names its content (a tile loaded again has
        the same)."""
        if border is None:
            return
        with self.lock:
            self._remove(key)
            t = _Tile(key, border)
            self.tiles[key] = t
            self.stats["tiles"] += 1
            centre = border["centre"]
            level = int(np.rint(np.log2(max(border["radius"], 1e-9))))
            t.bucket = _bucket(centre, level)
            near = []
            for lv in (level - 1, level, level + 1):
                _l, i, j, k = _bucket(centre, lv)
                for di, dj, dk in _AROUND:
                    there = self.buckets.get((lv, i + di, j + dj, k + dk))
                    if there:
                        near.extend(there)
            self.buckets.setdefault(t.bucket, set()).add(key)
            changed = False
            for other in near:
                o = self.tiles.get(other)
                if o is None or not self._neighbours(t, o):
                    continue
                first = key not in o.seen            # (a tile that left and came back: o has its share already)
                n = shared = 0
                # a shared border: the same place (the keys are hashes), and no corner of the surface on it
                _same, i, j = np.intersect1d(t.b["keys"], o.b["keys"], return_indices=True)
                free_t = np.ones(len(t.b["keys"]), dtype=bool)
                free_o = np.ones(len(o.b["keys"]), dtype=bool)
                if len(i):
                    same = (t.b["cell"][i] == o.b["cell"][j]).all(axis=1)
                    i, j = i[same], j[same]
                    shared = int(len(i))
                    free_t[i] = False                # shared, joined or kept apart as a corner: not looked up below
                    free_o[j] = False
                    a, b = t.b["acc"][i], o.b["acc"][j]
                    dot = np.einsum("ij,ij->i", a, b)
                    ok = dot > t.b["cos"] * np.sqrt(np.einsum("ij,ij->i", a, a) * np.einsum("ij,ij->i", b, b))
                    i, j = i[ok], j[ok]
                    if len(i):
                        t.total[i] += b[ok]          # (each border vertex once: intersect1d gives unique keys)
                        t.merged[i] = True
                        if first:
                            o.total[j] += a[ok]
                            o.merged[j] = True
                        n += int(len(i))
                # an overlap: each side's other border vertices take the other's inner normals at their place.
                # Not between two tiles that share their border: the few found then are the ends of that border
                n += self._take(t, o, free_t, shared)
                mo = self._take(o, t, free_o, shared) if first else 0
                if not n and not mo:
                    continue
                changed = changed or bool(n)
                t.seen.add(other)
                if first:
                    o.seen.add(key)
                    self._output(o)
                self.stats["matched"] += n
            if changed:
                self._output(t)
            if len(self.tiles) % 256 == 0:           # tiles that were made ready and never built
                old = time.monotonic() - UNBUILT_S
                for k in [k for k, x in self.tiles.items() if x.name is None and x.born < old]:
                    self._remove(k)

    def built(self, key, name) -> None:
        """The tile's object exists: ``flush`` can hand its normals over."""
        with self.lock:
            t = self.tiles.get(key)
            if t is not None:
                t.name = name

    def _remove(self, key) -> None:
        t = self.tiles.pop(key, None)
        if t is None:
            return
        self.dirty.discard(key)
        there = self.buckets.get(t.bucket)
        if there is not None:
            there.discard(key)
            if not there:
                del self.buckets[t.bucket]

    def remove(self, key) -> None:
        with self.lock:
            self._remove(key)

    def flush(self):
        """[(object name, corner numbers, their normals in the tile's own space (float32), corner count)] for
        the built tiles whose border changed since the last call."""
        out = []
        if not self.lock.acquire(blocking=False):    # a load thread is matching a tile: at the next step
            return out
        try:
            for key in list(self.dirty):
                t = self.tiles.get(key)
                if t is None:
                    self.dirty.discard(key)
                elif t.name is not None and t.out is not None:
                    out.append((t.name, t.out[0], t.out[1], t.b["n_corners"]))
                    self.dirty.discard(key)
                    self.stats["written"] += 1
        finally:
            self.lock.release()
        return out


REGISTRY = Registry()
