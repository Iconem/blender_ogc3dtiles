"""Point clouds drawn by the add-on's own GPU calls in the viewport (beta, a first trial).

Blender shows a point tile through its *Points* Geometry Nodes modifier: every tile is evaluated, and EEVEE or
Workbench draws what comes out. Here the viewport draws the tiles' points itself instead, as the Point Cloud
Visualizer add-on does: one GPU batch per tile (12 bytes of position and 4 of colour a point), one draw call each,
and everything else worked out per point in the vertex shader.

What it is: a view. The tiles stay Blender objects, and an F12 render uses them as before. While the view is on,
their *Points* modifier is off in the viewport (not in renders), so Blender neither evaluates nor draws them.

What the shader takes from the scene, live:

* the look of Nodes: Material. Lit: each point shaded as a small sphere by the scene's first sun (or a light
  from the upper left without one), not by the world or the other lamps. Shadeless: the colours as they are.
  Clay: one colour, shaded the same way. X-ray: points add their light and hide nothing, with Strength and Tint;
  the sum is made on the screen's values, not on linear light, so it is close to EEVEE's and not equal;
* *Point radius* (LOD / Streaming). Attenuated: the tile's radius (0.6 x its spacing x Point scale) at the point's
  own distance, clamped between Min and Max pixels, where the modifier takes one distance for the whole view.
  Per tile, Uniform: the radius in metres, at least one pixel. Screen pixels: the same size for every point;
* *Adaptive size under finer tiles*: a coarse tile's points shrink where finer tiles are shown over them
  (tileset.octree_mask), from the same integer the modifier reads;
* clipping: the boxes and outlines of the tileset, up to MAX_BOX boxes, MAX_POLY outlines and MAX_EDGE edges;
* raster overlays: up to two a tile, mixed over the point colours;
* *Color correction* of the tileset (color_correct): gamma, gain, exposure, saturation and contrast, with the
  formulas of the nodes of its shader group, from the same scene properties.

What it does not do: metadata colours, relight controls, terrain blending, splats, the Cycles viewport,
selection. Colours go through the Standard view transform whatever the scene's is.
"""
from __future__ import annotations

import time

import bpy

MOD = "Points"                       # io.POOL_MODS[0]: the modifier of a point tile
COLOUR = "Col"
CFG_PROP = "ogc_clip"                # clip_nodes.CFG_PROP, on a tileset root that is clipped
BUILD_MS = 8.0                       # of one redraw spent building batches; the rest at the next one
TIMER_S = 0.25
MAX_BOX, MAX_POLY, MAX_EDGE = 8, 16, 128
LOOKS = {"LIT": 0, "SHADELESS": 1, "XRAY": 2, "CLAY": 3}
OVERLAY_TAG = "OGC3D Overlay "

VERT = """
vec3 to_linear(vec3 c) { return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c)); }

void main()
{
  vec4 world = model * vec4(pos, 1.0);
  int nb = int(clip.x), np = int(clip.y);
  if (nb + np > 0) {
    // one term per volume: inside it (or outside, clip.w), combined with max (clip.z) or min; 1 = cut
    float acc = clip.z > 0.5 ? 0.0 : 1.0;
    for (int i = 0; i < nb; i++) {
      vec3 u = vec3(dot(box_rows[3 * i], world), dot(box_rows[3 * i + 1], world), dot(box_rows[3 * i + 2], world));
      float t = all(lessThan(abs(u), vec3(1.0))) ? 1.0 : 0.0;
      t = clip.w > 0.5 ? 1.0 - t : t;
      acc = clip.z > 0.5 ? max(acc, t) : min(acc, t);
    }
    vec2 q = vec2(dot(frame_rows[0], world), dot(frame_rows[1], world));
    for (int p = 0; p < np; p++) {
      int e0 = int(poly[p].x), e1 = e0 + int(poly[p].y);
      bool inside = false;
      for (int e = e0; e < e1; e++) {
        vec4 E = edges[e];
        if ((E.y > q.y) != (E.w > q.y) && q.x < (E.z - E.x) * (q.y - E.y) / (E.w - E.y) + E.x) inside = !inside;
      }
      float t = inside ? 1.0 : 0.0;
      t = clip.w > 0.5 ? 1.0 - t : t;
      acc = clip.z > 0.5 ? max(acc, t) : min(acc, t);
    }
    if (acc > 0.5) {
      gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
      gl_PointSize = 0.0;
      v_color = vec4(0.0);
      return;
    }
  }
  vec4 p = mvp * vec4(pos, 1.0);
  gl_Position = p;
  // under finer tiles: 3 bits per octant of the tile's box, the number of finer levels shown there
  float r = radius;
  int mask = int(oct_mask);
  if (mask != 0) {
    vec3 d = pos - oct[0].xyz;
    int o = (dot(d, oct[1].xyz) > 0.0 ? 1 : 0) + (dot(d, oct[2].xyz) > 0.0 ? 2 : 0) + (dot(d, oct[3].xyz) > 0.0 ? 4 : 0);
    r /= exp2(float((mask >> (3 * o)) & 7));
  }
  // the diameter in pixels of a point of this radius, at this point's own distance (w is 1 in an orthographic view)
  float px = 2.0 * r * px_per_m / max(p.w, 1e-6);
  gl_PointSize = clamp(mix(px, fixed_px, screen), min_px, max_px);
  vec3 c = to_linear(color.rgb);
  if (ovl_fac.x > 0.0) {
    vec4 t = textureLod(ovl0, uv0 * ovl_map[0].zw + ovl_map[0].xy, 0.0);
    c = mix(c, t.rgb, ovl_fac.x * t.a);
  }
  if (ovl_fac.y > 0.0) {
    vec4 t = textureLod(ovl1, uv1 * ovl_map[1].zw + ovl_map[1].xy, 0.0);
    c = mix(c, t.rgb, ovl_fac.y * t.a);
  }
  if (cc_gamma.w > 0.5) {
    // color_correct's group: power, gain (x exposure), then the Hue/Saturation and Brightness/Contrast nodes
    c = pow(max(c, vec3(0.0)), cc_gamma.xyz) * cc_gain.xyz;
    float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
    if (mx > mn) c = mx + (c - mx) * min(cc_gain.w, mx / (mx - mn));   // HSV saturation x w, at most 1
    c = max((1.0 + contrast) * c - 0.5 * contrast, vec3(0.0));
  }
  if (look == 3) c = clay.rgb;
  if (look == 2) c = mix(c, tint.rgb, tint.a) * strength;
  v_color = vec4(c, 1.0);
}
"""
FRAG = """
vec3 to_screen(vec3 c) { return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c)); }

void main()
{
  vec2 d = gl_PointCoord * 2.0 - 1.0;
  float r2 = dot(d, d);
  if (r2 > 1.0) discard;
  vec3 c = v_color.rgb;
  if (look == 0 || look == 3) {
    // the point as a small sphere: its normal in view space, lit by one light and a little from everywhere
    vec3 n = vec3(d.x, -d.y, sqrt(1.0 - r2));
    c *= 0.4 + 0.75 * max(dot(n, light.xyz), 0.0);
  }
  fragColor = vec4(to_screen(clamp(c, 0.0, 1.0)), 1.0);
}
"""

_state = {"handle": None, "shader": None, "batches": {}, "names": [], "roots": {}, "points": 0, "tiles": 0,
          "draw_ms": 0.0, "build_ms": 0.0, "pending": 0, "error": "", "blank": None, "loops": {}, "note": "", "overlays": False, "colour": {}}


def _shader():
    if _state["shader"] is None:
        import gpu
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant("MAT4", "mvp")
        info.push_constant("MAT4", "model")
        for name in ("radius", "px_per_m", "fixed_px", "screen", "min_px", "max_px", "oct_mask", "strength", "contrast"):
            info.push_constant("FLOAT", name)
        info.push_constant("INT", "look")
        for name in ("clip", "clay", "tint", "light", "ovl_fac", "cc_gamma", "cc_gain"):
            info.push_constant("VEC4", name)
        info.push_constant("VEC4", "oct", 4)
        info.push_constant("VEC4", "ovl_map", 2)
        info.push_constant("VEC4", "frame_rows", 2)
        info.push_constant("VEC4", "box_rows", MAX_BOX * 3)
        info.push_constant("VEC4", "poly", MAX_POLY)
        info.push_constant("VEC4", "edges", MAX_EDGE)
        info.sampler(0, "FLOAT_2D", "ovl0")
        info.sampler(1, "FLOAT_2D", "ovl1")
        info.vertex_in(0, "VEC3", "pos")
        info.vertex_in(1, "VEC4", "color")
        info.vertex_in(2, "VEC2", "uv0")
        info.vertex_in(3, "VEC2", "uv1")
        iface = gpu.types.GPUStageInterfaceInfo("ogc3d_gpu_points")
        iface.flat("VEC4", "v_color")
        info.vertex_out(iface)
        info.fragment_out(0, "VEC4", "fragColor")
        info.vertex_source(VERT)
        info.fragment_source(FRAG)
        _state["shader"] = gpu.shader.create_from_info(info)
    return _state["shader"]


def _is_point_tile(o) -> bool:
    return o.type == "MESH" and "tile_url" in o and o.modifiers.get(MOD) is not None and not o.get("splats")


def _material(o):
    mat = o.active_material
    if mat is None:
        mod = o.modifiers.get(MOD)
        for k in (mod.keys() if mod is not None else ()):
            if isinstance(mod[k], bpy.types.Material):
                return mod[k]
    return mat


def _overlays(o) -> list:
    """The raster overlays of a point tile, in their order, read from its material's overlay nodes:
    [(point attribute of the coordinates, image, (tx, ty, sx, sy), opacity)], two at most."""
    mat = _material(o)
    nt = mat.node_tree if mat is not None else None
    if nt is None:
        return []
    out = []
    for tex in nt.nodes:
        if tex.type != "TEX_IMAGE" or not tex.name.startswith(OVERLAY_TAG) or tex.image is None:
            continue
        base = tex.name[:-len(" Tex")]
        mp, uv, fac, mix = (nt.nodes.get(base + s) for s in (" Map", " UV", " Factor", " Mix"))
        if mp is None or uv is None or uv.type != "ATTRIBUTE":
            continue
        loc, sc = mp.inputs["Location"].default_value, mp.inputs["Scale"].default_value
        out.append((int(mix.get("ogc_order", 0)) if mix is not None else 0, uv.attribute_name, tex.image,
                    (loc[0], loc[1], sc[0], sc[1]), float(fac.inputs[0].default_value) if fac is not None else 1.0))
    return [t[1:] for t in sorted(out, key=lambda t: t[0])[:2]]


def _colour_uid(o) -> str:
    """The tileset whose *Color correction* this tile's material carries (the end of its group's name), or ''."""
    from .color_correct import MARK, NODE
    mat = _material(o)
    nt = mat.node_tree if mat is not None else None
    for n in (nt.nodes if nt is not None else ()):
        if n.type == "GROUP" and n.get(MARK) and n.node_tree is not None and n.node_tree.name.startswith(NODE + " "):
            return n.node_tree.name[len(NODE) + 1:]
    return ""


def colour_uniforms(scene, uid: str):
    """(cc_gamma, cc_gain, contrast) of a tileset from the scene properties its shader group reads
    (color_correct.set_params: each stored as its offset from the value that changes nothing), or None when
    they change nothing."""
    from .shader_params import key

    def get(name, default):
        v = scene.get(key(f"color {uid} {name}"), default)
        return [float(x) for x in v] if hasattr(v, "__len__") else float(v)

    gamma, gain = get("Gamma", (0.0, 0.0, 0.0)), get("Gain", (0.0, 0.0, 0.0))
    exposure, sat, contrast = get("Exposure Gain", 0.0), get("Saturation", 0.0), get("Contrast", 0.0)
    if not any((*gamma, *gain, exposure, sat, contrast)):
        return None
    return ([g + 1.0 for g in gamma] + [1.0], [(g + 1.0) * (exposure + 1.0) for g in gain] + [sat + 1.0], contrast)


def _batch(o, uv_names):
    """A GPU batch of the tile's points: positions in the mesh's own space, colours as stored (sRGB bytes),
    and the coordinates of up to two overlays."""
    import gpu
    import numpy as np
    me = o.data
    n = len(me.vertices)
    if not n:
        return None, 0
    co = np.empty(n * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    rgba = np.full((n, 4), 255, dtype=np.uint8)
    attr = me.color_attributes.get(COLOUR) or me.attributes.get(COLOUR)
    if attr is not None and attr.domain == "POINT" and len(attr.data) == n:
        c = np.empty(n * 4, dtype=np.float32)
        attr.data.foreach_get("color", c)
        c = np.clip(c.reshape(-1, 4)[:, :3], 0.0, 1.0)
        # scene linear to sRGB bytes: 8 bits hold the dark colours there, and the shader takes them back
        srgb = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)
        rgba[:, :3] = (srgb * 255.0 + 0.5).astype(np.uint8)
    fmt = gpu.types.GPUVertFormat()
    fmt.attr_add(id="pos", comp_type="F32", len=3, fetch_mode="FLOAT")
    fmt.attr_add(id="color", comp_type="U8", len=4, fetch_mode="INT_TO_FLOAT_UNIT")
    fmt.attr_add(id="uv0", comp_type="F32", len=2, fetch_mode="FLOAT")
    fmt.attr_add(id="uv1", comp_type="F32", len=2, fetch_mode="FLOAT")
    vbo = gpu.types.GPUVertBuf(fmt, n)
    vbo.attr_fill("pos", co.reshape(-1, 3))
    vbo.attr_fill("color", rgba)
    for i in range(2):
        uv = np.zeros(n * 2, dtype=np.float32)
        a = me.attributes.get(uv_names[i]) if i < len(uv_names) else None
        if a is not None and a.domain == "POINT" and a.data_type == "FLOAT2" and len(a.data) == n:
            a.data.foreach_get("vector", uv)
        vbo.attr_fill(f"uv{i}", uv.reshape(-1, 2))
    return gpu.types.GPUBatch(type="POINTS", buf=vbo), n


def _sizes(props, height_px, p11):
    """(px_per_m, fixed_px, screen, min_px, max_px, uniform radius or None) for the scene's Point radius mode."""
    mode = getattr(props, "point_radius_mode", "ADAPTIVE")
    px_per_m = abs(float(p11)) * float(height_px) / 2.0
    if mode == "SCREEN":
        return px_per_m, float(props.point_px), 1.0, 1.0, 512.0, None
    if mode == "ADAPTIVE":
        lo = float(props.point_adapt_min_px)
        return px_per_m, 0.0, 0.0, max(lo, 1.0), max(float(props.point_adapt_max_px), lo, 1.0), None
    return px_per_m, 0.0, 0.0, 1.0, 512.0, (float(props.point_radius) if mode == "UNIFORM" else None)


def clip_uniforms(cfg, box_matrices, frame_rows, loops):
    """The clip of one tileset as the shader's arrays. ``cfg``: the root's (clip_nodes.make_cfg);
    ``box_matrices``: world to each box's [-1, 1] cube, 4 x 4 rows; ``frame_rows``: the first two rows of world
    to the outlines' frame; ``loops``: the outlines there, [(x, y), ...] each.
    Returns (clip, box_rows, frame_rows, poly, edges, what was left out) with flat lists of floats."""
    left = []
    boxes = list(box_matrices)[:MAX_BOX]
    if len(box_matrices) > MAX_BOX:
        left.append(f"{len(box_matrices) - MAX_BOX} boxes")
    box_rows = [0.0] * (MAX_BOX * 12)
    for i, m in enumerate(boxes):
        for r in range(3):
            box_rows[(3 * i + r) * 4:(3 * i + r) * 4 + 4] = [float(v) for v in m[r]]
    poly = [0.0] * (MAX_POLY * 4)
    edges = [0.0] * (MAX_EDGE * 4)
    n_poly = n_edge = skipped = 0
    for loop in loops:
        if n_poly >= MAX_POLY or n_edge + len(loop) > MAX_EDGE or len(loop) < 3:
            skipped += len(loop) >= 3
            continue
        poly[n_poly * 4], poly[n_poly * 4 + 1] = float(n_edge), float(len(loop))
        for i, a in enumerate(loop):
            b = loop[(i + 1) % len(loop)]
            edges[n_edge * 4:n_edge * 4 + 4] = [float(a[0]), float(a[1]), float(b[0]), float(b[1])]
            n_edge += 1
        n_poly += 1
    if skipped:
        left.append(f"{skipped} outlines")
    clip = [float(len(boxes)), float(n_poly), 1.0 if cfg.get("op") == "MAXIMUM" else 0.0,
            1.0 if cfg.get("outside") else 0.0]
    fr = [float(v) for row in frame_rows for v in row]
    return clip, box_rows, fr, poly, edges, ", ".join(left)


def _helper_loops(name):
    """The outlines of a tileset from its hidden helper mesh (clip_nodes.update_helper): one flat n-gon each,
    in the root's frame. Kept by the mesh's address, which changes with every edit of an outline."""
    ob = bpy.data.objects.get(name) if name else None
    me = ob.data if ob is not None else None
    if me is None:
        return []
    key = (me.as_pointer(), len(me.vertices))
    got = _state["loops"].get(name)
    if got is None or got[0] != key:
        co = [v.co for v in me.vertices]
        got = _state["loops"][name] = (key, [[(co[i].x, co[i].y) for i in p.vertices] for p in me.polygons])
    return got[1]


def _clip_of(root):
    """The shader's clip arrays for a tileset root, or None without clipping. Boxes are read from their
    objects at each redraw, so a box being moved cuts as it moves."""
    from mathutils import Matrix
    from .clip_nodes import _cfg
    cfg = _cfg(root)
    if not cfg:
        return None
    mats = []
    for b in cfg.get("boxes", ()):
        obj = bpy.data.objects.get(b["obj"])
        if obj is not None:
            c, h = b["c"], b["h"]
            mats.append(Matrix.Diagonal((1.0 / h[0], 1.0 / h[1], 1.0 / h[2], 1.0)) @ Matrix.Translation(
                (-c[0], -c[1], -c[2])) @ obj.matrix_world.inverted_safe())
    loops = _helper_loops(cfg.get("helper"))
    if not mats and not loops:
        return None
    inv = root.matrix_world.inverted_safe()
    return clip_uniforms(cfg, mats, (inv[0], inv[1]), loops)


def _blank():
    if _state["blank"] is None:
        import gpu
        _state["blank"] = gpu.types.GPUTexture((1, 1), format="RGBA8",
                                               data=gpu.types.Buffer("FLOAT", 4, [0.0, 0.0, 0.0, 0.0]))
    return _state["blank"]


def _light(rv, scene):
    """The direction to the light in view space: the scene's first sun shown, or the upper left."""
    from mathutils import Vector
    for o in scene.objects:
        if o.type == "LIGHT" and o.data.type == "SUN" and not o.hide_viewport:
            v = rv.view_matrix.to_3x3() @ (o.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0)))
            if v.length > 1e-6:
                return (*v.normalized(), 0.0)
    return (*Vector((-0.4, 0.5, 0.75)).normalized(), 0.0)


def _draw():
    try:
        _draw_points()
    except Exception as e:                           # noqa: BLE001  (a draw handler that raises is called again)
        if _state["error"] != str(e):
            _state["error"] = str(e)
            print(f"[3DTiles] GPU points: {e}")


def _floats(shader, name, values, length, count) -> None:
    import gpu
    shader.uniform_vector_float(shader.uniform_from_name(name), gpu.types.Buffer("FLOAT", len(values), values),
                                length, count)


def _draw_points():
    import gpu
    from .io import OCTREE_BOX_PROP, OCTREE_MASK_PROP, tile_hidden
    from .materials import current_look
    context = bpy.context
    rv = context.region_data
    region = context.region
    scene = context.scene
    props = getattr(scene, "ogc3dtiles", None)
    if rv is None or region is None or props is None or not getattr(props, "gpu_points", False):
        return
    t0 = time.perf_counter()
    batches = _state["batches"]
    shader = _shader()
    px_per_m, fixed_px, screen, min_px, max_px, uniform = _sizes(props, region.height, rv.window_matrix[1][1])
    scale = float(getattr(props, "point_scale", 1.0))
    look = LOOKS.get(current_look(props), 0)
    under_finer = (getattr(props, "point_adaptive", True)
                   and getattr(props, "point_radius_mode", "ADAPTIVE") in ("ADAPTIVE", "AUTO"))
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(look != 2)             # X-ray: points hide nothing, opaque meshes still hide them
    gpu.state.blend_set("ADDITIVE" if look == 2 else "NONE")
    gpu.state.program_point_size_set(True)
    shader.bind()
    for name, v in (("px_per_m", px_per_m), ("fixed_px", fixed_px), ("screen", screen), ("min_px", min_px),
                    ("max_px", max_px), ("strength", float(props.xray_strength))):
        shader.uniform_float(name, v)
    shader.uniform_int("look", look)
    shader.uniform_float("clay", (*props.clay_color, 1.0))
    shader.uniform_float("tint", (*props.xray_tint, float(props.xray_tint_amount)))
    shader.uniform_float("light", _light(rv, scene))
    persp = rv.perspective_matrix
    objects = bpy.data.objects
    points = tiles = pending = 0
    built = 0.0
    clips, clip_set, notes = {}, object(), set()
    ccs, cc_set = {}, object()
    blank = _blank()
    for name in _state["names"]:
        o = objects.get(name)
        if o is None or tile_hidden(o):
            continue
        ovl = _overlays(o) if _state["overlays"] else []
        uv_names = tuple(t[0] for t in ovl)
        key = (o.get("tile_url"), o.data.as_pointer(), len(o.data.vertices), uv_names)
        got = batches.get(name)
        if got is None or got[0] != key:
            if built * 1000.0 >= BUILD_MS:
                pending += 1
                continue
            t1 = time.perf_counter()
            batch, n = _batch(o, uv_names)
            built += time.perf_counter() - t1
            got = batches[name] = (key, batch, n)
        if got[1] is None:
            continue
        root_name = _state["roots"].get(name, "")
        if root_name not in clips:
            root = objects.get(root_name) if root_name else None
            clips[root_name] = _clip_of(root) if root is not None else None
        clip = clips[root_name]
        if clip_set is not clip:                    # the arrays only when the tileset changes
            clip_set = clip
            if clip is None:
                shader.uniform_float("clip", (0.0, 0.0, 0.0, 0.0))
            else:
                shader.uniform_float("clip", clip[0])
                _floats(shader, "box_rows", clip[1], 4, MAX_BOX * 3)
                _floats(shader, "frame_rows", clip[2], 4, 2)
                _floats(shader, "poly", clip[3], 4, MAX_POLY)
                _floats(shader, "edges", clip[4], 4, MAX_EDGE)
                if clip[5]:
                    notes.add(clip[5])
        uid = _state["colour"].get(name, "")
        if uid not in ccs:
            ccs[uid] = colour_uniforms(scene, uid) if uid else None
        cc = ccs[uid]
        if cc_set is not cc:
            cc_set = cc
            shader.uniform_float("cc_gamma", cc[0] if cc else (1.0, 1.0, 1.0, 0.0))
            shader.uniform_float("cc_gain", cc[1] if cc else (1.0, 1.0, 1.0, 1.0))
            shader.uniform_float("contrast", cc[2] if cc else 0.0)
        mw = o.matrix_world
        shader.uniform_float("mvp", persp @ mw)
        shader.uniform_float("model", mw)
        shader.uniform_float("radius", uniform if uniform is not None
                             else float(o.get("point_radius_auto", o.get("point_radius", 0.05))) * scale)
        box = o.get(OCTREE_BOX_PROP) if under_finer else None
        mask = int(o.get(OCTREE_MASK_PROP, 0)) if box is not None and len(box) == 12 else 0
        shader.uniform_float("oct_mask", float(mask))
        if mask:
            _floats(shader, "oct", [v for i in range(4) for v in (*box[3 * i:3 * i + 3], 0.0)], 4, 4)
        fac, maps = [0.0, 0.0, 0.0, 0.0], [0.0] * 8
        for i in range(2):
            tex = blank
            if i < len(ovl):
                try:
                    tex = gpu.texture.from_image(ovl[i][1])
                    fac[i] = ovl[i][3]
                    maps[4 * i:4 * i + 4] = ovl[i][2]
                except Exception:                    # noqa: BLE001  (an image without pixels yet)
                    tex = blank
            shader.uniform_sampler(f"ovl{i}", tex)
        shader.uniform_float("ovl_fac", fac)
        _floats(shader, "ovl_map", maps, 4, 2)
        got[1].draw(shader)
        points += got[2]
        tiles += 1
    gpu.state.program_point_size_set(False)
    gpu.state.blend_set("NONE")
    gpu.state.depth_mask_set(False)
    gpu.state.depth_test_set("NONE")
    _state.update(points=points, tiles=tiles, pending=pending, build_ms=built * 1000.0,
                  draw_ms=(time.perf_counter() - t0 - built) * 1000.0,
                  note=("Not clipped by " + "; ".join(sorted(notes))) if notes else "")


def _redraw() -> None:
    wm = bpy.context.window_manager
    for win in (wm.windows if wm is not None else ()):
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def _modifiers(on: bool) -> int:
    """The point tiles' Points modifier off in the viewport while the view draws them (on in renders all along)."""
    n = 0
    for o in bpy.data.objects:
        mod = o.modifiers.get(MOD) if o.type == "MESH" and "tile_url" in o else None
        if mod is not None and not o.get("splats") and mod.show_viewport == on:
            mod.show_viewport = not on
            n += 1
    return n


def _tick():
    """The tiles to draw, looked up four times a second: tiles come and go with the stream."""
    scene = bpy.context.scene
    props = getattr(scene, "ogc3dtiles", None) if scene is not None else None
    if _state["handle"] is None or props is None or not getattr(props, "gpu_points", False):
        return None
    names, roots, colour = [], {}, {}
    correct = any(it.use_color for it in props.tilesets)
    for o in bpy.data.objects:
        if _is_point_tile(o):
            names.append(o.name)
            if correct:
                colour[o.name] = _colour_uid(o)
            p = o.parent                             # the tileset's root: the parent, or a dataset Empty's
            while p is not None and CFG_PROP not in p and p.parent is not None:
                p = p.parent
            roots[o.name] = p.name if p is not None and CFG_PROP in p else ""
    changed = names != _state["names"]
    _state["names"], _state["roots"], _state["colour"] = names, roots, colour
    _state["overlays"] = any(it.use_overlays for it in props.tilesets)
    for gone in set(_state["batches"]) - set(names):
        del _state["batches"][gone]
    if _modifiers(True) or changed or _state["pending"]:
        _redraw()
    return TIMER_S


def enable(on: bool) -> None:
    if on and _state["handle"] is None:
        _state["handle"] = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_VIEW")
        _state["error"] = ""
        if not bpy.app.timers.is_registered(_tick):
            bpy.app.timers.register(_tick, first_interval=0.0)
    elif not on and _state["handle"] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_state["handle"], "WINDOW")
        _state["handle"] = None
        _state["batches"].clear()
        _state["loops"].clear()
        _state["names"] = []
        try:
            _modifiers(False)
        except Exception:                           # noqa: BLE001  (no data while Blender quits)
            pass
    try:
        _redraw()
    except Exception:                               # noqa: BLE001
        pass


def on_toggle(self, _context):
    enable(bool(self.gpu_points))


def draw_rows(layout, props) -> None:
    """The rows of the Point Clouds fold (Nodes: Geometry), shown with the preference *GPU points*."""
    from .io import addon_pref
    if not addon_pref("beta_gpu_points", False):
        return
    col = layout.column(align=True)
    col.prop(props, "gpu_points", toggle=True, icon="POINTCLOUD_DATA")
    if props.gpu_points:
        s = _state
        col.label(text=f"{s['points']:,} points in {s['tiles']:,} tiles, drawn in {s['draw_ms']:.1f} ms"
                  + (f", {s['pending']} to come" if s["pending"] else ""))
        for text in (s["error"][:60], s["note"]):
            if text:
                col.label(text=text, icon="ERROR")
        col.label(text="Viewport only (not Cycles): renders use the tiles", icon="INFO")


def _file_loaded(*_args):
    scene = bpy.context.scene
    props = getattr(scene, "ogc3dtiles", None) if scene is not None else None
    enable(bool(props is not None and getattr(props, "gpu_points", False)))


def register():
    if _file_loaded not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(bpy.app.handlers.persistent(_file_loaded))


def unregister():
    if _file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_file_loaded)
    enable(False)
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    _state["shader"] = _state["blank"] = None
