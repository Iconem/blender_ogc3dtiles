"""Normals shared across the borders of neighbouring tiles (tileset.border_normals): numpy only."""
import importlib.util
import pathlib
import sys

import numpy as np

_SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "blender_ogc3dtiles" / "tileset" / "border_normals.py"
_spec = importlib.util.spec_from_file_location("border_normals", _SRC)
bn = importlib.util.module_from_spec(_spec)
sys.modules["border_normals"] = bn
_spec.loader.exec_module(bn)


def _grid(x0, x1, n=9, height=lambda x, y: 0.3 * np.sin(x) + 0.1 * x * y):
    xs, ys = np.linspace(x0, x1, n), np.linspace(0.0, 1.0, n)
    X, Y = np.meshgrid(xs, ys)
    V = np.stack([X, Y, height(X, Y)], -1).reshape(-1, 3)
    i = np.arange(n * n).reshape(n, n)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    F = np.concatenate([np.stack([a, b, c], -1), np.stack([a, c, d], -1)])
    return V, F


def _topology(F, n_v):
    a = F.astype(np.int64)
    b = np.roll(a, -1, axis=1)
    key = (np.minimum(a, b) * n_v + np.maximum(a, b)).ravel()
    uniq, corner_edge = np.unique(key, return_inverse=True)
    edges = np.stack([uniq // n_v, uniq % n_v], -1)
    return edges, corner_edge


def _tile(x0, x1, M=None, **kw):
    V, F = _grid(x0, x1, **kw)
    M = np.eye(4) if M is None else M
    local = (V - M[:3, 3]) @ M[:3, :3]              # the tile's own space, for a rotation M
    edges, ce = _topology(F, len(V))
    return bn.prepare(local.astype(np.float32), F, edges, ce, np.zeros(len(edges), bool), M), V, F


def test_prepare_finds_the_border():
    b, V, F = _tile(0.0, 1.0)
    assert len(b["keys"]) == 4 * 8                  # the outline of a 9 x 9 grid
    assert b["n_corners"] == F.size


def test_two_neighbours_get_the_same_normal():
    rot = np.eye(4)
    c, s = np.cos(0.7), np.sin(0.7)
    rot[:3, :3] = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    rot[:3, 3] = (5.0, -2.0, 1.0)
    a, _Va, _Fa = _tile(0.0, 1.0)
    b, _Vb, _Fb = _tile(1.0, 2.0, M=rot)
    reg = bn.Registry()
    reg.add("a", a)
    reg.built("a", "A")
    assert not reg.dirty
    reg.add("b", b)
    assert reg.dirty == {"a", "b"} and reg.stats["matched"] == 9
    assert [name for name, *_rest in reg.flush()] == ["A"] and reg.dirty == {"b"}    # B is not built yet
    reg._output(reg.tiles["a"])
    reg.built("b", "B")
    out = {name: (corners, normals, n) for name, corners, normals, n in reg.flush()}
    assert set(out) == {"A", "B"} and not reg.dirty
    for name, border, M in (("A", a, np.eye(4)), ("B", b, rot)):
        corners, normals, _n = out[name]
        world = normals.astype(np.float64) @ M[:3, :3].T
        assert np.allclose(np.linalg.norm(world, axis=1), 1.0, atol=1e-5)
        out[name] = world
    # both sides hold the same directions (each shared vertex has corners on both)
    ua = np.unique(np.round(out["A"], 4), axis=0)
    ub = np.unique(np.round(out["B"], 4), axis=0)
    assert len(ua) == len(ub) == 9 and np.allclose(ua, ub, atol=2e-4)


def test_parent_and_child_are_not_matched():
    child, _v, _f = _tile(0.0, 1.0)
    parent, _v, _f = _tile(0.0, 2.0, n=9, height=lambda x, y: 0.3 * np.sin(x) + 0.1 * x * y)
    reg = bn.Registry()
    reg.add("p", parent)
    reg.built("p", "P")
    reg.add("c", child)
    reg.built("c", "C")
    assert not reg.dirty and reg.stats["matched"] == 0


def test_a_corner_on_the_border_stays():
    a, _v, _f = _tile(0.0, 1.0, height=lambda x, y: 0.0 * x)
    b, _v, _f = _tile(1.0, 2.0, height=lambda x, y: 5.0 * (x - 1.0))     # a wall rising from the border: 79 degrees
    reg = bn.Registry()
    reg.add("a", a)
    reg.built("a", "A")
    reg.add("b", b)
    reg.built("b", "B")
    assert reg.stats["matched"] == 0


def test_a_tile_that_leaves_and_comes_back_counts_once():
    a, _v, _f = _tile(0.0, 1.0)
    b, _v, _f = _tile(1.0, 2.0)
    reg = bn.Registry()
    reg.add("a", a)
    reg.built("a", "A")
    reg.add("b", b)
    reg.built("b", "B")
    first = reg.tiles["a"].total.copy()
    reg.flush()
    reg.remove("b")
    assert "b" not in reg.tiles and all("b" not in there for there in reg.buckets.values())
    reg.add("b", b)
    reg.built("b", "B")
    assert np.allclose(reg.tiles["a"].total, first)
    assert reg.dirty == {"b"}                         # only the one that came back is written


def test_overlapping_tiles_take_the_neighbours_inner_normal():
    """RealityCapture's way: each tile runs into its neighbour with triangles of its own, no vertex shared."""
    wave = lambda x, y: 0.2 * np.sin(2.0 * x) + 0.05 * y          # noqa: E731
    a, Va, _Fa = _tile(0.0, 1.2, n=25, height=wave)
    b, Vb, _Fb = _tile(0.93, 2.0, n=23, height=wave)              # 0.27 of overlap, other vertices
    assert not len(np.intersect1d(a["keys"], b["keys"]))
    reg = bn.Registry()
    reg.add("a", a)
    reg.built("a", "A")
    reg.add("b", b)
    reg.built("b", "B")
    ta, tb = reg.tiles["a"], reg.tiles["b"]
    assert not ta.merged.any() and ta.near_hit.any() and tb.near_hit.any()
    # the border that lies within the other tile: x = 1.2 for a, x = 0.93 for b; and of the outer rim (y = 0 or 1,
    # where both tiles end) only what is within a cell of the other's inner vertices. Never the far ends
    xa = a["cell"][:, 0] * bn.GRID
    assert (np.abs(xa[ta.near_hit] - 1.2) < 1e-6).sum() >= 23 and (xa[ta.near_hit] > 0.93 - 0.2).all()
    xb = b["cell"][:, 0] * bn.GRID
    assert (np.abs(xb[tb.near_hit] - 0.93) < 1e-6).sum() >= 21 and (xb[tb.near_hit] < 1.2 + 0.2).all()
    # and the normal taken is the surface's there, closer than the tile's own half view of it
    at = ta.near_hit & (np.abs(xa - 1.2) < 1e-6)
    p = a["cell"][at] * bn.GRID
    true = np.stack([-0.4 * np.cos(2.0 * p[:, 0]), np.full(len(p), -0.05), np.ones(len(p))], -1)
    true /= np.linalg.norm(true, axis=1)[:, None]
    took = ta.near[at] / np.linalg.norm(ta.near[at], axis=1)[:, None]
    own = a["acc"][at] / np.linalg.norm(a["acc"][at], axis=1)[:, None]
    err = lambda n: np.degrees(np.arccos(np.clip((n * true).sum(axis=1), -1, 1))).max()   # noqa: E731
    assert err(took) < 0.5 * err(own)
    out = {name: (corners, normals) for name, corners, normals, _n in reg.flush()}
    assert set(out) == {"A", "B"} and len(out["A"][0]) == len(out["A"][1])
