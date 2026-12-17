"""projector_eevee.py — the photo camera's projector (photo_projector), for EEVEE  (beta).

EEVEE draws a light in one colour: a picture in the light's shader is left out. So the light only says where the
picture falls, and the tiles' materials bring its colours:

* the Spot is white, and a mask in front of the lens, seen by nobody, cuts its cone to the photo's frame. What is in
  front throws its shadow, as in Cycles;
* one shared group, "OGC3D Projector", sits in front of each tile material's shader (the tile's own, the shared
  shader nodes' or the clay's), behind the clip and terrain blending mixes. Inside the photo's frame it takes the
  light the shader gives back and multiplies it by the picture.

The group is in the materials only while the scene renders with EEVEE, has a projector and shows its tiles lit: Cycles
gets the tiles' own materials back. The lens, its shift and the picture's proportions are properties of the scene
(shader_params), so zooming touches no node tree.

A Spot fades with the square of the distance, and the one of Cycles is made not to (Light Falloff). Here its power is
that of a reference distance, the middle of what the camera sees, and the group makes up for the rest.

One projector at a time: the scene camera's when it has one. The others are off meanwhile. Every other light of the
scene takes the picture's colours too inside the frame.
"""
from __future__ import annotations

import bpy
from mathutils import Vector

from . import shader_params as sp

GROUP = NODE = "OGC3D Projector"
MASK = "ogc3d_projector_mask"           # on the mask object: True
MASK_AT = 0.03                          # in front of the lens, in fractions of the reference distance
REACH = 30.0                            # how far the light goes, the same way. EEVEE's shadows start at about 1/4000
#                                         of it, so a mask nearer than that cuts nothing
HOLE = 0.995                            # the hole, a little inside the frame: a shadow's edge is not sharp
NEAR, FAR = 0.02, 3.0                   # the fading is made up for between these many times the reference distance:
#                                         further on, the scene's other lights would be blown up with it
_last: dict = {"sig": None, "distance_t": 0.0}


def is_eevee(scene) -> bool:
    return scene.render.engine.startswith("BLENDER_EEVEE")


def lit(scene) -> bool:
    """The tiles answer to light (not Shadeless, not X-ray)."""
    props = getattr(scene, "ogc3dtiles", None)
    return props is not None and not props.shadeless and not props.xray


def mask_of(light):
    return next((o for o in light.children if o.get(MASK)), None)


def _drive(owner, path: str, index: int, expression: str, cam) -> None:
    d = owner.driver_add(path, index).driver
    for name, prop in (("a", '["at"]'), ("f", "lens"), ("s", "sensor_width"), ("x", "shift_x"), ("y", "shift_y")):
        if name not in expression.split():
            continue
        v = d.variables.new()
        v.name = name
        if name != "a":
            v.targets[0].id_type = "CAMERA"
        v.targets[0].id = owner if name == "a" else cam.data
        v.targets[0].data_path = prop
    d.type = "SCRIPTED"
    d.expression = expression


def ensure_mask(light, cam, width: int, height: int):
    """A plate with the photo's frame cut out of it, just in front of the lens. In its own units a sensor is 1."""
    ob = mask_of(light)
    if ob is not None:
        return ob
    longer = max(width, height)
    w, h, far = 0.5 * HOLE * width / longer, 0.5 * HOLE * height / longer, 3.0     # the plate: wider than the cone, shift included
    inner = [(-w, -h), (w, -h), (w, h), (-w, h)]
    outer = [(-far, -far), (far, -far), (far, far), (-far, far)]
    me = bpy.data.meshes.new(light.name + " mask")
    me.from_pydata([(x, y, 0.0) for x, y in inner + outer], [],
                   [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)])
    ob = bpy.data.objects.new(me.name, me)
    ob[MASK], ob["at"] = True, 1.0
    for coll in light.users_collection:
        coll.objects.link(ob)
    ob.parent = light
    for i, shift in enumerate("xy"):
        _drive(ob, "scale", i, "a * s / f", cam)
        _drive(ob, "location", i, f"a * s / f * {shift}", cam)
    _drive(ob, "location", 2, "- a", cam)
    ob.hide_select = True
    ob.show_in_front = False
    for ray in ("camera", "diffuse", "glossy", "transmission", "volume_scatter"):
        setattr(ob, "visible_" + ray, False)         # a shadow is all it gives
    return ob


def group():
    ng = bpy.data.node_groups.get(GROUP)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    ng.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")
    ng.interface.new_socket("Baked", in_out="INPUT", socket_type="NodeSocketColor").default_value = (0, 0, 0, 1)
    ng.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    N, L = ng.nodes.new, ng.links.new
    gin, gout = N("NodeGroupInput"), N("NodeGroupOutput")

    def math(op, a, b=None, c=None):
        n = N("ShaderNodeMath")
        n.operation = op
        for s, v in zip(n.inputs, (a, b, c)):
            if isinstance(v, (int, float)):
                s.default_value = v
            elif v is not None:
                L(v, s)
        return n.outputs[0]

    def xyz(name):
        n = N("ShaderNodeSeparateXYZ")
        L(sp.socket(ng, name, vector=True), n.inputs[0])
        return n.outputs

    coord, at = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ")
    coord.name = coord.label = "From the Lens"       # its Object is the light: places in front of it
    L(coord.outputs["Object"], at.inputs[0])
    depth = math("MULTIPLY", at.outputs["Z"], -1.0)
    shift, side = xyz("Projector Shift"), xyz("Projector Side")     # side: longer side / each side; Z: the lens
    uv = N("ShaderNodeCombineXYZ")
    inside = math("GREATER_THAN", depth, 0.0)
    for i in (0, 1):                                 # on the sensor, less the shift, in fractions of the picture
        p = math("MULTIPLY", math("DIVIDE", at.outputs[i], depth), side[2])
        p = math("ADD", math("MULTIPLY", math("SUBTRACT", p, shift[i]), side[i]), 0.5)
        L(p, uv.inputs[i])
        inside = math("MULTIPLY", inside, math("COMPARE", p, 0.5, 0.5))
        # not the picture's alpha: outside of a picture without one (a JPEG) EEVEE reads 1
    tex = N("ShaderNodeTexImage")
    tex.name = tex.label = "Picture"
    tex.extension = "CLIP"
    L(uv.outputs[0], tex.inputs["Vector"])
    length = N("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    L(coord.outputs["Object"], length.inputs[0])
    ratio = math("MINIMUM", math("MAXIMUM", math("DIVIDE", length.outputs["Value"], shift[2]), NEAR), FAR)
    got = N("ShaderNodeShaderToRGB")
    L(gin.outputs[0], got.inputs[0])

    def vec(op, a, b):
        n = N("ShaderNodeVectorMath")
        n.operation = op
        L(a, n.inputs[0])
        L(b, n.inputs["Scale"] if op == "SCALE" else n.inputs[1])
        return n.outputs[0]

    # the light on the surface, without what the shared shader nodes give as baked light: that part keeps its colour
    light = vec("SUBTRACT", got.outputs["Color"], gin.outputs["Baked"])
    tint = vec("SCALE", vec("MULTIPLY", light, tex.outputs["Color"]), math("MULTIPLY", ratio, ratio))
    emit, mix = N("ShaderNodeEmission"), N("ShaderNodeMixShader")
    L(vec("ADD", tint, gin.outputs["Baked"]), emit.inputs["Color"])
    L(inside, mix.inputs[0])
    L(gin.outputs[0], mix.inputs[1])
    L(emit.outputs[0], mix.inputs[2])
    L(mix.outputs[0], gout.inputs[0])
    try:
        from .node_layout import arrange
        arrange(ng)
    except Exception:                                # noqa: BLE001
        pass
    return ng


def link_baked(nt) -> None:
    """The baked light of the shared shader nodes, when they are what the group gets (the clay hides them)."""
    node = nt.nodes.get(NODE)
    if node is None:
        return
    front = node.inputs[0].links[0].from_node if node.inputs[0].links else None
    baked = front.outputs.get("Baked") if front is not None else None
    if baked is not None:
        nt.links.new(baked, node.inputs["Baked"])
    else:
        for link in list(node.inputs["Baked"].links):
            nt.links.remove(link)


def insert(mat) -> bool:
    """The group in front of a tile material's shader (once), behind the clip and terrain blending mixes."""
    if mat is None or not getattr(mat, "use_nodes", True) or mat.node_tree is None:
        return False
    nt = mat.node_tree
    if nt.nodes.get(NODE) is not None:
        return False
    from .blend import MIX
    from .materials import surface_target
    tgt = surface_target(nt, behind_xray=False)
    if tgt is not None and tgt.links and tgt.links[0].from_node.name == MIX:
        tgt = tgt.links[0].from_node.inputs[2]
    if tgt is None or not tgt.links:
        return False
    node = nt.nodes.new("ShaderNodeGroup")
    node.node_tree = group()
    node.name = node.label = NODE
    node.location = (tgt.node.location.x - 220, tgt.node.location.y - 420)
    nt.links.new(tgt.links[0].from_socket, node.inputs[0])
    nt.links.new(node.outputs[0], tgt)
    link_baked(nt)
    return True


def remove(mat) -> bool:
    nt = mat.node_tree if mat is not None else None
    node = nt.nodes.get(NODE) if nt is not None else None
    if node is None:
        return False
    src = node.inputs[0].links[0].from_socket if node.inputs[0].links else None
    targets = [link.to_socket for link in node.outputs[0].links]
    nt.nodes.remove(node)
    if src is not None:
        for t in targets:
            nt.links.new(src, t)
    return True


def projectors() -> list:
    from .photo_projector import MARK, NAME
    if not any(li.type == "SPOT" and li.name.startswith(NAME) for li in bpy.data.lights):
        return []                                    # the usual case, without a look at every object
    return [o for o in bpy.data.objects if o.type == "LIGHT" and o.get(MARK) and o.parent is not None]


def current(scene, lights=None):
    """The projector EEVEE shows: the scene camera's, else the one shown last, else the first."""
    lights = projectors() if lights is None else lights
    ng = bpy.data.node_groups.get(GROUP)
    coord = ng.nodes.get("From the Lens") if ng is not None else None
    shown = [o for o in lights if not o.hide_viewport]
    for want in (lambda o: o.parent == scene.camera, lambda o: coord is not None and o == coord.object):
        found = next((o for o in shown if want(o)), None)
        if found is not None:
            return found
    return shown[0] if shown else None


def reference_distance(scene, light) -> float:
    """The median distance to what the camera sees through the photo's frame (scene units), 0 when it sees nothing."""
    cam = light.parent
    M = light.matrix_world
    eye = M.translation
    f, s = cam.data.lens, cam.data.sensor_width
    dg = bpy.context.evaluated_depsgraph_get()
    found = []
    for u in (-0.3, -0.1, 0.1, 0.3):
        for v in (-0.3, -0.1, 0.1, 0.3):
            ray = M.to_3x3() @ Vector(((u + cam.data.shift_x) * s / f, (v + cam.data.shift_y) * s / f, -1.0))
            ray.normalize()
            hit, place, *_rest = scene.ray_cast(dg, eye, ray)     # the mask's hole lets it through
            if hit:
                found.append((place - eye).length)
    return sorted(found)[len(found) // 2] if found else 0.0


def _plain_view() -> bool:
    """A Solid or Wireframe view is open: the mask shows there as its bounds. A rendered view does not draw it, but
    would draw its bounds."""
    wm = bpy.context.window_manager
    return any(a.spaces.active.shading.type in ("SOLID", "WIREFRAME")
               for w in (wm.windows if wm is not None else ()) for a in w.screen.areas if a.type == "VIEW_3D")


def _set(owner, name, value) -> None:
    if getattr(owner, name) != value:
        setattr(owner, name, value)


def sync(scene, measure: bool = False) -> bool:
    """Lights, masks and materials as the engine, the look and the scene camera ask. Cheap when nothing changed: it
    runs on every stream tick. ``measure``: look again how far the scene is. True when something was done."""
    from . import photo_projector as pp
    lights = projectors()
    ng = bpy.data.node_groups.get(GROUP)
    if not lights and ng is None:
        return False
    light = current(scene, lights) if lights and is_eevee(scene) and lit(scene) else None
    on = light is not None
    cam = light.parent if light is not None else None
    tex = pp.picture(light) if light is not None else None
    display = "BOUNDS" if _plain_view() else "TEXTURED"
    sig = (on, light.name if light else "", tex.name if tex else "", len(lights), is_eevee(scene), display,
           (cam.data.lens, cam.data.sensor_width, cam.data.shift_x, cam.data.shift_y) if cam else None)
    if sig == _last["sig"] and not measure:
        return False
    switched = _last["sig"] is None or sig[:5] != _last["sig"][:5]        # not for the lens or the display
    _last["sig"] = sig
    eevee = is_eevee(scene)
    for o in lights:
        pp.upgrade(o)
        mask = mask_of(o)
        if eevee and mask is None:
            mask = ensure_mask(o, o.parent, *pp.frame_of(o))
        if mask is not None:
            off = not (eevee and o == light)
            _set(mask, "hide_viewport", off)
            _set(mask, "hide_render", off)
            _set(mask, "display_type", display)
    if light is None:
        for o in lights:
            pp.set_unit(o, 0.0 if eevee and lit(scene) else 1.0)
        if switched:
            for o in [o for o in bpy.data.objects if o.get(MASK) and o.parent is None]:
                bpy.data.objects.remove(o)           # its light was deleted by hand
            return any([remove(m) for m in list(bpy.data.materials)])
        return False
    if measure or switched or not light.get("distance"):
        d = reference_distance(scene, light) / max(1e-9, light.matrix_world.to_scale().x)
        if d > 0 and abs(d / max(1e-9, float(light.get("distance") or 0.0)) - 1.0) > 0.1:
            light["distance"] = d
    d = float(light.get("distance") or 50.0)
    scale = light.matrix_world.to_scale().x         # a Globe at another scale: the light's power is in scene units
    for o in lights:
        pp.set_unit(o, (d * scale) ** 2 if o == light else 0.0)
    light.data.use_custom_distance = True
    _set(light.data, "cutoff_distance", REACH * d * scale)
    mask = mask_of(light)
    if abs(mask["at"] - MASK_AT * d) > 1e-6 * d:
        mask["at"] = MASK_AT * d
        mask.update_tag()
    w, h = pp.frame_of(light)
    longer = max(w, h)
    sp.write({"Projector Shift": (cam.data.shift_x, cam.data.shift_y, d),
              "Projector Side": (longer / w, longer / h, cam.data.lens / cam.data.sensor_width)})
    ng = group()
    coord, pic = ng.nodes["From the Lens"], ng.nodes["Picture"]
    if coord.object != light:
        coord.object = light
    if pic.image != tex:
        pic.image = tex
    if switched:
        from .materials import tile_materials
        for m in list(tile_materials()):
            insert(m)
    return True


def new_tiles(scene, objs) -> None:
    """Tiles that were just built, after the clay."""
    sig = _last["sig"]
    if sig and sig[0]:
        for o in objs:
            if o is not None and o.type == "MESH" and o.data is not None:
                for m in o.data.materials:
                    insert(m)


def forget() -> None:
    """Another file, or an undo: look at everything again."""
    _last["sig"] = None
