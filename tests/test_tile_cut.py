"""Where overlapping tiles are cut (tileset.tile_cut): the plan, without Blender."""
import numpy as np

from blender_ogc3dtiles.tileset.tile_cut import Registry


def _box(lo, hi, axes=None):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    U = np.eye(3) if axes is None else np.asarray(axes, float)
    return (U.T @ ((lo + hi) / 2)), U * ((hi - lo) / 2)[:, None]


def _add(r, key, lo, hi, axes=None):
    c, h = _box(lo, hi, axes)
    return r.add(key, key, c, h, np.eye(4))


def test_two_neighbours_are_cut_at_the_middle_of_their_overlap_where_the_other_is():
    r = Registry()
    _add(r, "a", (0, 0, 0), (1.02, 1, 1))
    _add(r, "b", (0.98, 0.2, 0), (2, 1.5, 1))
    plan = r.plan(["a", "b"])
    (ax, side, v, lo, hi), = plan["a"]
    assert (ax, side, v) == (0, 1, 1.0)              # a, the lower one, loses what is above x = 1 ...
    assert lo[1] == 0.2 and hi[1] == 1.5             # ... between b's sides
    (ax, side, v, lo, hi), = plan["b"]
    assert (ax, side, v) == (0, -1, 1.0) and lo[1] == 0.0 and hi[1] == 1.0


def test_a_tile_inside_another_and_tiles_apart_are_left_alone():
    r = Registry()
    _add(r, "parent", (0, 0, 0), (2, 2, 2))
    _add(r, "child", (0, 0, 0), (1.01, 1.01, 1.01))
    _add(r, "far", (5, 0, 0), (6, 1, 1))
    assert r.plan(["parent", "child", "far"]) == {"parent": (), "child": (), "far": ()}


def test_only_the_tiles_shown_count_and_the_plan_follows_them():
    r = Registry()
    _add(r, "a", (0, 0, 0), (1.1, 1, 1))             # a coarse neighbour: a wide band
    _add(r, "b", (0.9, 0, 0), (4, 1, 1))
    _add(r, "b_child", (0.98, 0, 0), (2, 1, 1))      # a fine one: a narrow band, elsewhere
    assert r.plan(["a", "b"])["a"][0][2] == 1.0
    assert r.plan(["a", "b_child"])["a"][0][2] == 1.04
    assert "b" not in r.plan(["a", "b_child"])


def test_boxes_with_the_same_axes_in_another_order_meet_and_other_axes_do_not():
    r = Registry()
    _add(r, "a", (0, 0, 0), (1.02, 1, 1))
    c, h = _box((0.98, 0, 0), (2, 1, 1))
    r.add("b", "b", c, h[[2, 0, 1]] * np.array([[-1], [1], [1]]), np.eye(4))    # same box, axes shuffled
    assert r.plan(["a", "b"])["a"][0][:3] == (0, 1, 1.0)
    t = np.radians(30)
    turned = [[np.cos(t), np.sin(t), 0], [-np.sin(t), np.cos(t), 0], [0, 0, 1]]
    _add(r, "c", (0.9, 0, 0), (2, 1, 1), turned)
    assert r.plan(["a", "c"]) == {"a": (), "c": ()}  # each among the boxes of its own axes


def test_a_box_that_does_not_fit_its_vertices():
    r = Registry()
    _add(r, "a", (0, 0, 0), (1, 1, 1))
    assert r.fits("a", (0.001, 0, 0), (1, 1, 0.999))
    assert not r.fits("a", (0.2, 0, 0), (1, 1, 1))
    r.loose("a")
    assert r.plan(["a"]) == {}
