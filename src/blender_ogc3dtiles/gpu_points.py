"""Point clouds drawn by the add-on's own GPU calls in the viewport (Labs, beta, a first trial).

Blender shows a point tile through its *Points* Geometry Nodes modifier: every tile is evaluated, and EEVEE or
Workbench draws what comes out. Here the viewport draws the tiles' points itself instead, as the Point Cloud
Visualizer add-on does: one GPU batch per tile (12 bytes of position and 4 of colour a point), one draw call each,
and the size of a point worked out per point in the vertex shader.

What it is: a view. The tiles stay Blender objects, and an F12 render uses them as before. While the view is on,
their *Points* modifier is off in the viewport (not in renders), so Blender neither evaluates nor draws them.

What it does not do: materials and their nodes (metadata colours, X-ray, relight), clip boxes, splats, the Cycles
viewport, selection, and the size under finer tiles of *Adaptive size under finer tiles*. Colours go through the
Standard view transform whatever the scene's is.

Point sizes follow *Point radius* (LOD / Streaming):

* Attenuated: the tile's radius (0.6 x its spacing x Point scale), clamped between Min and Max pixels. Per point
  here, where the modifier takes one distance for the whole view;
* Per tile, Uniform: the radius in metres, at least one pixel;
* Screen pixels: the same size on screen for every point.
"""
from __future__ import annotations

import time

import bpy
from bpy.types import Panel

MOD = "Points"                       # io.POOL_MODS[0]: the modifier of a point tile
COLOUR = "Col"
BUILD_MS = 8.0                       # of one redraw spent building batches; the rest at the next one
TIMER_S = 0.25

VERT = """
void main()
{
  vec4 p = mvp * vec4(pos, 1.0);
  gl_Position = p;
  // the diameter in pixels of a point of this radius, at this point's own distance (w is 1 in an orthographic view)
  float px = 2.0 * radius * px_per_m / max(p.w, 1e-6);
  gl_PointSize = clamp(mix(px, fixed_px, screen), min_px, max_px);
  v_color = color;
}
"""
FRAG = """
void main()
{
  vec2 d = gl_PointCoord * 2.0 - 1.0;
  if (dot(d, d) > 1.0) discard;
  fragColor = vec4(v_color.rgb, 1.0);
}
"""

_state = {"handle": None, "shader": None, "batches": {}, "names": [], "points": 0, "tiles": 0, "draw_ms": 0.0,
          "build_ms": 0.0, "pending": 0, "error": ""}


def _shader():
    if _state["shader"] is None:
        import gpu
        info = gpu.types.GPUShaderCreateInfo()
        info.push_constant("MAT4", "mvp")
        for name in ("radius", "px_per_m", "fixed_px", "screen", "min_px", "max_px"):
            info.push_constant("FLOAT", name)
        info.vertex_in(0, "VEC3", "pos")
        info.vertex_in(1, "VEC4", "color")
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


def _batch(o):
    """A GPU batch of the tile's points: positions in the mesh's own space, colours as the screen shows them."""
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
        # scene linear to the screen's sRGB: what the Standard view transform does
        srgb = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)
        rgba[:, :3] = (srgb * 255.0 + 0.5).astype(np.uint8)
    fmt = gpu.types.GPUVertFormat()
    fmt.attr_add(id="pos", comp_type="F32", len=3, fetch_mode="FLOAT")
    fmt.attr_add(id="color", comp_type="U8", len=4, fetch_mode="INT_TO_FLOAT_UNIT")
    vbo = gpu.types.GPUVertBuf(fmt, n)
    vbo.attr_fill("pos", co.reshape(-1, 3))
    vbo.attr_fill("color", rgba)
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


def _draw():
    try:
        _draw_points()
    except Exception as e:                           # noqa: BLE001  (a draw handler that raises is called again)
        if _state["error"] != str(e):
            _state["error"] = str(e)
            print(f"[3DTiles] GPU points: {e}")


def _draw_points():
    import gpu
    from .io import tile_hidden
    context = bpy.context
    rv = context.region_data
    region = context.region
    props = getattr(context.scene, "ogc3dtiles", None)
    if rv is None or region is None or props is None or not getattr(props, "gpu_points", False):
        return
    t0 = time.perf_counter()
    batches = _state["batches"]
    shader = _shader()
    px_per_m, fixed_px, screen, min_px, max_px, uniform = _sizes(props, region.height, rv.window_matrix[1][1])
    scale = float(getattr(props, "point_scale", 1.0))
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(True)
    gpu.state.blend_set("NONE")
    gpu.state.program_point_size_set(True)
    shader.bind()
    shader.uniform_float("px_per_m", px_per_m)
    shader.uniform_float("fixed_px", fixed_px)
    shader.uniform_float("screen", screen)
    shader.uniform_float("min_px", min_px)
    shader.uniform_float("max_px", max_px)
    persp = rv.perspective_matrix
    objects = bpy.data.objects
    points = tiles = pending = 0
    built = 0.0
    for name in _state["names"]:
        o = objects.get(name)
        if o is None or tile_hidden(o):
            continue
        key = (o.get("tile_url"), o.data.as_pointer(), len(o.data.vertices))
        got = batches.get(name)
        if got is None or got[0] != key:
            if built * 1000.0 >= BUILD_MS:
                pending += 1
                continue
            t1 = time.perf_counter()
            batch, n = _batch(o)
            built += time.perf_counter() - t1
            got = batches[name] = (key, batch, n)
        if got[1] is None:
            continue
        shader.uniform_float("mvp", persp @ o.matrix_world)
        shader.uniform_float("radius", uniform if uniform is not None
                             else float(o.get("point_radius_auto", o.get("point_radius", 0.05))) * scale)
        got[1].draw(shader)
        points += got[2]
        tiles += 1
    gpu.state.program_point_size_set(False)
    gpu.state.depth_mask_set(False)
    gpu.state.depth_test_set("NONE")
    _state.update(points=points, tiles=tiles, pending=pending, build_ms=built * 1000.0,
                  draw_ms=(time.perf_counter() - t0 - built) * 1000.0)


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
    names = [o.name for o in bpy.data.objects if _is_point_tile(o)]
    changed = names != _state["names"]
    _state["names"] = names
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


class OGC3D_PT_GpuPoints(Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Labs"
    bl_label = "GPU Points (beta)"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        from .io import addon_pref
        return hasattr(context.scene, "ogc3dtiles") and addon_pref("beta_gpu_points", False)

    def draw(self, context):
        layout = self.layout
        props = context.scene.ogc3dtiles
        layout.prop(props, "gpu_points", toggle=True, icon="POINTCLOUD_DATA")
        col = layout.column(align=True)
        if props.gpu_points:
            s = _state
            col.label(text=f"{s['points']:,} points in {s['tiles']:,} tiles")
            col.label(text=f"Drawn in {s['draw_ms']:.1f} ms" + (f", {s['pending']} tiles to come" if s["pending"] else ""))
            if s["error"]:
                col.label(text=s["error"][:60], icon="ERROR")
        col.label(text="Viewport only: renders use the tiles", icon="INFO")
        col.label(text="Sizes follow Point radius; no materials,")
        col.label(text="no clip boxes, no Cycles viewport")


def _file_loaded(*_args):
    scene = bpy.context.scene
    props = getattr(scene, "ogc3dtiles", None) if scene is not None else None
    enable(bool(props is not None and getattr(props, "gpu_points", False)))


def register():
    bpy.utils.register_class(OGC3D_PT_GpuPoints)
    if _file_loaded not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(bpy.app.handlers.persistent(_file_loaded))


def unregister():
    if _file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_file_loaded)
    enable(False)
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    _state["shader"] = None
    bpy.utils.unregister_class(OGC3D_PT_GpuPoints)
