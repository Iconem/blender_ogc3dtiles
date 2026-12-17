"""photo_projector.py — a photo camera's picture thrown back on the scene, as by a slide projector  (beta).

A Spot light under the camera, at its lens. Its shader works out, for each ray, where that ray crosses the
camera's frame, and gives it the picture's colour there: focal length, lens shift and proportions are the
camera's, through drivers, so a camera that is zoomed or shifted takes its projector along. Outside the frame the
light is black, and what stands in front throws its shadow on what is behind.

Textures in a light's shader are Cycles' only: for EEVEE the tiles' materials bring the picture (projector_eevee).
"""
from __future__ import annotations

import math

import bpy

MARK = "ogc3d_projector"              # on the light object: True
NAME = "Projector · "                 # its lights' names start with it: projector_eevee looks for it
POWER = 4.0 * math.pi ** 2            # the light's Power when it is made: a white pixel on a white wall that faces the
#                                       light renders as 1, at any distance (checked at 5 and 80 m)


def of(cam):
    """The camera's projector, or None."""
    return next((o for o in cam.children if o.type == "LIGHT" and o.get(MARK)), None)


def picture(light):
    """The image a projector throws, or None."""
    node = light.data.node_tree.nodes.get("Picture") if light.data.node_tree is not None else None
    return node.image if node is not None else None


def frame_of(light) -> tuple:
    """Width and height of its photo, in pixels."""
    size = light.get("frame")
    if size is None:
        img = picture(light)
        size = tuple(img.size) if img is not None and img.size[0] else (4, 3)
    return int(size[0]), int(size[1])


def upgrade(light) -> None:
    """``strength`` (1: as made) and ``unit`` (what the engine makes of it) on the light object drive its power."""
    if "unit" in light:
        return
    light["strength"] = light.data.energy / POWER
    light.id_properties_ui("strength").update(
        min=0.0, soft_max=5.0, description="Brightness of the projected picture. 1: a white pixel on a white wall that "
                                           "faces the projector renders white")
    light["unit"] = 1.0
    d = light.data.driver_add("energy").driver
    for name in ("strength", "unit"):
        v = d.variables.new()
        v.name = name
        v.targets[0].id = light
        v.targets[0].data_path = f'["{name}"]'
    d.type = "SCRIPTED"
    d.expression = f"{POWER:.6f} * strength * unit"


def set_unit(light, value: float) -> None:
    if abs(float(light.get("unit", -1.0)) - value) > 1e-6 * max(1.0, value):
        light["unit"] = float(value)
        light.update_tag()
        light.data.update_tag()


def _value(nt, name: str, cam, path: str):
    """A Value node that follows one property of the camera's data."""
    n = nt.nodes.new("ShaderNodeValue")
    n.name = n.label = name
    d = n.outputs[0].driver_add("default_value").driver
    v = d.variables.new()
    v.name = "v"
    v.targets[0].id_type = "CAMERA"
    v.targets[0].id = cam.data
    v.targets[0].data_path = path
    d.type = "SUM"
    return n.outputs[0]


def _math(nt, op: str, a, b):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for s, v in zip(n.inputs, (a, b)):
        if isinstance(v, (int, float)):
            s.default_value = v
        else:
            nt.links.new(v, s)
    return n.outputs[0]


def _cone(light, cam, width: int, height: int) -> None:
    """The spot's angle holds the whole frame, off-centre when the lens is shifted; it follows the camera too."""
    d = light.driver_add("spot_size").driver
    for name, path in (("f", "lens"), ("s", "sensor_width"), ("x", "shift_x"), ("y", "shift_y")):
        v = d.variables.new()
        v.name = name
        v.targets[0].id_type = "CAMERA"
        v.targets[0].id = cam.data
        v.targets[0].data_path = path
    longer = max(width, height)
    w, h = 0.5 * width / longer, 0.5 * height / longer
    d.type = "SCRIPTED"                              # (a simple expression: Blender runs it without Python)
    d.expression = f"min(3.12, 2.04 * atan(sqrt(pow(fabs(x) + {w:.5f}, 2) + pow(fabs(y) + {h:.5f}, 2)) * s / f))"


def add(cam, image, width: int, height: int):
    """The projector of a photo camera, made or given this picture."""
    ob = of(cam)
    if ob is not None:
        node = ob.data.node_tree.nodes.get("Picture") if ob.data.node_tree is not None else None
        if node is not None:
            node.image = image
        return ob
    light = bpy.data.lights.new(NAME + cam.name, "SPOT")
    light.energy, light.shadow_soft_size, light.spot_blend = POWER, 0.0, 0.0
    _cone(light, cam, width, height)
    if hasattr(light, "use_nodes"):
        light.use_nodes = True
    nt = light.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    coord, axes = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ")
    L(coord.outputs["Normal"], axes.inputs[0])       # for a light: the ray's direction, in the light's own axes
    depth = _math(nt, "MULTIPLY", axes.outputs["Z"], -1.0)
    longer = max(width, height)
    lens = _math(nt, "DIVIDE", _value(nt, "Focal Length", cam, "lens"), _value(nt, "Sensor", cam, "sensor_width"))
    uv = N("ShaderNodeCombineXYZ")
    for i, (axis, path, side) in enumerate((("X", "shift_x", width), ("Y", "shift_y", height))):
        # on the sensor, in sides of it; then less the shift, and in fractions of the picture
        at = _math(nt, "MULTIPLY", _math(nt, "DIVIDE", axes.outputs[axis], depth), lens)
        at = _math(nt, "SUBTRACT", at, _value(nt, f"Shift {axis}", cam, path))
        L(_math(nt, "ADD", _math(nt, "MULTIPLY", at, longer / side), 0.5), uv.inputs[i])
    tex = N("ShaderNodeTexImage")
    tex.name = tex.label = "Picture"
    tex.image, tex.extension = image, "CLIP"
    L(uv.outputs[0], tex.inputs["Vector"])
    fall = N("ShaderNodeLightFalloff")               # as bright on a near wall as on a far one
    fall.inputs["Strength"].default_value = 1.0
    emit, out = N("ShaderNodeEmission"), N("ShaderNodeOutputLight")
    L(tex.outputs["Color"], emit.inputs["Color"])
    L(fall.outputs["Constant"], emit.inputs["Strength"])
    L(emit.outputs[0], out.inputs[0])
    try:
        from .node_layout import arrange
        arrange(nt)
    except Exception:                                # noqa: BLE001
        pass
    ob = bpy.data.objects.new(light.name, light)
    ob[MARK] = True
    ob["frame"] = [int(width), int(height)]
    for coll in cam.users_collection:
        coll.objects.link(ob)
    ob.parent = cam                                  # at the lens, looking the way the camera looks
    upgrade(ob)
    return ob


def remove(cam) -> bool:
    ob = of(cam)
    if ob is None:
        return False
    light = ob.data
    for part in list(ob.children):                   # the mask of projector_eevee
        mesh = part.data
        bpy.data.objects.remove(part)
        if mesh is not None and mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    bpy.data.objects.remove(ob)
    if light.users == 0:
        bpy.data.lights.remove(light)
    return True
