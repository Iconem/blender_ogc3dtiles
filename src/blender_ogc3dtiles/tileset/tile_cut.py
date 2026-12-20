"""Where to cut tiles that overlap their neighbours (RealityCapture writes them so).

Such a tileset is a k-d tree: every bounding box has the same three axes and fits its tile's vertices, and two
tiles that are neighbours overlap by a band two or three triangles wide. The band is drawn twice, which shows
wherever surfaces add up (X-ray with Mesh edges at 0). Here each pair of tiles that are shown side by side is given
one plane, in the middle of the overlap of their two boxes along the axis where they overlap least, and each of the
two loses what it has beyond the plane, where the other one is.

The plane is between the two tiles on screen, whatever their levels of detail: the middle of a coarse pair's
overlap is not the middle of the finer pair's under it (measured: off by 0.5 cm one level above the leaves, 40 cm
at the root's children), so a tile's cuts change when a neighbour is replaced by its children or its parent.

``Registry`` keeps the boxes, ``plan`` gives the cuts of the tiles shown. No bpy here: ``io`` cuts the meshes.
"""
from __future__ import annotations

import numpy as np

AXES_TOL = 1e-4             # two boxes have the same axes when each axis of one is an axis of the other, this near
MAX_FRAMES = 16             # sets of axes kept: a tileset whose boxes each have their own is not this kind
THIN = 0.3                  # an overlap deeper than this share of the smaller box is not a band along a split:
#                             a sliver inside another tile, a parent and its child (additive refinement)
MAX_GROUP = 1500            # tiles shown with the same axes: beyond, no plan (every pair is looked at)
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

    def clear(self) -> None:
        self.tiles.clear()
        self.frames.clear()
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
        out, groups = {}, {}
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
            mid = (ilo[I, J][r, ax] + ihi[I, J][r, ax]) / 2
            i_low = (LO[I, ax] + HI[I, ax]) < (LO[J, ax] + HI[J, ax])
            for n_, (i, j) in enumerate(zip(I.tolist(), J.tolist())):
                if not ok[n_]:
                    continue
                a = int(ax[n_])
                v = round(float(mid[n_]), 4)
                si = 1 if i_low[n_] else -1          # the lower of the two loses what is above the plane
                out[keys[i]].append((a, si, v, tuple(np.round(LO[j], 4).tolist()), tuple(np.round(HI[j], 4).tolist())))
                out[keys[j]].append((a, -si, v, tuple(np.round(LO[i], 4).tolist()), tuple(np.round(HI[i], 4).tolist())))
        return {k: tuple(sorted(v)) for k, v in out.items()}

    def fits(self, key, lo, hi) -> bool:
        """The tile's vertices, in the frame of the axes, reach from ``lo`` to ``hi``: does its box fit them?"""
        b = self.tiles.get(key)
        if b is None:
            return False
        tol = np.maximum(TIGHT_M, TIGHT_SHARE * (b.hi - b.lo))
        return bool((np.abs(np.asarray(lo) - b.lo) <= tol).all() and (np.abs(np.asarray(hi) - b.hi) <= tol).all())


REGISTRY = Registry()
