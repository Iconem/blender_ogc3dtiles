"""Texel resolution as a live view (Labs): every face coloured by the size of one texture pixel on it.

The number is the same over a whole face: the square root of the face's area over its area in the texture,
divided by the texture's size in pixels. Two ways to get it, both made here:

* **Geometry Nodes** (EEVEE and Cycles): the ``OGC3D Texel Resolution`` group works it out per face, keeps it as
  the face attribute ``texel_size`` (metres per texel) and puts the ``OGC3D Texel Resolution`` material on the mesh.
  It is a modifier: removing it brings the mesh's own materials back, nothing is baked.
* **OSL** (Cycles on the CPU or OptiX): a script in the same material reads how fast the position and the UVs
  change from one screen pixel to the next, so it needs no modifier and no attribute. ``Open Shading Language``
  has to be on in the render settings.

The modifier's *Texture Width* and *Texture Height* are read from the first image texture of the object's first
material that has one. A mesh whose materials have textures of different sizes gets the face attribute
``texel_pixels`` (the pixels of each face's own texture), which the group reads instead; the OSL script still
takes the first size.
"""
from __future__ import annotations

import math

import bpy
from bpy.types import Operator, Panel

GROUP = "OGC3D Texel Resolution"
MATERIAL = "OGC3D Texel Resolution"
OSL_TEXT = "ogc3d_texel_size.osl"
MOD = "OGC3D Texel Resolution"
ATTRIBUTE = "texel_size"
PIXELS = "texel_pixels"              # face attribute, on a mesh with several texture sizes: width x height of its own
VERSION = 2                          # of the group and the material: an older one in a file is rebuilt

# One colour per decade, from 0.1 mm to 1 km per texel. Most scans sit between 0.1 mm and 10 cm.
DECADES = (
    (-4, "0.1 mm", (0.55, 0.10, 0.75)),
    (-3, "1 mm", (0.10, 0.25, 0.95)),
    (-2, "1 cm", (0.00, 0.75, 0.85)),
    (-1, "10 cm", (0.10, 0.75, 0.15)),
    (0, "1 m", (0.95, 0.90, 0.10)),
    (1, "10 m", (1.00, 0.50, 0.00)),
    (2, "100 m", (0.90, 0.05, 0.05)),
    (3, "1 km", (0.30, 0.02, 0.02)),
)
NO_UV = (0.25, 0.25, 0.25)           # faces without area in the texture

OSL = """\
// Size of one texture pixel on the surface, in metres. Cycles, with Open Shading Language on.
// UV comes from a Texture Coordinate node: getattribute("geom:uv") gives nothing in Cycles (Blender 5.3).
shader ogc3d_texel_size(
    vector UV = vector(0.0),
    float Width = 1024.0,
    float Height = 1024.0,
    output float Size = -1.0)
{
    // area(): the area of the screen pixel's footprint, on the surface and in the texture
    float in_texture = area(point(UV[0] * Width, UV[1] * Height, 0.0));
    if (in_texture > 0.0)
        Size = sqrt(area(P) / in_texture);
}
"""


def format_size(metres: float) -> str:
    """0.00195 -> '1.95 mm'."""
    if not metres > 0 or not math.isfinite(metres):
        return "none"
    for unit, scale in (("km", 1e3), ("m", 1.0), ("cm", 1e-2), ("mm", 1e-3)):
        if metres >= scale or unit == "mm":
            return f"{metres / scale:.3g} {unit}"
    return "none"


# ── the node group ────────────────────────────────────────────────────────────

def _math(ng, operation, a=None, b=None):
    n = ng.nodes.new("ShaderNodeMath")
    n.operation = operation
    for socket, source in zip(n.inputs, (a, b)):
        if source is None:
            continue
        if isinstance(source, (int, float)):
            socket.default_value = source
        else:
            ng.links.new(source, socket)
    return n.outputs[0]


def _typed(sockets, name):
    """The socket of that name in use: field nodes have one per data type."""
    return next(s for s in sockets if s.enabled and s.name == name)


def ensure_group():
    ng = bpy.data.node_groups.get(GROUP)
    if ng is not None and ng.get("ogc3d_version") == VERSION:
        return ng
    if ng is None:
        ng = bpy.data.node_groups.new(GROUP, "GeometryNodeTree")
        ng.is_modifier = True
        face = ng.interface
        face.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        face.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        for name, default in (("Texture Width", 1024), ("Texture Height", 1024)):
            s = face.new_socket(name, in_out="INPUT", socket_type="NodeSocketInt")
            s.default_value, s.min_value = default, 1
        face.new_socket("UV Map", in_out="INPUT", socket_type="NodeSocketString").default_value = "UVMap"
        s = face.new_socket("Colours", in_out="INPUT", socket_type="NodeSocketBool")
        s.default_value = True
        s.description = "Put the texel resolution material on the mesh. Off: only the texel_size attribute"
    ng.nodes.clear()
    links = ng.links
    gin = ng.nodes.new("NodeGroupInput")
    gout = ng.nodes.new("NodeGroupOutput")

    # the face's area in the texture, by the shoelace formula over its corners: half the sum of u_i * v_next -
    # u_next * v_i. A corner field read on the faces is its mean over the face's corners, so times their number
    uv = ng.nodes.new("GeometryNodeInputNamedAttribute")
    uv.data_type = "FLOAT_VECTOR"
    links.new(gin.outputs["UV Map"], uv.inputs["Name"])
    here = ng.nodes.new("ShaderNodeSeparateXYZ")
    links.new(_typed(uv.outputs, "Attribute"), here.inputs[0])
    index = ng.nodes.new("GeometryNodeInputIndex")
    step = ng.nodes.new("GeometryNodeOffsetCornerInFace")
    links.new(index.outputs[0], step.inputs["Corner Index"])
    step.inputs["Offset"].default_value = 1
    at_next = ng.nodes.new("GeometryNodeFieldAtIndex")
    at_next.domain = "CORNER"
    at_next.data_type = "FLOAT_VECTOR"
    links.new(_typed(uv.outputs, "Attribute"), _typed(at_next.inputs, "Value"))
    links.new(step.outputs[0], at_next.inputs["Index"])
    nxt = ng.nodes.new("ShaderNodeSeparateXYZ")
    links.new(_typed(at_next.outputs, "Value"), nxt.inputs[0])
    cross = _math(ng, "SUBTRACT", _math(ng, "MULTIPLY", here.outputs[0], nxt.outputs[1]),
                  _math(ng, "MULTIPLY", nxt.outputs[0], here.outputs[1]))
    mean = ng.nodes.new("GeometryNodeFieldOnDomain")
    mean.domain = "CORNER"
    mean.data_type = "FLOAT"
    links.new(cross, _typed(mean.inputs, "Value"))
    corners = ng.nodes.new("GeometryNodeCornersOfFace")
    in_uv = _math(ng, "ABSOLUTE", _math(ng, "MULTIPLY", _math(ng, "MULTIPLY", _typed(mean.outputs, "Value"),
                                                             corners.outputs["Total"]), 0.5))
    # the pixels of the texture: the modifier's, or the face's own when the mesh has several sizes (PIXELS)
    own = ng.nodes.new("GeometryNodeInputNamedAttribute")
    own.data_type = "FLOAT"
    own.inputs["Name"].default_value = PIXELS
    pixels = ng.nodes.new("GeometryNodeSwitch")
    pixels.input_type = "FLOAT"
    links.new(own.outputs["Exists"], pixels.inputs["Switch"])
    links.new(_math(ng, "MULTIPLY", gin.outputs["Texture Width"], gin.outputs["Texture Height"]),
              pixels.inputs["False"])
    links.new(_typed(own.outputs, "Attribute"), pixels.inputs["True"])
    in_texels = _math(ng, "MULTIPLY", in_uv, pixels.outputs[0])

    # the face's area in the scene: its own, times the object's scale
    area = ng.nodes.new("GeometryNodeInputMeshFaceArea")
    me = ng.nodes.new("GeometryNodeSelfObject")
    info = ng.nodes.new("GeometryNodeObjectInfo")
    links.new(me.outputs[0], info.inputs[0])
    scale = ng.nodes.new("ShaderNodeSeparateXYZ")
    links.new(info.outputs["Scale"], scale.inputs[0])
    mean_scale = _math(ng, "DIVIDE", _math(ng, "ADD", _math(ng, "ADD", scale.outputs[0], scale.outputs[1]),
                                           scale.outputs[2]), 3.0)
    size = _math(ng, "MULTIPLY", _math(ng, "SQRT", _math(ng, "DIVIDE", area.outputs[0], in_texels)),
                 _math(ng, "ABSOLUTE", mean_scale))
    has_uv = _math(ng, "GREATER_THAN", in_texels, 0.0)
    value = ng.nodes.new("GeometryNodeSwitch")
    value.input_type = "FLOAT"
    links.new(has_uv, value.inputs["Switch"])
    value.inputs["False"].default_value = -1.0
    links.new(size, value.inputs["True"])

    store = ng.nodes.new("GeometryNodeStoreNamedAttribute")
    store.data_type = "FLOAT"
    store.domain = "FACE"
    store.inputs["Name"].default_value = ATTRIBUTE
    links.new(gin.outputs["Geometry"], store.inputs["Geometry"])
    links.new(value.outputs[0], _typed(store.inputs, "Value"))
    paint = ng.nodes.new("GeometryNodeSetMaterial")
    paint.inputs["Material"].default_value = ensure_material()
    links.new(store.outputs[0], paint.inputs["Geometry"])
    pick = ng.nodes.new("GeometryNodeSwitch")
    pick.input_type = "GEOMETRY"
    links.new(gin.outputs["Colours"], pick.inputs["Switch"])
    links.new(store.outputs[0], pick.inputs["False"])
    links.new(paint.outputs[0], pick.inputs["True"])
    links.new(pick.outputs[0], gout.inputs["Geometry"])
    try:
        from . import node_layout
        node_layout.arrange(ng)
    except Exception:                               # noqa: BLE001  (the layout is for the eye only)
        pass
    ng["ogc3d_version"] = VERSION
    return ng


# ── the material ──────────────────────────────────────────────────────────────

def ensure_material():
    mat = bpy.data.materials.get(MATERIAL)
    if mat is not None and mat.get("ogc3d_version") == VERSION:
        return mat
    if mat is None:
        mat = bpy.data.materials.new(MATERIAL)
    if hasattr(mat, "use_nodes"):
        mat.use_nodes = True                        # Blender 4.x; always on in 5.x
    nt = mat.node_tree
    nt.nodes.clear()
    links = nt.links
    attribute = nt.nodes.new("ShaderNodeAttribute")
    attribute.name = "Size"
    attribute.attribute_name = ATTRIBUTE
    size = attribute.outputs["Fac"]
    log = _math(nt, "LOGARITHM", size, 10.0)
    span = nt.nodes.new("ShaderNodeMapRange")
    span.name = "Range"
    span.inputs["From Min"].default_value = DECADES[0][0]
    span.inputs["From Max"].default_value = DECADES[-1][0]
    links.new(log, span.inputs["Value"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.name = "Ramp"
    reset_ramp(ramp)
    links.new(span.outputs[0], ramp.inputs[0])
    known = nt.nodes.new("ShaderNodeMix")
    known.data_type = "RGBA"
    links.new(_math(nt, "GREATER_THAN", size, 0.0), known.inputs["Factor"])
    _typed(known.inputs, "A").default_value = (*NO_UV, 1.0)
    links.new(ramp.outputs["Color"], _typed(known.inputs, "B"))
    # a little darker towards the outline, so that the shape still reads: the colours give off their own light
    facing = nt.nodes.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.35
    shade = _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", facing.outputs["Facing"], 0.5))
    emit = nt.nodes.new("ShaderNodeEmission")
    links.new(_typed(known.outputs, "Result"), emit.inputs["Color"])
    links.new(shade, emit.inputs["Strength"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    links.new(emit.outputs[0], out.inputs["Surface"])
    try:
        from . import node_layout
        node_layout.arrange(nt)
    except Exception:                               # noqa: BLE001
        pass
    mat["ogc3d_version"] = VERSION
    return mat


def reset_ramp(ramp) -> None:
    """The stops as made: one per decade (DECADES), evenly spread."""
    stops = ramp.color_ramp.elements
    while len(stops) > 1:
        stops.remove(stops[-1])
    for k, (_e, _label, colour) in enumerate(DECADES):
        el = stops[0] if k == 0 else stops.new(k / (len(DECADES) - 1))
        el.position = k / (len(DECADES) - 1)
        el.color = (*colour, 1.0)


def _ramp_node():
    mat = bpy.data.materials.get(MATERIAL)
    return mat.node_tree.nodes.get("Ramp") if mat is not None and mat.node_tree is not None else None


def set_ramp(kind: str) -> None:
    """DISCRETE: one flat colour per stop. LINEAR: colours that run into one another."""
    ramp = ensure_material().node_tree.nodes.get("Ramp")
    if ramp is not None:
        ramp.color_ramp.interpolation = "CONSTANT" if kind == "DISCRETE" else "LINEAR"


def size_at(position: float) -> float:
    """Metres per texel at a place along the ramp, 0 to 1: the ramp runs over the logarithm of the size."""
    mat = bpy.data.materials.get(MATERIAL)
    span = mat.node_tree.nodes.get("Range") if mat is not None and mat.node_tree is not None else None
    lo, hi = ((span.inputs["From Min"].default_value, span.inputs["From Max"].default_value) if span is not None
              else (DECADES[0][0], DECADES[-1][0]))
    return 10.0 ** round(lo + position * (hi - lo), 4)


def use_osl(mat, on: bool, width=1024, height=1024) -> bool:
    """The size read by an OSL script instead of the face attribute (Cycles only). Returns whether it is in use."""
    nt = mat.node_tree
    node = nt.nodes.get("OSL")
    attribute = nt.nodes.get("Size")
    if attribute is None:
        return False
    if on and node is None:
        text = bpy.data.texts.get(OSL_TEXT)
        if text is None:
            text = bpy.data.texts.new(OSL_TEXT)
            text.write(OSL)
        node = nt.nodes.new("ShaderNodeScript")
        node.name = "OSL"
        node.mode = "INTERNAL"
        node.script = text
        node.location = (attribute.location.x, attribute.location.y - 220)
    if node is not None and on and "Size" not in node.outputs:
        try:
            node.update()                           # compiles the script: its sockets appear
        except Exception:                           # noqa: BLE001
            pass
    ok = bool(on and node is not None and "Size" in node.outputs)
    if ok:
        if not node.inputs["UV"].is_linked:
            uv = nt.nodes.get("UV") or nt.nodes.new("ShaderNodeTexCoord")
            uv.name = "UV"
            uv.location = (node.location.x - 220, node.location.y)
            nt.links.new(uv.outputs["UV"], node.inputs["UV"])
        node.inputs["Width"].default_value = float(width)
        node.inputs["Height"].default_value = float(height)
    source = node.outputs["Size"] if ok else attribute.outputs["Fac"]
    other = attribute.outputs["Fac"] if ok else (node.outputs["Size"] if node is not None and "Size" in node.outputs else None)
    if other is not None:
        for link in list(other.links):
            nt.links.new(source, link.to_socket)
    return ok


# ── objects ───────────────────────────────────────────────────────────────────

def _texture_of_material(mat):
    if mat is None or mat.node_tree is None or mat.name == MATERIAL:
        return None
    for node in mat.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image is not None and node.image.size[0] > 0:
            return int(node.image.size[0]), int(node.image.size[1])
    return None


def textures_of(obj):
    """For each material slot of the object: (width, height) of its first image texture, or None."""
    return [_texture_of_material(slot.material) for slot in obj.material_slots]


def texture_of(obj):
    """(width, height) of the first image texture of the object's materials, or None."""
    return next((s for s in textures_of(obj) if s is not None), None)


def _own_pixels(obj, sizes) -> bool:
    """The face attribute PIXELS on a mesh whose materials have textures of different sizes (each face: the
    pixels of its material's texture, the first size for a material without one); removed from any other mesh.
    Returns whether the mesh changed."""
    import numpy as np
    me = obj.data
    known = [s for s in sizes if s is not None]
    attr = me.attributes.get(PIXELS)
    if len(set(known)) < 2:
        if attr is None:
            return False
        me.attributes.remove(attr)
        return True
    per_slot = np.array([float(s[0]) * s[1] if s is not None else float(known[0][0]) * known[0][1] for s in sizes],
                        dtype=np.float32)
    slot = np.empty(len(me.polygons), dtype=np.intc)
    me.polygons.foreach_get("material_index", slot)
    values = per_slot[np.clip(slot, 0, len(per_slot) - 1)]
    if attr is not None and (attr.domain != "FACE" or attr.data_type != "FLOAT"):
        me.attributes.remove(attr)
        attr = None
    if attr is not None and len(attr.data) == len(values):
        had = np.empty(len(values), dtype=np.float32)
        attr.data.foreach_get("value", had)
        if (had == values).all():
            return False
    if attr is None:
        attr = me.attributes.new(PIXELS, "FLOAT", "FACE")
    attr.data.foreach_set("value", values)
    return True


def _socket(ng, name):
    return next(i.identifier for i in ng.interface.items_tree
                if i.item_type == "SOCKET" and i.in_out == "INPUT" and i.name == name)


def show(obj, colours=True) -> bool:
    """The modifier on a mesh object, last in its stack, with the size of its texture. False without UVs."""
    if obj.type != "MESH" or obj.data is None or not obj.data.uv_layers:
        return False
    from .io import _mod_input_get, _mod_input_set
    ng = ensure_group()
    mod = obj.modifiers.get(MOD) or obj.modifiers.new(MOD, "NODES")
    if mod.node_group != ng:
        mod.node_group = ng
    sizes = textures_of(obj)
    size = next((s for s in sizes if s is not None), None) or (1024, 1024)
    uv = obj.data.uv_layers.active
    for layer in obj.data.uv_layers:
        if layer.active_render:
            uv = layer
    wanted = (("Texture Width", size[0]), ("Texture Height", size[1]), ("UV Map", uv.name), ("Colours", bool(colours)))
    changed = _own_pixels(obj, sizes)
    for name, v in wanted:
        key = _socket(ng, name)
        try:
            same = _mod_input_get(mod, key) == v
        except (KeyError, TypeError, AttributeError):
            same = False
        if not same:
            _mod_input_set(mod, key, v)
            changed = True
    if changed:
        obj.update_tag()
    return True


def hide(obj) -> bool:
    mod = obj.modifiers.get(MOD)
    if mod is None:
        return False
    obj.modifiers.remove(mod)
    attr = obj.data.attributes.get(PIXELS) if obj.data is not None else None
    if attr is not None:
        obj.data.attributes.remove(attr)
    return True


def _is_tile(obj) -> bool:
    return "tile_url" in obj


def shown_objects():
    return [o for o in bpy.data.objects if o.type == "MESH" and o.modifiers.get(MOD) is not None]


def summary(obj, depsgraph):
    """(smallest, median, largest) metres per texel over the faces of an object that has the modifier."""
    import numpy as np
    try:
        me = obj.evaluated_get(depsgraph).data
        attr = me.attributes.get(ATTRIBUTE)
        if attr is None or attr.domain != "FACE" or not len(attr.data):
            return None
        v = np.empty(len(attr.data), dtype=np.float32)
        attr.data.foreach_get("value", v)
    except Exception:                               # noqa: BLE001
        return None
    v = v[v > 0]
    if not len(v):
        return None
    return float(v.min()), float(np.median(v)), float(v.max())


# Tiles that stream in while the view is on get the modifier too: looked for once a second.
def _follow_tiles():
    scene = bpy.context.scene
    props = getattr(scene, "ogc3dtiles", None) if scene is not None else None
    if props is None or not getattr(props, "texel_tiles", False):
        return None
    for o in bpy.data.objects:
        if o.type == "MESH" and _is_tile(o) and o.modifiers.get(MOD) is None:
            show(o)
    return 1.0


def follow_tiles(on: bool) -> None:
    if on and not bpy.app.timers.is_registered(_follow_tiles):
        bpy.app.timers.register(_follow_tiles, first_interval=1.0)


class OGC3D_OT_TexelShow(Operator):
    """Colour meshes by the size of one texture pixel on their surface, with a Geometry Nodes modifier: nothing is baked, removing it brings the materials back. Each object's texture size is read from its material"""
    bl_idname = "ogc3dtiles.texel_show"
    bl_label = "Show Texel Resolution"
    bl_options = {"REGISTER", "UNDO"}

    target: bpy.props.EnumProperty(
        items=[("SELECTED", "Selected", "The selected mesh objects"),
               ("TILES", "Tiles", "Every mesh tile, and those that stream in later")],
        default="SELECTED")
    remove: bpy.props.BoolProperty(default=False)

    @classmethod
    def description(cls, _context, props):
        if props.remove:
            return "Remove the texel resolution modifier: the meshes get their own materials back"
        if props.target == "TILES":
            return "Colour every mesh tile by its texel resolution, and the tiles that stream in later"
        return None

    def execute(self, context):
        props = context.scene.ogc3dtiles
        if self.remove:
            props.texel_tiles = False
            n = sum(hide(o) for o in list(bpy.data.objects))
            self.report({"INFO"}, f"Removed from {n} objects")
            return {"FINISHED"}
        if self.target == "TILES":
            objects = [o for o in bpy.data.objects if o.type == "MESH" and _is_tile(o)]
            props.texel_tiles = True
            follow_tiles(True)
        else:
            objects = [o for o in context.selected_objects if o.type == "MESH"]
            if not objects:
                self.report({"WARNING"}, "Select a mesh that has a UV map")
                return {"CANCELLED"}
        n = sum(show(o) for o in objects)
        set_ramp(props.texel_ramp)
        if n < len(objects):
            self.report({"WARNING"}, f"{n} of {len(objects)} objects: the others have no UV map")
        else:
            self.report({"INFO"}, f"Texel resolution on {n} objects")
        return {"FINISHED"}


def on_ramp(self, _context):
    set_ramp(self.texel_ramp)


class OGC3D_OT_TexelRampReset(Operator):
    """Put the colour ramp back as it was made: one colour per decade, from 0.1 mm to 1 km"""
    bl_idname = "ogc3dtiles.texel_ramp_reset"
    bl_label = "Reset the Colours"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        ramp = ensure_material().node_tree.nodes.get("Ramp")
        if ramp is None:
            return {"CANCELLED"}
        reset_ramp(ramp)
        set_ramp(context.scene.ogc3dtiles.texel_ramp)
        return {"FINISHED"}


def on_osl(self, context):
    mat = ensure_material()
    o = context.active_object
    size = (texture_of(o) if o is not None else None) or (1024, 1024)
    if self.texel_osl:
        context.scene.cycles.shading_system = True
    use_osl(mat, self.texel_osl, *size)


class OGC3D_PT_TexelResolution(Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Labs"
    bl_label = "Texel Resolution (beta)"
    bl_idname = "OGC3D_PT_texel_resolution"
    bl_order = 2

    @classmethod
    def poll(cls, context):
        from .io import addon_pref
        return hasattr(context.scene, "ogc3dtiles") and addon_pref("beta_texel_resolution", False)

    def draw_header(self, context):
        self.layout.label(text="", icon="TEXTURE")

    def draw(self, context):
        layout = self.layout
        props = context.scene.ogc3dtiles
        col = layout.column(align=True)
        col.operator("ogc3dtiles.texel_show", text="On the Selected Meshes", icon="RESTRICT_SELECT_OFF").target = "SELECTED"
        col.operator("ogc3dtiles.texel_show", text="On the Tiles", icon="MESH_GRID").target = "TILES"
        col.operator("ogc3dtiles.texel_show", text="Remove", icon="X").remove = True
        o = context.active_object
        if o is not None and o.type == "MESH" and o.modifiers.get(MOD) is not None:
            got = summary(o, context.evaluated_depsgraph_get())
            box = layout.column(align=True)
            size = texture_of(o)
            several = len({s for s in textures_of(o) if s is not None})
            if several > 1:
                box.label(text=f"{o.name[:28]}: {several} texture sizes, each face by its own", icon="INFO")
            else:
                box.label(text=f"{o.name[:28]}: texture {size[0]:,} x {size[1]:,}" if size else
                          f"{o.name[:28]}: no texture found, 1,024 assumed", icon="INFO" if size else "ERROR")
            if got:
                box.label(text=f"Median {format_size(got[1])} per texel")
                box.label(text=f"From {format_size(got[0])} to {format_size(got[2])}")
        if context.scene.render.engine not in ("CYCLES", "BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            layout.label(text="EEVEE or Cycles show it", icon="INFO")
        else:
            shading = getattr(context.space_data, "shading", None)
            if shading is not None and shading.type not in ("MATERIAL", "RENDERED"):
                layout.label(text="Material Preview or Rendered view", icon="INFO")
        if context.scene.render.engine == "CYCLES":
            layout.prop(props, "texel_osl")
        ramp = _ramp_node()
        if ramp is None:
            return
        # the ramp is the scale: Blender's own editor, so stops can be moved, added and recoloured
        scale = layout.column(align=True)
        scale.label(text="One texel covers")
        scale.row(align=True).prop(props, "texel_ramp", expand=True)
        scale.template_color_ramp(ramp, "color_ramp", expand=False)
        ends = scale.grid_flow(row_major=True, columns=3, even_columns=True, even_rows=True, align=True)
        for text, side in ((format_size(size_at(0.0)), "LEFT"), ("log scale", "CENTER"),
                           (format_size(size_at(1.0)), "RIGHT")):
            cell = ends.row(align=True)
            cell.alignment = side
            cell.label(text=text)
        legend = layout.column(align=True)
        stops = ramp.color_ramp.elements
        discrete = ramp.color_ramp.interpolation == "CONSTANT"
        for k in range(min(len(stops), 12)):
            row = legend.row(align=True)
            swatch = row.row(align=True)
            swatch.scale_x = 0.4
            swatch.prop(stops[k], "color", text="")
            label = format_size(size_at(stops[k].position))
            if discrete:
                last = k + 1 >= len(stops)
                label = f"from {label}" if last else f"{label} to {format_size(size_at(stops[k + 1].position))}"
            row.label(text=label)
        layout.operator("ogc3dtiles.texel_ramp_reset", icon="LOOP_BACK")


_CLASSES = (OGC3D_OT_TexelShow, OGC3D_OT_TexelRampReset, OGC3D_PT_TexelResolution)


def _file_loaded(*_args):
    follow_tiles(True)                              # the timer ends by itself when the file has the view off


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)
    if _file_loaded not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(bpy.app.handlers.persistent(_file_loaded))


def unregister():
    if _file_loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_file_loaded)
    if bpy.app.timers.is_registered(_follow_tiles):
        bpy.app.timers.unregister(_follow_tiles)
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)
