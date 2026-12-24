"""Where to cut tiles that overlap their neighbours (RealityCapture writes them so).

Such a tileset is a k-d tree: every bounding box has the same three axes and fits its tile's vertices, and two
tiles that are neighbours overlap by a band two or three triangles wide. The band is drawn twice, which shows
wherever surfaces add up (X-ray with Mesh edges at 0). Here each pair of tiles that are shown side by side is given
one plane, in the middle of the overlap of their two boxes along the axis where they overlap least (shared with the
other pairs on the same face of a tile, see ``Registry.plan``), and each of the
two loses what it has beyond the plane, where the other one is.

The plane is between the two tiles on screen, whatever their levels of detail: the middle of a coarse pair's
overlap is not the middle of the finer pair's under it (measured: off by 0.5 cm one level above the leaves, 40 cm
at the root's children), so a tile's cuts change when a neighbour is replaced by its children or its parent.

``Registry`` keeps the boxes, ``plan`` gives the cuts of the tiles shown. No bpy here: ``io`` cuts the meshes.

Other tilers (the city meshes whose files are named ``..._lv0_group_0_1.b3dm``) give two neighbours the very same
triangles along a border that follows triangle edges and wanders metres away from any plane. A plane there takes
triangles the neighbour does not have. ``Same`` handles those: a tile drops the triangles a neighbour shown beside
it also holds (``same_faces``), whatever the bounding volumes. Which of the two a tileset gets is measured on its
first pairs of tiles (``Same.vote``): of the triangles of one that lie on the other's surface (``on_surface``),
are nearly all the other's own triangles?

In such a tileset two neighbours of different levels of detail overlap as well, and there no triangle is the same.
The coarser one then drops the triangles that the finer ones shown beside it cover whole (``Cover``,
``covered_parts``), and is split where they cover a part of a triangle: nothing is opened, and what is left doubled
is a band a quarter of a triangle wide.
"""
from __future__ import annotations

import numpy as np

AXES_TOL = 1e-4             # two boxes have the same axes when each axis of one is an axis of the other, this near
MAX_FRAMES = 16             # sets of axes kept: a tileset whose boxes each have their own is not this kind
THIN = 0.3                  # an overlap deeper than this share of the smaller box is not a band along a split:
#                             a sliver inside another tile, a parent and its child (additive refinement)
MAX_GROUP = 1500            # tiles shown with the same axes: beyond, no plan (every pair is looked at)
MIN_COMMON = 0.001          # metres: pairs share a plane when their overlaps have this much in common
TIGHT_M = 0.005             # a box fits its tile when the vertices' extent is within this of it ...
TIGHT_SHARE = 0.02          # ... or within this share of the box's size, whichever is larger


class _Box:
    __slots__ = ("name", "frame", "lo", "hi", "A", "t")


class Registry:
    """Main thread only."""

    def __init__(self):
        self.tiles: dict = {}                        # tile key -> _Box
        self.frames: list = []                       # sets of axes (3 x 3, rows), in ECEF
        self.version = 0                             # changes with every tile that comes or goes
        self.stats = {"other axes": 0, "loose": 0}
        self.kept: dict = {}                         # (tile key, tile key, axis) -> the plane the pair was given
        self.near: dict = {}                         # tile key -> the tiles the last plan cut it at

    def clear(self) -> None:
        self.tiles.clear()
        self.frames.clear()
        self.kept = {}
        self.near = {}
        self.version += 1
        self.stats = {"other axes": 0, "loose": 0}

    def _frame(self, U):
        """(number of the known set of axes that ``U`` is, ``U``'s axes as rows of that set: 3 x 3 of 0, 1 and
        -1), or (None, None) when there is no room for a new set."""
        for i, F in enumerate(self.frames):
            P = F @ U.T
            R = np.rint(P)
            if np.abs(P - R).max() < AXES_TOL and (np.abs(R).sum(axis=0) == 1).all() \
                    and (np.abs(R).sum(axis=1) == 1).all():
                return i, R
        if len(self.frames) >= MAX_FRAMES:
            return None, None
        self.frames.append(U)
        return len(self.frames) - 1, np.eye(3)

    def add(self, key, name: str, centre, half_axes, M) -> bool:
        """A built mesh tile: its object's name, its box in ECEF (centre, three half axes as rows) and the
        matrix from its mesh's own space to ECEF (4 x 4)."""
        H = np.asarray(half_axes, dtype=np.float64).reshape(3, 3)
        h = np.sqrt((H * H).sum(axis=1))
        if not (h > 0).all():
            return False
        f, R = self._frame(H / h[:, None])
        if f is None:
            self.stats["other axes"] += 1
            return False
        F = self.frames[f]
        M = np.asarray(M, dtype=np.float64).reshape(4, 4)
        b = _Box()
        b.name, b.frame = name, f
        c = F @ np.asarray(centre, dtype=np.float64)
        e = np.abs(R) @ h
        b.lo, b.hi = c - e, c + e
        b.A, b.t = F @ M[:3, :3], F @ M[:3, 3]       # the mesh's own space to the frame of the axes
        self.tiles[key] = b
        self.version += 1
        return True

    def remove(self, key) -> None:
        if self.tiles.pop(key, None) is not None:
            self.version += 1

    def loose(self, key) -> None:
        """The tile's box does not fit its vertices: it is left alone, and so are its neighbours next to it."""
        if self.tiles.pop(key, None) is not None:
            self.version += 1
            self.stats["loose"] += 1

    def plan(self, shown) -> dict:
        """{key: cuts} for the keys of ``shown`` that have a box. A cut is (axis, side, value, low, high): the
        tile loses what lies beyond ``value`` along ``axis`` (``side`` 1: above it, -1: below) between ``low``
        and ``high`` on the two other axes, all in the frame of the axes. Sorted, and rounded to the tenth of a
        millimetre: the same neighbours give the same tuple."""
        out, groups, kept, near = {}, {}, {}, {}
        for k in shown:
            b = self.tiles.get(k)
            if b is not None:
                out[k] = []
                groups.setdefault(b.frame, []).append(k)
        for keys in groups.values():
            n = len(keys)
            if n < 2 or n > MAX_GROUP:
                continue
            LO = np.array([self.tiles[k].lo for k in keys])
            HI = np.array([self.tiles[k].hi for k in keys])
            ilo = np.maximum(LO[:, None, :], LO[None, :, :])
            ihi = np.minimum(HI[:, None, :], HI[None, :, :])
            over = ihi - ilo
            hit = np.triu((over > 0).all(axis=2), 1)
            I, J = np.nonzero(hit)
            if not len(I):
                continue
            o = over[I, J]
            ax = np.argmin(o, axis=1)
            r = np.arange(len(I))
            size = np.minimum((HI - LO)[I, ax], (HI - LO)[J, ax])
            ok = o[r, ax] <= THIN * size
            i_low = (LO[I, ax] + HI[I, ax]) < (LO[J, ax] + HI[J, ax])
            lo_, hi_ = ilo[I, J][r, ax], ihi[I, J][r, ax]
            pairs = [(i, j, int(ax[n_]), 1 if i_low[n_] else -1)    # the lower of the two loses what is above
                     for n_, (i, j) in enumerate(zip(I.tolist(), J.tolist())) if ok[n_]]
            band = [[float(lo_[n_]), float(hi_[n_])] for n_ in np.flatnonzero(ok).tolist()]
            # the pairs on one face of a tile take one plane, where their overlaps have a part in common. Each with
            # its own middle, three tiles that meet in a corner each lose it to another: a hole of the few
            # millimetres between the middles (measured: a dash of 1 by 10 pixels at 2 m)
            root = list(range(len(pairs)))

            def find(p):
                while root[p] != p:
                    root[p] = root[root[p]]
                    p = root[p]
                return p

            face = {}
            for p, (i, j, a, si) in enumerate(pairs):
                for f in ((i, a, si), (j, a, -si)):
                    q = find(face.setdefault(f, p))
                    p_ = find(p)
                    if q == p_:
                        continue
                    low, high = max(band[p_][0], band[q][0]), min(band[p_][1], band[q][1])
                    if high - low > MIN_COMMON:
                        root[p_] = q
                        band[q] = [low, high]
            names = [tuple(sorted((keys[i], keys[j]), key=str)) + (a,) for i, j, a, _si in pairs]
            groups_ = {}
            for p in range(len(pairs)):
                groups_.setdefault(find(p), []).append(p)
            for q, members in groups_.items():
                low, high = band[q]
                # the plane the pairs had is kept while it is within the middle half: one more tile along a face
                # does not move the plane of all the others, which would each be cut again
                had = [self.kept[names[p]] for p in members if names[p] in self.kept]
                had = [v for v in had if low + (high - low) / 4 <= v <= high - (high - low) / 4]
                v = max(set(had), key=had.count) if had else round((low + high) / 2, 4)
                for p in members:
                    i, j, a, si = pairs[p]
                    kept[names[p]] = v
                    near.setdefault(keys[i], []).append(keys[j])
                    near.setdefault(keys[j], []).append(keys[i])
                    out[keys[i]].append((a, si, v, tuple(np.round(LO[j], 4).tolist()), tuple(np.round(HI[j], 4).tolist())))
                    out[keys[j]].append((a, -si, v, tuple(np.round(LO[i], 4).tolist()), tuple(np.round(HI[i], 4).tolist())))
        self.kept = kept
        self.near = near
        return {k: tuple(sorted(v)) for k, v in out.items()}

    def fits(self, key, lo, hi) -> bool:
        """The tile's vertices, in the frame of the axes, reach from ``lo`` to ``hi``: does its box fit them?"""
        b = self.tiles.get(key)
        if b is None:
            return False
        tol = np.maximum(TIGHT_M, TIGHT_SHARE * (b.hi - b.lo))
        return bool((np.abs(np.asarray(lo) - b.lo) <= tol).all() and (np.abs(np.asarray(hi) - b.hi) <= tol).all())


REGISTRY = Registry()


# ── the cut itself, on arrays ─────────────────────────────────────────────────────────────────────────────────
ON_PLANE = 1e-6             # metres: a corner this near a plane is on it (no sliver is made there)
MERGE = 1e-6                # metres: two cut points of the same edge this near are one vertex


class Cut:
    """What ``cut_triangles`` gives. The cut mesh has the vertices ``keep_v`` of the whole one, then new ones;
    its faces are the faces ``keep_f`` of the whole one, then made ones.

    * ``new_ids`` (p, 3), ``new_w`` (p, 3): each new vertex as weights of three vertices of the whole mesh;
    * ``made_src`` (q,), ``made_w`` (q, 3, 3): each made face's face in the whole mesh, and each of its corners
      as weights of that face's three corners;
    * ``faces`` (k, 3): the vertices of every face of the cut mesh, in its own numbering."""
    __slots__ = ("keep_v", "new_ids", "new_w", "keep_f", "made_src", "made_w", "faces")

    def point(self, a, nearest: bool = False):
        """A value for each vertex of the whole mesh -> for each vertex of the cut one."""
        a = np.asarray(a)
        if not len(self.new_ids):
            return a.take(self.keep_v, axis=0)
        if nearest:
            r = np.arange(len(self.new_ids))
            new = a[self.new_ids[r, np.argmax(self.new_w, axis=1)]]
        else:
            g = a[self.new_ids].astype(np.float64)
            new = (g * self.new_w.reshape(self.new_w.shape + (1,) * (g.ndim - 2))).sum(axis=1).astype(a.dtype)
        return np.concatenate([a.take(self.keep_v, axis=0), new])

    def corner(self, a, nearest: bool = False):
        """A value for each corner of the whole mesh (3 a face) -> for each corner of the cut one."""
        a = np.asarray(a)
        a3 = a.reshape((-1, 3) + a.shape[1:])
        if not len(self.made_src):
            return a3.take(self.keep_f, axis=0).reshape((-1,) + a.shape[1:])
        g = a3[self.made_src]
        if nearest:
            q = np.arange(len(g))[:, None]
            new = g[q, np.argmax(self.made_w, axis=2)]
        else:
            g = g.astype(np.float64).reshape(len(g), 3, -1)
            new = np.einsum("qij,qjc->qic", self.made_w, g).astype(a.dtype).reshape((-1, 3) + a.shape[1:])
        return np.concatenate([a3.take(self.keep_f, axis=0), new]).reshape((-1,) + a.shape[1:])

    def face(self, a):
        """A value for each face of the whole mesh -> for each face of the cut one."""
        a = np.asarray(a)
        return np.concatenate([a.take(self.keep_f, axis=0), a[self.made_src]])


def _clip(P, W, src, X, F, ax, side, v):
    """The triangles ``P`` (r, 3, 3), all reaching beyond the plane: (which of them go, and the faces, weights and
    corners of the parts left of those the plane crosses). ``W`` None: they are whole faces."""
    d = (P[:, :, ax] - v) * side
    d[np.abs(d) <= ON_PLANE] = 0.0
    out = d > 0
    nb = out[:, 0].astype(np.int8) + out[:, 1] + out[:, 2]
    hit = nb > 0
    idx = np.flatnonzero(hit & ((d[:, 0] < 0) | (d[:, 1] < 0) | (d[:, 2] < 0)))
    if not len(idx):
        return hit, None
    r = np.arange(len(idx))
    Wc = np.broadcast_to(np.eye(3), (len(idx), 3, 3)) if W is None else W[idx]
    dc, oc = d[idx], out[idx]
    one = nb[idx] == 1                               # one corner beyond: a quad is left. Two: a triangle
    i0 = np.where(one, np.argmax(oc, axis=1), np.argmin(oc, axis=1))    # the corner that is alone on its side
    i1, i2 = (i0 + 1) % 3, (i0 + 2) % 3
    W0, W1, W2 = Wc[r, i0], Wc[r, i1], Wc[r, i2]
    d0, d1, d2 = dc[r, i0], dc[r, i1], dc[r, i2]
    o_ = one[:, None]

    def meet(Wk, dk):
        # from the end within to the end beyond: both faces of an edge work out the same point, to the last bit
        din, dout = np.where(one, dk, d0), np.where(one, d0, dk)
        t = (din / (din - dout))[:, None]
        return (1.0 - t) * np.where(o_, Wk, W0) + t * np.where(o_, W0, Wk)

    p01, p20 = meet(W1, d1), meet(W2, d2)
    two = ~one
    a = one & (d2 != 0)                              # (1, 2, p20): flat when corner 2 is on the plane
    b = one & (d1 != 0)                              # (1, p20, p01): flat when corner 1 is
    new_w = np.concatenate([np.stack([W1[a], W2[a], p20[a]], axis=1),
                            np.stack([W1[b], p20[b], p01[b]], axis=1),
                            np.stack([W0[two], p01[two], p20[two]], axis=1)])
    s = src[idx]
    new_src = np.concatenate([s[a], s[b], s[two]])
    new_p = np.einsum("qij,qjc->qic", new_w, X[F[new_src]])
    return hit, (new_src, new_w, new_p)


def _reach(P):
    """Triangles (r, 3, 3): their middles, and how far they reach up and down each axis."""
    a, b, c = P[:, 0], P[:, 1], P[:, 2]
    return (a + b + c) / 3.0, np.maximum(np.maximum(a, b), c), np.minimum(np.minimum(a, b), c)


def _same_rows(key):
    """Rows of whole numbers (r, c): (the first row of each distinct one, for each row which distinct one it is).
    By a number made of each row, which is ten times faster than sorting the rows; the rows are compared after."""
    h = np.zeros(len(key), dtype=np.uint64)
    for j in range(key.shape[1]):
        h = (h ^ key[:, j].astype(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
        h ^= h >> np.uint64(29)
    _, first, inv = np.unique(h, return_index=True, return_inverse=True)
    inv = inv.ravel()
    if not (key[first][inv] == key).all():           # two distinct rows gave the same number
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        inv = inv.ravel()
    return first, inv


def cut_triangles(X, F, cuts, drop=None, parts=None):
    """The triangles ``F`` (m, 3) of the vertices ``X`` (n, 3, float64, in the frame of the boxes' axes) cut by
    ``cuts`` (``Registry.plan``): a triangle whose middle is within a cut's bounds goes when it lies beyond the
    plane, and is split when the plane crosses it. ``drop``: the triangles that go whole (``same_faces``). ``parts``: (triangles, of each the
    parts that stay as weights of its corners), from ``covered_parts``: those triangles are replaced by their parts.
    A ``Cut``, or None when no triangle is touched.

    Only the triangles that reach a plane are looked at: the cost is that of finding them."""
    X = np.asarray(X, dtype=np.float64)
    F = np.asarray(F)
    m = len(F)
    if drop is not None and not len(drop):
        drop = None
    if parts is not None and not len(parts[0]):
        parts = None
    if not m or (not cuts and drop is None and parts is None):
        return None
    Ft = np.ascontiguousarray(F.T, dtype=np.intp)
    alive = np.ones(m, dtype=bool)
    if drop is not None:
        alive[drop] = False
    m_src = np.empty(0, dtype=np.int64)
    m_w = np.empty((0, 3, 3))
    m_p = np.empty((0, 3, 3))
    if parts is not None:
        alive[parts[0]] = False
        m_src, m_w = np.asarray(parts[1], dtype=np.int64), np.asarray(parts[2], dtype=np.float64)
        m_p = np.einsum("qij,qjc->qic", m_w, X[F[m_src]])
    sides = {}
    for c in cuts:
        sides.setdefault((c[0], c[1]), []).append(c)
    for (ax, side), group in sides.items():
        # the faces with a vertex beyond the nearest of the planes on this side of the tile: a few hundred
        if side > 0:
            far = X[:, ax] > min(c[2] for c in group) + ON_PLANE
        else:
            far = X[:, ax] < max(c[2] for c in group) - ON_PLANE
        sub = np.flatnonzero((far.take(Ft[0]) | far.take(Ft[1]) | far.take(Ft[2])) & alive)
        Ps = X[F[sub]]
        reach = _reach(Ps)
        u, w = [k for k in (0, 1, 2) if k != ax]
        planes = {}
        for c in group:                              # the neighbours that share a plane: one cut for all of them
            planes.setdefault(c[2], []).append(c[3:])
        for v, bounds in planes.items():

            def near(c, t, b):
                m = (t[:, ax] > v + ON_PLANE) if side > 0 else (b[:, ax] < v - ON_PLANE)
                cu, cw = c[:, u], c[:, w]
                within = None
                for lo, hi in bounds:
                    k = (cu > lo[u]) & (cu < hi[u]) & (cw > lo[w]) & (cw < hi[w])
                    within = k if within is None else within | k
                return m & within

            new = []
            pick = np.flatnonzero(near(*reach) & alive[sub])
            if len(pick):
                cand = sub[pick]
                hit, made = _clip(Ps[pick], None, cand, X, F, ax, side, v)
                alive[cand[hit]] = False
                if made is not None:
                    new.append(made)
            if len(m_src):                           # the parts earlier cuts left (a corner of the tile)
                cand = np.flatnonzero(near(*_reach(m_p)))
                if len(cand):
                    hit, made = _clip(m_p[cand], m_w[cand], m_src[cand], X, F, ax, side, v)
                    stay = np.ones(len(m_src), dtype=bool)
                    stay[cand[hit]] = False
                    m_src, m_w, m_p = m_src[stay], m_w[stay], m_p[stay]
                    if made is not None:
                        new.append(made)
            if new:
                m_src = np.concatenate([m_src] + [x[0] for x in new])
                m_w = np.concatenate([m_w] + [x[1] for x in new])
                m_p = np.concatenate([m_p] + [x[2] for x in new])
    if alive.all() and not len(m_src):
        return None
    out = Cut()
    out.keep_f = np.flatnonzero(alive)
    n = len(X)
    q = len(m_src)
    Fm = F[m_src]                                    # (q, 3): the three vertices each made corner is made of
    old = m_w.max(axis=2) == 1.0                     # (q, 3): the corner is a vertex of the whole mesh
    old_id = np.take_along_axis(Fm, np.argmax(m_w, axis=2), axis=1)
    Fk = F.take(out.keep_f, axis=0)                  # (take: twice as fast as F[...] on rows)
    used = np.zeros(n, dtype=bool)
    used[Fk.ravel()] = True
    used[old_id[old]] = True
    out.keep_v = np.flatnonzero(used)
    remap = np.cumsum(used) - 1
    mf = remap[old_id]
    qi, ci = np.nonzero(~old)
    if len(qi):
        # a cut point is the same vertex in the two faces of its edge: same vertices of the whole mesh, same place
        ids, w = Fm[qi], m_w[qi, ci]
        key = np.concatenate([np.sort(np.where(w > 0, ids, -1), axis=1),
                              np.rint((m_p[qi, ci] - X.min(axis=0)) / MERGE).astype(np.int64)], axis=1)
        first, inv = _same_rows(key)
        mf[qi, ci] = len(out.keep_v) + inv
        out.new_ids, out.new_w = ids[first], w[first]
    else:
        out.new_ids, out.new_w = np.empty((0, 3), dtype=F.dtype), np.empty((0, 3))
    ok = (mf[:, 0] != mf[:, 1]) & (mf[:, 1] != mf[:, 2]) & (mf[:, 0] != mf[:, 2]) if q else np.zeros(0, dtype=bool)
    out.made_src, out.made_w = m_src[ok], m_w[ok]
    out.faces = np.concatenate([remap.take(Fk), mf[ok]]).astype(np.int32)
    return out


# ── neighbours that hold the same triangles ───────────────────────────────────────────────────────────────────
SAME_SHARE = 0.01           # two triangles are the same when their middles are this share of an edge apart, or less
SAME_MIN = 2e-4             # ... and not less than this, in metres (single floats 100 m from a tile's origin)
VOTE_DOUBLED = 60           # triangles found on a neighbour's surface before a tileset's kind is decided
VOTE_PAIRS = 10             # ... or this many pairs looked at: then it is cut at planes, as before
VOTE_SAME = 0.9             # same triangles, of those on the neighbour's surface: above, the tileset is of this kind
VOTE_SAMPLE = 300           # triangles of a pair that are tested against the neighbour's surface
ON_SURFACE = 0.05           # of an edge: a middle this near the neighbour's surface is on it
SHARED_MIN = 20             # same triangles in a pair of tiles: their tileset is of the kind whose tiles hold them
LEVEL_TOL = 0.05            # two tiles are of one level when the log2 of their geometric errors is this near
COVER_CELL = 2.0            # edges of a finer tile's triangles: the cells its triangles are sorted by
COVER_REACH = 0.5           # of a cell: how far from a triangle a point may be and still be tested against it
COVER_TOL = 0.5             # of an edge of the coarser tile: a point this near a finer triangle, over it, is covered
COVER_DEPTH = 2             # times a triangle covered in part is split in four (16 parts: 71 % of the doubled
#                             surface goes on München for 100 ms a tile; 52 % with 4 parts, 84 % with 64 for 230 ms)


class _Mesh:
    __slots__ = ("name", "M", "group", "lo", "hi", "detail")


class Same:
    """The mesh tiles built, each with its tileset (``group``) and, once read, the bounds of its mesh in ECEF.
    Main thread only."""

    def __init__(self):
        self.tiles: dict = {}                        # tile key -> _Mesh
        self.kind: dict = {}                         # group -> "plane" or "same", once decided
        self.votes: dict = {}                        # group -> [pairs looked at, on the surface, same triangles]
        self.seen: set = set()                       # pairs looked at
        self.shared: set = set()                     # groups in which two tiles were found to hold the same triangles
        self.finer: dict = {}                        # tile key -> the finer tiles shown beside it (the last plan)
        self.version = 0

    def clear(self) -> None:
        self.tiles.clear()
        self.kind.clear()
        self.votes.clear()
        self.seen.clear()
        self.shared.clear()
        self.finer = {}
        self.version += 1

    def add(self, key, name: str, M, group, detail=None) -> None:
        """``detail``: the log2 of the tile's geometric error, or None: what tells two levels apart."""
        t = _Mesh()
        t.name, t.group, t.lo, t.hi, t.detail = name, group, None, None, detail
        t.M = np.asarray(M, dtype=np.float64).reshape(4, 4)
        self.tiles[key] = t
        self.version += 1

    def remove(self, key) -> None:
        if self.tiles.pop(key, None) is not None:
            self.version += 1

    def bounds(self, key, lo, hi) -> None:
        """The tile's mesh reaches from ``lo`` to ``hi`` in its own space."""
        t = self.tiles.get(key)
        if t is None:
            return
        lo, hi = np.asarray(lo, dtype=np.float64), np.asarray(hi, dtype=np.float64)
        c = np.array([[(lo, hi)[i >> k & 1][k] for k in range(3)] for i in range(8)])
        e = c @ t.M[:3, :3].T + t.M[:3, 3]
        t.lo, t.hi = e.min(axis=0), e.max(axis=0)

    def vote(self, group, pair, doubled: int, same: int):
        """A pair of neighbours looked at: ``doubled`` triangles of one lie on the other's surface, ``same`` of
        them are the other's own. The tileset's kind once there is enough to tell, else None."""
        if pair in self.seen or group in self.kind:
            return self.kind.get(group)
        self.seen.add(pair)
        v = self.votes.setdefault(group, [0, 0, 0])
        v[0] += 1
        v[1] += int(doubled)
        v[2] += int(same)
        if v[1] >= VOTE_DOUBLED:
            self.kind[group] = "same" if v[2] >= VOTE_SAME * v[1] else "plane"
        elif v[0] >= VOTE_PAIRS:
            self.kind[group] = "plane"
        return self.kind.get(group)

    def plan(self, shown, planes=()) -> dict:
        """{key: neighbours} for the keys of ``shown`` (not those of ``planes``, which are cut at planes): the
        tiles shown whose bounds meet the tile's and that keep the triangles the two have in common. Of two
        tiles handled here the first by its key keeps them; a tile cut at planes keeps all it has of them.

        Two tiles of different levels have no triangle in common. In a tileset whose tiles do hold the same
        triangles (``shared``, or the kind "same"), the coarser of the two is given the finer one in
        ``self.finer`` instead: it drops what the finer tiles cover (``covered_parts``)."""
        planes = set(planes)
        finer = {}
        keys = [k for k in shown if k in self.tiles and self.tiles[k].lo is not None]
        out = {k: () for k in shown if k in self.tiles and k not in planes}
        by_group = {}
        for k in keys:
            by_group.setdefault(self.tiles[k].group, []).append(k)
        for ks in by_group.values():
            n = len(ks)
            if n < 2 or n > MAX_GROUP or all(k in planes for k in ks):
                continue
            LO = np.array([self.tiles[k].lo for k in ks])
            HI = np.array([self.tiles[k].hi for k in ks])
            hit = ((np.minimum(HI[:, None, :], HI[None, :, :]) - np.maximum(LO[:, None, :], LO[None, :, :])) > 0).all(axis=2)
            np.fill_diagonal(hit, False)
            order = sorted(range(n), key=lambda i: str(ks[i]))
            rank = np.empty(n, dtype=np.int64)
            rank[order] = np.arange(n)
            group = self.tiles[ks[0]].group
            levels = group in self.shared or self.kind.get(group) == "same"
            for i, j in zip(*np.nonzero(hit)):
                k, o = ks[i], ks[j]
                if k in planes:
                    continue
                dk, do = self.tiles[k].detail, self.tiles[o].detail
                if o not in planes and dk is not None and do is not None and abs(dk - do) > LEVEL_TOL:
                    if levels and dk > do:
                        finer.setdefault(k, []).append(o)
                    continue
                if o in planes or rank[j] < rank[i]:
                    out[k] += (o,)
        self.finer = {k: tuple(sorted(v, key=str)) for k, v in finer.items()}
        return {k: tuple(sorted(v, key=str)) for k, v in out.items()}


SAME = Same()


def _cells(P):
    """Rows of whole numbers (r, 3) as one number each."""
    h = np.zeros(len(P), dtype=np.uint64)
    for j in range(3):
        h = (h ^ P[:, j].astype(np.int64).view(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
        h ^= h >> np.uint64(29)
    return h


class Middles:
    """The middles of a tile's triangles, kept to compare the tile with its neighbours: single floats from their
    mean (4 micrometres at 60 m, where ECEF itself would need doubles), their bounds, the size of an edge, and
    their order along x once it is asked for."""
    __slots__ = ("origin", "C", "lo", "hi", "edge", "_order", "_xs")

    def __init__(self, C, edge: float):
        C = np.asarray(C, dtype=np.float64).reshape(-1, 3)
        self.edge = float(edge)
        self._order = self._xs = None
        if not len(C):
            self.origin, self.C, self.lo, self.hi = np.zeros(3), np.zeros((0, 3), np.float32), None, None
            return
        self.origin = C.mean(axis=0)
        self.C = (C - self.origin).astype(np.float32)
        self.lo, self.hi = C.min(axis=0), C.max(axis=0)

    def whole(self):
        """The middles as they were given, (m, 3), float64."""
        return self.C.astype(np.float64) + self.origin

    def sorted_x(self):
        if self._order is None:
            self._order = np.argsort(self.C[:, 0]).astype(np.int32)
            self._xs = self.C[self._order, 0].astype(np.float64)
        return self._order, self._xs


def same_middles(A: Middles, B: Middles):
    """The triangles of A that B also holds: the numbers of those whose middle is at one of B's, within
    ``SAME_SHARE`` of A's edge along each axis. Only the middles within the bounds the two have in common are
    looked at, and each against the few of B's that are that near along x (B's middles are sorted once)."""
    none = np.empty(0, dtype=np.intp)
    if A.lo is None or B.lo is None:
        return none
    q = max(SAME_MIN, SAME_SHARE * A.edge)
    lo, hi = np.maximum(A.lo, B.lo) - q, np.minimum(A.hi, B.hi) + q
    if (hi < lo).any():
        return none
    c = A.C
    lo_, hi_ = (lo - A.origin).astype(np.float32), (hi - A.origin).astype(np.float32)
    ia = np.flatnonzero((c[:, 0] >= lo_[0]) & (c[:, 0] <= hi_[0]) & (c[:, 1] >= lo_[1]) & (c[:, 1] <= hi_[1])
                        & (c[:, 2] >= lo_[2]) & (c[:, 2] <= hi_[2]))
    if not len(ia):
        return none
    pa = c[ia].astype(np.float64) + (A.origin - B.origin)        # A's middles from B's mean
    order, xs = B.sorted_x()
    first = np.searchsorted(xs, pa[:, 0] - q, side="left")
    last = np.searchsorted(xs, pa[:, 0] + q, side="right")
    hit = np.zeros(len(ia), dtype=bool)
    live = np.flatnonzero(last > first)
    k = 0
    while len(live):
        d = np.abs(B.C[order[first[live] + k]] - pa[live])
        ok = (d[:, 0] <= q) & (d[:, 1] <= q) & (d[:, 2] <= q)
        hit[live[ok]] = True
        k += 1
        live = live[~ok]
        live = live[first[live] + k < last[live]]
    return ia[hit]


def same_faces(CA, CB, edge: float):
    """``same_middles`` for two arrays of middles ((m, 3), float64, same frame); ``edge``: the size of A's
    triangles."""
    if not len(CA) or not len(CB):
        return np.empty(0, dtype=np.intp)
    return same_middles(Middles(CA, edge), Middles(CB, edge))


def on_surface(P, T, tol: float):
    """For each point of ``P`` (k, 3): is it within ``tol`` of one of the triangles ``T`` (q, 3, 3), over it?
    Every point against every triangle: for the few hundred of a pair that decide a tileset's kind."""
    P, T = np.asarray(P, dtype=np.float64), np.asarray(T, dtype=np.float64)
    out = np.zeros(len(P), dtype=bool)
    if not len(P) or not len(T):
        return out
    a, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    nrm = np.cross(e1, e2)
    ln = np.sqrt((nrm * nrm).sum(axis=1))
    ok = ln > 0
    a, e1, e2, nrm = a[ok], e1[ok], e2[ok], nrm[ok] / ln[ok][:, None]
    d11, d12, d22 = (e1 * e1).sum(axis=1), (e1 * e2).sum(axis=1), (e2 * e2).sum(axis=1)
    det = d11 * d22 - d12 * d12
    step = max(1, 400000 // max(1, len(a)))
    for s in range(0, len(P), step):
        w = P[s:s + step, None, :] - a[None, :, :]               # (p, q, 3)
        h = np.abs((w * nrm[None]).sum(axis=2))
        w1, w2 = (w * e1[None]).sum(axis=2), (w * e2[None]).sum(axis=2)
        u = (d22 * w1 - d12 * w2) / det
        v = (d11 * w2 - d12 * w1) / det
        out[s:s + step] = ((h <= tol) & (u >= -0.02) & (v >= -0.02) & (u + v <= 1.02)).any(axis=1)
    return out


def pair_vote(CA, PA, CB, PB, edge: float):
    """Two neighbours (the middles and corners of their triangles, in one frame): (how many of a sample of A's
    triangles within B's bounds lie on B's surface, how many of those B also holds)."""
    lo, hi = CB.min(axis=0), CB.max(axis=0)
    ia = np.flatnonzero(((CA >= lo) & (CA <= hi)).all(axis=1))
    if not len(ia):
        return 0, 0
    if len(ia) > VOTE_SAMPLE:
        ia = ia[np.linspace(0, len(ia) - 1, VOTE_SAMPLE).astype(np.intp)]
    c = CA[ia]
    lo, hi = c.min(axis=0) - edge, c.max(axis=0) + edge
    ib = np.flatnonzero((PB.max(axis=1) >= lo).all(axis=1) & (PB.min(axis=1) <= hi).all(axis=1))
    on = on_surface(c, PB[ib], ON_SURFACE * edge)
    if not on.any():
        return 0, 0
    same = np.zeros(len(CA), dtype=bool)
    same[same_faces(CA, CB, edge)] = True
    return int(on.sum()), int((on & same[ia]).sum())


# ── neighbours of another level of detail ─────────────────────────────────────────────────────────────────────
_OFFSETS = [np.array([n & 1, n >> 1 & 1, n >> 2 & 1]) * 0.5 for n in range(8)]


def _samples(P):
    """Triangles (q, 3, 3): seven points of each (corners, middles of the edges, middle), (q, 7, 3)."""
    a, b, c = P[:, 0], P[:, 1], P[:, 2]
    return np.stack([a, b, c, (a + b) / 2, (b + c) / 2, (c + a) / 2, (a + b + c) / 3], axis=1)


class Cover:
    """A tile's triangles, sorted by the cells they reach (a cell is ``COVER_CELL`` edges of its triangles), so
    that a point is tested against the few triangles near it only."""
    __slots__ = ("cell", "lo", "hi", "H", "T", "a", "e1", "e2", "n", "d11", "d12", "d22", "det")

    def __init__(self, P, edge: float):
        P = np.ascontiguousarray(P, dtype=np.float64)
        self.cell = cell = max(float(edge), 1e-3) * COVER_CELL
        self.H = None
        a, e1, e2 = P[:, 0], P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
        nrm = np.cross(e1, e2)
        ln = np.sqrt((nrm * nrm).sum(axis=1))
        lo = np.floor((P.min(axis=1) - cell * COVER_REACH) / cell).astype(np.int64)
        hi = np.floor((P.max(axis=1) + cell * COVER_REACH) / cell).astype(np.int64)
        span = hi - lo + 1
        ok = np.flatnonzero((ln > 0) & (span <= 4).all(axis=1))  # (a triangle many cells long covers nothing here)
        if not len(ok):
            return
        lo, span = lo[ok], span[ok]
        cells, tris = [], []
        for dx in range(int(span[:, 0].max())):
            for dy in range(int(span[:, 1].max())):
                for dz in range(int(span[:, 2].max())):
                    k = np.flatnonzero((span[:, 0] > dx) & (span[:, 1] > dy) & (span[:, 2] > dz))
                    if len(k):
                        cells.append(_cells(lo[k] + np.array([dx, dy, dz])))
                        tris.append(k)
        H, T = np.concatenate(cells), np.concatenate(tris)
        order = np.argsort(H, kind="stable")
        self.H, self.T = H[order], T[order]
        self.a, self.e1, self.e2, self.n = a[ok], e1[ok], e2[ok], nrm[ok] / ln[ok][:, None]
        self.d11, self.d12, self.d22 = (self.e1 ** 2).sum(axis=1), (self.e1 * self.e2).sum(axis=1), (self.e2 ** 2).sum(axis=1)
        self.det = self.d11 * self.d22 - self.d12 * self.d12
        self.lo, self.hi = P.min(axis=(0, 1)) - cell * COVER_REACH, P.max(axis=(0, 1)) + cell * COVER_REACH

    def holds(self, S, tol: float):
        """Points (k, 3): which are over one of the tile's triangles, within ``tol`` of it (``tol`` at most
        ``COVER_REACH`` of a cell)."""
        out = np.zeros(len(S), dtype=bool)
        if self.H is None or not len(S):
            return out
        i = np.flatnonzero(((S >= self.lo) & (S <= self.hi)).all(axis=1))
        if not len(i):
            return out
        tol = min(float(tol), self.cell * COVER_REACH)
        h = _cells(np.floor(S[i] / self.cell).astype(np.int64))
        first = np.searchsorted(self.H, h, side="left")
        count = np.searchsorted(self.H, h, side="right") - first
        live = np.flatnonzero(count > 0)
        k = 0
        while len(live):
            t = self.T[first[live] + k]
            w = S[i[live]] - self.a[t]
            height = np.abs((w * self.n[t]).sum(axis=1))
            w1, w2 = (w * self.e1[t]).sum(axis=1), (w * self.e2[t]).sum(axis=1)
            u = (self.d22[t] * w1 - self.d12[t] * w2) / self.det[t]
            v = (self.d11[t] * w2 - self.d12[t] * w1) / self.det[t]
            hit = (height <= tol) & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1.0 + 1e-6)
            out[i[live[hit]]] = True
            k += 1
            live = live[~hit & (count[live] > k)]
        return out


_SUB = np.array([[[1, 0, 0], [.5, .5, 0], [.5, 0, .5]], [[.5, .5, 0], [0, 1, 0], [0, .5, .5]],
                 [[.5, 0, .5], [0, .5, .5], [0, 0, 1]], [[.5, .5, 0], [0, .5, .5], [.5, 0, .5]]])


def covered_parts(PA, covers, edge: float, depth: int = None):
    """What the finer tiles ``covers`` cover of A (the corners of its triangles ``PA``, (m, 3, 3), float64, same
    frame; ``edge``: their size): (the triangles covered whole, the triangles covered in part, and of those the
    parts that stay: their triangle, and each of their corners as weights of its three corners).

    A triangle, or a part, is covered when its corners and its middle are each over a triangle of one of the
    finer tiles, within ``COVER_TOL`` of ``edge``. One that is covered in part is split in four, ``COVER_DEPTH``
    times; what is still covered in part then stays. So nothing goes that is not covered, and what stays doubled
    is a band of the size of the smallest parts. A city mesh has triangles metres long on its flat roofs and
    streets: whole triangles alone would leave four fifths of the doubled surface."""
    depth = COVER_DEPTH if depth is None else depth
    none = (np.empty(0, dtype=np.intp), np.empty(0, dtype=np.intp), np.empty(0, dtype=np.intp), np.empty((0, 3, 3)))
    covers = [c for c in covers if c.H is not None]
    if not len(PA) or not covers:
        return none
    C = (PA[:, 0] + PA[:, 1] + PA[:, 2]) / 3.0
    near = np.zeros(len(PA), dtype=bool)
    for c in covers:
        near |= ((C >= c.lo - edge) & (C <= c.hi + edge)).all(axis=1)
    src = np.flatnonzero(near)
    if not len(src):
        return none
    W = np.broadcast_to(np.eye(3), (len(src), 3, 3))
    tol = COVER_TOL * edge
    whole = split = none[0]
    kept_src, kept_w = [], []
    for d in range(depth + 1):
        P = PA[src] if d == 0 else np.einsum("qij,qjc->qic", W, PA[src])
        S = np.concatenate([P, P.mean(axis=1, keepdims=True)], axis=1).reshape(-1, 3)
        on = np.zeros(len(S), dtype=bool)
        for c in covers:
            rest = np.flatnonzero(~on)
            if not len(rest):
                break
            on[rest[c.holds(S[rest], tol)]] = True
        on = on.reshape(-1, 4)
        full, bare = on.all(axis=1), ~on.any(axis=1)
        part = ~full & ~bare
        if d == 0:
            whole = src[full]
            if depth == 0 or not part.any():
                return whole, none[1], none[2], none[3]
            split = src[part]
        else:
            stay = bare if d < depth else ~full
            kept_src.append(src[stay])
            kept_w.append(W[stay])
            if d == depth:
                break
        src = np.repeat(src[part], 4)
        W = np.einsum("sij,qjk->qsik", _SUB, W[part]).reshape(-1, 3, 3)
        if not len(src):
            break
    return whole, split, np.concatenate(kept_src), np.concatenate(kept_w)
