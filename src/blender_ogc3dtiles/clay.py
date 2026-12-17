"""Clay display: every mesh and point tile in one matte colour, lit by the scene, textures left out.

One shared shader group, "OGC3D Clay", sits in front of each tile material's shader, behind the clip and terrain
blending mixes, so a clipped tile stays clipped. Turning the preset off takes it out again and the material is as
it was. Colour and Smooth Normals are custom properties of the scene (shader_params): moving them touches no node
tree.

Photogrammetry tiles carry no normals, and Blender then works them out tile by tile: at a tile's border the faces
of the neighbour are missing, the normal differs on the two sides, and a plain material shows every border as a
line. The clay is shaded with the faces' own normals instead ("True Normal"), which depend on nothing outside the
face. Smooth Normals (1 by default) takes the vertex normals, borders included.

Gaussian splats have Blender's own splat renderer, which ignores the material: they keep their colours.
"""
from __future__ import annotations

import bpy

from . import shader_params as sp

GROUP = "OGC3D Clay"                    # shared shader group
NODE = "OGC3D Clay"                     # the group node in a tile material
COLOR = (0.6, 0.57, 0.53)               # the scene properties hold the offset from it: a scene without them shows it


def group():
    ng = bpy.data.node_groups.get(GROUP)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    iface = ng.interface
    iface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader")    # the tile's own, not drawn
    s = iface.new_socket("Mesh", in_out="INPUT", socket_type="NodeSocketFloat")
    s.default_value, s.min_value, s.max_value = 1.0, 0.0, 1.0
    iface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    N, L = ng.nodes.new, ng.links.new
    gin, gout = N("NodeGroupInput"), N("NodeGroupOutput")
    colour = N("ShaderNodeVectorMath")
    colour.operation = "ADD"
    colour.inputs[0].default_value = COLOR
    L(sp.socket(ng, "Clay Color", vector=True), colour.inputs[1])
    # a point is shaded by its normal; a face by its own normal, or by its vertices' with Smooth Normals
    flat = N("ShaderNodeMath")
    flat.operation = "MULTIPLY"
    inv = N("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L(sp.socket(ng, "Clay Smooth"), inv.inputs[1])
    L(inv.outputs[0], flat.inputs[0])
    L(gin.outputs["Mesh"], flat.inputs[1])
    geo = N("ShaderNodeNewGeometry")
    nrm = N("ShaderNodeMix")
    nrm.data_type = "VECTOR"
    L(flat.outputs[0], nrm.inputs[0])
    L(geo.outputs["Normal"], nrm.inputs[4])
    L(geo.outputs["True Normal"], nrm.inputs[5])
    bsdf = N("ShaderNodeBsdfDiffuse")
    L(colour.outputs[0], bsdf.inputs["Color"])
    L(nrm.outputs[1], bsdf.inputs["Normal"])
    L(bsdf.outputs[0], gout.inputs["Shader"])
    try:
        from .node_layout import arrange
        arrange(ng)
    except Exception:                                   # noqa: BLE001
        pass
    return ng


def update_params(props) -> None:
    """Colour and Smooth Normals, live."""
    sp.write({"Clay Color": [a - b for a, b in zip(props.clay_color, COLOR)],
              "Clay Smooth": props.clay_smooth})


def insert(mat, mesh: bool = True) -> bool:
    """The clay in front of a tile material's shader (once), behind the clip and terrain blending mixes."""
    if mat is None or not getattr(mat, "use_nodes", True) or mat.node_tree is None:
        return False
    nt = mat.node_tree
    if nt.nodes.get(NODE) is not None:
        return False
    from .blend import MIX
    from .materials import surface_target
    from .projector_eevee import NODE as PROJECTOR
    from .projector_eevee import link_baked
    tgt = surface_target(nt, behind_xray=False)
    if tgt is not None and tgt.links and tgt.links[0].from_node.name == MIX:
        tgt = tgt.links[0].from_node.inputs[2]
    if tgt is not None and tgt.links and tgt.links[0].from_node.name == PROJECTOR:
        tgt = tgt.links[0].from_node.inputs[0]       # the projected picture falls on the clay
    if tgt is None:
        return False
    node = nt.nodes.new("ShaderNodeGroup")
    node.node_tree = group()
    node.name = node.label = NODE
    node.location = (tgt.node.location.x - 220, tgt.node.location.y - 260)
    if not mesh:
        node.inputs["Mesh"].default_value = 0.0
    if tgt.links:
        nt.links.new(tgt.links[0].from_socket, node.inputs["Shader"])
    nt.links.new(node.outputs["Shader"], tgt)
    link_baked(nt)
    return True


def remove(mat) -> bool:
    nt = mat.node_tree if mat is not None else None
    node = nt.nodes.get(NODE) if nt is not None else None
    if node is None:
        return False
    src = node.inputs["Shader"].links[0].from_socket if node.inputs["Shader"].links else None
    targets = [link.to_socket for link in node.outputs["Shader"].links]
    nt.nodes.remove(node)
    if src is not None:
        for t in targets:
            nt.links.new(src, t)
        from .projector_eevee import link_baked
        link_baked(nt)
    return True


def _show(o) -> bool:
    from . import xray
    if o is None or o.type != "MESH" or o.data is None:
        return False
    point = xray.point_tile(o)
    if not point and not xray.mesh_tile(o):
        return False
    return any([insert(m, not point) for m in o.data.materials])


def new_tiles(scene, objs) -> None:
    """Tiles that were just built, after the other hooks."""
    if getattr(scene.ogc3dtiles, "clay", False):
        for o in objs:
            _show(o)


def apply(scene) -> int:
    """The preset on or off, on every tile of the file."""
    props = scene.ogc3dtiles
    if props.clay:
        update_params(props)
        return sum(_show(o) for o in bpy.data.objects)
    return sum(remove(m) for m in list(bpy.data.materials))
