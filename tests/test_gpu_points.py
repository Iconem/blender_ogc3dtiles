"""The clip arrays of the GPU point view, and its shader's clip rule replayed in Python."""
from blender_ogc3dtiles import gpu_points as gp
from blender_ogc3dtiles.clipping import mode_op

IDENTITY = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
SQUARE = [(0, 0), (10, 0), (10, 10), (0, 10)]


def _cut(point, mode, boxes, loops):
    """What the vertex shader decides for a world point: True = cut."""
    op, outside = mode_op(mode)
    clip, box_rows, frame, poly, edges, _left = gp.clip_uniforms({"op": op, "outside": outside}, boxes,
                                                                 IDENTITY[:2], loops)
    w = (*point, 1.0)
    dot = lambda row: sum(a * b for a, b in zip(row, w))
    use_max = clip[2] > 0.5
    acc = 0.0 if use_max else 1.0
    terms = []
    for i in range(int(clip[0])):
        u = [dot(box_rows[(3 * i + r) * 4:(3 * i + r) * 4 + 4]) for r in range(3)]
        terms.append(1.0 if all(abs(v) < 1.0 for v in u) else 0.0)
    qx, qy = dot(frame[0:4]), dot(frame[4:8])
    for p in range(int(clip[1])):
        e0, n = int(poly[4 * p]), int(poly[4 * p + 1])
        inside = False
        for e in range(e0, e0 + n):
            ax, ay, bx, by = edges[4 * e:4 * e + 4]
            if (ay > qy) != (by > qy) and qx < (bx - ax) * (qy - ay) / (by - ay) + ax:
                inside = not inside
        terms.append(1.0 if inside else 0.0)
    for t in terms:
        t = 1.0 - t if clip[3] > 0.5 else t
        acc = max(acc, t) if use_max else min(acc, t)
    return acc > 0.5


def test_keep_inside_a_box():
    half = [[0.5, 0, 0, 0], [0, 0.5, 0, 0], [0, 0, 0.5, 0], [0, 0, 0, 1]]        # world to the unit cube: 2 m half size
    assert not _cut((1, 1, 1), "KEEP_ANY", [half], [])
    assert _cut((3, 0, 0), "KEEP_ANY", [half], [])
    assert _cut((1, 1, 1), "CUT_ANY", [half], [])
    assert not _cut((3, 0, 0), "CUT_ANY", [half], [])


def test_outline_and_box_modes():
    far = [[1, 0, 0, -100], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]             # a unit box around x = 100
    inside_square, outside_both = (5, 5, 3), (50, 50, 0)
    assert _cut(inside_square, "CUT_ANY", [far], [SQUARE])
    assert not _cut(inside_square, "CUT_ALL", [far], [SQUARE])                     # inside one of the two only
    assert not _cut(inside_square, "KEEP_ANY", [far], [SQUARE])
    assert _cut(inside_square, "KEEP_ALL", [far], [SQUARE])
    assert _cut(outside_both, "KEEP_ANY", [far], [SQUARE])
    assert not _cut(outside_both, "CUT_ANY", [far], [SQUARE])


def test_what_does_not_fit_is_named():
    loops = [SQUARE] * (gp.MAX_POLY + 2)
    clip, _b, _f, _p, _e, left = gp.clip_uniforms({"op": "MAXIMUM"}, [IDENTITY] * (gp.MAX_BOX + 1), IDENTITY[:2], loops)
    assert clip[0] == gp.MAX_BOX and clip[1] == gp.MAX_POLY
    assert "1 boxes" in left and "2 outlines" in left


def test_colour_correction_uniforms_and_saturation():
    """The scene properties of a tileset's Color correction as the shader's numbers, and the shader's
    saturation step against HSV (Blender's Hue/Saturation node scales S, clamped at 1)."""
    import colorsys
    from blender_ogc3dtiles.shader_params import key
    uid = "abcd1234"
    assert gp.colour_uniforms({}, uid) is None                       # nothing written: nothing to do
    scene = {key(f"color {uid} Gamma"): [0.2, 0.0, -0.1], key(f"color {uid} Gain"): [0.5, 0.0, 0.0],
             key(f"color {uid} Exposure Gain"): 1.0, key(f"color {uid} Saturation"): 0.5,
             key(f"color {uid} Contrast"): 0.1}
    gamma, gain, contrast = gp.colour_uniforms(scene, uid)
    assert gamma == [1.2, 1.0, 0.9, 1.0] and gain == [3.0, 2.0, 2.0, 1.5] and contrast == 0.1
    for c in ((0.8, 0.4, 0.2), (0.1, 0.9, 0.5), (0.3, 0.3, 0.3)):
        for sat in (0.0, 0.5, 1.5, 4.0):
            mx, mn = max(c), min(c)
            got = [mx + (v - mx) * min(sat, mx / (mx - mn)) for v in c] if mx > mn else list(c)
            h, s, v = colorsys.rgb_to_hsv(*c)
            want = colorsys.hsv_to_rgb(h, min(s * sat, 1.0), v)
            assert all(abs(a - b) < 1e-9 for a, b in zip(got, want))
