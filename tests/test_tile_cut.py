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


# ── the cut on arrays ─────────────────────────────────────────────────────────────────────────────────────────
def _grid(n=8, size=1.0):
    """A flat square of n x n cells, two triangles each, in the plane z = 0."""
    g = np.linspace(0.0, size, n + 1)
    X = np.array([(x, y, 0.0) for y in g for x in g])
    F = []
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            F += [(a, a + 1, a + n + 2), (a, a + n + 2, a + n + 1)]
    return X, np.array(F, dtype=np.int32)


def _area(P):
    return 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)


BIG = ((-9.0, -9.0, -9.0), (9.0, 9.0, 9.0))


def test_a_plane_through_the_triangles_splits_them_and_keeps_the_area_on_its_side():
    from blender_ogc3dtiles.tileset.tile_cut import cut_triangles
    X, F = _grid()
    cut = cut_triangles(X, F, ((0, 1, 0.3, *BIG),))          # what is above x = 0.3 goes
    V = cut.point(X)
    assert V[:, 0].max() <= 0.3 + 1e-9
    assert abs(_area(V[cut.faces]).sum() - 0.3) < 1e-9
    # the points of the cut are shared by the faces on each side of an edge: 8 rows cross 2 edges and a diagonal
    assert len(cut.new_ids) == 17
    # the winding is kept
    n = np.cross(V[cut.faces][:, 1] - V[cut.faces][:, 0], V[cut.faces][:, 2] - V[cut.faces][:, 0])
    assert (n[:, 2] > 0).all()


def test_values_of_corners_vertices_and_faces_follow_the_cut():
    from blender_ogc3dtiles.tileset.tile_cut import cut_triangles
    X, F = _grid()
    cut = cut_triangles(X, F, ((0, -1, 0.55, *BIG),))         # what is below x = 0.55 goes
    V = cut.point(X)
    uv = cut.corner(X[F].reshape(-1, 3)[:, :2])               # a UV map equal to the position
    assert np.allclose(uv, V[cut.faces].reshape(-1, 3)[:, :2], atol=1e-12)
    face = cut.face(np.arange(len(F)))
    mid = X[F].mean(axis=1)
    assert np.allclose(mid[face][:, 1], V[cut.faces].mean(axis=1)[:, 1], atol=0.07)
    ids = cut.point(np.arange(len(X)), nearest=True)          # a whole number: the nearest vertex's
    assert np.abs(X[ids] - V).max() <= 0.125 / 2 + 1e-9


def test_a_plane_on_the_vertices_makes_no_sliver_and_a_far_one_touches_nothing():
    from blender_ogc3dtiles.tileset.tile_cut import cut_triangles
    X, F = _grid()
    cut = cut_triangles(X, F, ((0, 1, 0.5, *BIG),))           # along a row of vertices
    assert len(cut.new_ids) == 0 and len(cut.faces) == len(F) // 2
    assert cut_triangles(X, F, ((0, 1, 2.0, *BIG),)) is None
    assert cut_triangles(X, F, ()) is None


def test_two_planes_meet_in_a_corner_and_a_cut_stops_where_its_neighbour_does():
    from blender_ogc3dtiles.tileset.tile_cut import cut_triangles
    X, F = _grid()
    cut = cut_triangles(X, F, ((0, 1, 0.3, *BIG), (1, 1, 0.7, *BIG)))
    V = cut.point(X)
    assert abs(_area(V[cut.faces]).sum() - 0.3 * 0.7) < 1e-9
    # a neighbour that covers only y below 0.5: the faces whose middle is beyond are left whole
    cut = cut_triangles(X, F, ((0, 1, 0.3, (-9.0, -9.0, -9.0), (9.0, 0.5, 9.0)),))
    V = cut.point(X)
    assert abs(_area(V[cut.faces]).sum() - (0.3 * 0.5 + 0.5)) < 1e-9


def test_the_pairs_on_one_face_of_a_tile_share_a_plane_and_keep_it_when_a_tile_comes():
    r = Registry()
    _add(r, "top", (0, 0.98, 0), (2, 2, 1))
    _add(r, "left", (0, 0, 0), (1.02, 1.02, 1))              # its top is at 1.02, its neighbour's at 1.03:
    _add(r, "right", (0.98, 0, 0), (2, 1.03, 1))             # each pair alone would have its own middle
    plan = r.plan(["top", "left", "right"])
    ys = {c[2] for c in plan["top"] if c[0] == 1}
    assert ys == {1.0}                                       # the middle of what the two overlaps have in common
    assert [c[2] for c in plan["left"] if c[0] == 1] == [1.0]
    assert [c[2] for c in plan["right"] if c[0] == 1] == [1.0]
    # a third tile under the same face, lower: the plane the others have stays (within the middle half)
    _add(r, "more", (1.9, 0, 0), (3, 1.016, 1))
    _add(r, "top2", (1.9, 0.98, 0), (3, 2, 1))
    plan = r.plan(["top", "left", "right", "more", "top2"])
    assert {c[2] for k in plan for c in plan[k] if c[0] == 1} == {1.0}
    # no tile loses the same place to two neighbours in turn: every point of the corner has one owner
    for x, y in ((0.99, 0.99), (1.01, 0.99), (0.99, 1.01), (1.01, 1.01), (1.004, 1.007), (0.996, 0.993)):
        owners = [k for k in ("top", "left", "right")
                  if all(not (lo[0] < x < hi[0] and lo[1] < y < hi[1] and ((x, y)[a] - v) * s > 0)
                         for a, s, v, lo, hi in plan[k])
                  and r.tiles[k].lo[0] < x < r.tiles[k].hi[0] and r.tiles[k].lo[1] < y < r.tiles[k].hi[1]]
        assert len(owners) == 1, (x, y, owners)


# ── neighbours that hold the same triangles ───────────────────────────────────────────────────────────────────
def _strip():
    """Two tiles of a 8 x 8 grid: a holds the triangles left of a jagged line, b those right of it, and both
    the triangles within a column of it."""
    X, F = _grid()
    mid = X[F].mean(axis=1)
    line = 0.5 + 0.2 * np.sin(mid[:, 1] * 9.0)                # the border wanders 0.2 either way
    return X, F, np.flatnonzero(mid[:, 0] < line + 0.13), np.flatnonzero(mid[:, 0] > line - 0.13)


def test_the_triangles_two_tiles_both_hold_are_found_whatever_their_frames_rounding():
    from blender_ogc3dtiles.tileset.tile_cut import same_faces
    X, F, a, b = _strip()
    far = np.array([4.2e6, 1.0e6, 4.7e6])                     # ECEF: single floats there are 0.5 m apart
    Xa = (X.astype(np.float32).astype(np.float64)) + far
    Xb = ((X + 1e-6).astype(np.float32).astype(np.float64)) + far    # the other tile's rounding
    CA, CB = Xa[F[a]].mean(axis=1), Xb[F[b]].mean(axis=1)
    got = same_faces(CA, CB, 0.125)
    assert set(a[got]) == set(a) & set(b) and len(got) > 20
    assert len(same_faces(CA, CB + 0.01, 0.125)) == 0         # a centimetre off: other triangles


def test_dropped_triangles_leave_the_rest_as_it_was():
    from blender_ogc3dtiles.tileset.tile_cut import cut_triangles
    X, F = _grid()
    cut = cut_triangles(X, F, (), drop=np.array([0, 5, 9]))
    assert len(cut.faces) == len(F) - 3 and len(cut.new_ids) == 0
    assert abs(_area(cut.point(X)[cut.faces]).sum() - (1.0 - 3 * 0.125 * 0.125 / 2)) < 1e-12
    assert cut_triangles(X, F, (), drop=np.empty(0, dtype=np.intp)) is None


def test_of_two_tiles_with_the_same_triangles_one_keeps_them_and_a_tile_cut_at_planes_keeps_its_own():
    from blender_ogc3dtiles.tileset.tile_cut import Same
    s = Same()
    for k, x in (("a", 0.0), ("b", 0.9), ("c", 5.0)):
        s.add(k, k, np.eye(4), "g")
        s.bounds(k, (x, 0, 0), (x + 1, 1, 1))
    s.add("other", "other", np.eye(4), "h")                   # another tileset, at the same place
    s.bounds("other", (0, 0, 0), (1, 1, 1))
    assert s.plan(["a", "b", "c", "other"]) == {"a": (), "b": ("a",), "c": (), "other": ()}
    assert s.plan(["b", "c"]) == {"b": (), "c": ()}           # a is not shown: b keeps what it has
    assert s.plan(["a", "b"], planes=["b"]) == {"a": ("b",)}  # b is cut at planes: it keeps the triangles


def test_a_tileset_is_of_the_same_triangles_kind_when_nearly_all_doubled_triangles_are_the_neighbours_own():
    from blender_ogc3dtiles.tileset.tile_cut import Same, pair_vote
    X, F, a, b = _strip()
    PA, PB = X[F[a]], X[F[b]]
    doubled, same = pair_vote(PA.mean(axis=1), PA, PB.mean(axis=1), PB, 0.125)
    assert doubled > 20 and same == doubled
    # the neighbour has the surface there, with other triangles (its own diagonal): doubled, not the same
    Fb = F[b].copy()
    PB2 = X[Fb] + np.array([0.04, 0.02, 0.0])
    doubled, same = pair_vote(PA.mean(axis=1), PA, PB2.mean(axis=1), PB2, 0.125)
    assert doubled > 20 and same == 0
    s = Same()
    assert s.vote("g", ("a", "b"), 40, 40) is None            # too few yet
    assert s.vote("g", ("a", "b"), 40, 40) is None            # the same pair again does not count
    assert s.vote("g", ("a", "c"), 40, 39) == "same"
    assert s.vote("h", ("x", "y"), 100, 50) == "plane"
    for i in range(10):
        kind = s.vote("k", ("p", i), 0, 0)                    # nothing doubled in ten pairs: planes, as before
    assert kind == "plane"
