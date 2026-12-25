---
title: "Meshes"
description: "Textured mesh tilesets: photogrammetry, city models, Google Photorealistic 3D Tiles"
---

![Google Photorealistic 3D Tiles over the Colosseum in Blender: viewport with the add-on sidebar, then EEVEE, Cycles with a 10 kW lamp, and EEVEE through the beauty compositor](/img/rome_google_3dtiles.jpg)

![Piazza San Marco in Venice, a photogrammetry mesh tileset, in the Solid view](/img/solid_venice.jpg)

![Khafre and Khufu at Giza, a photogrammetry mesh tileset, in the Solid view with the normal matcap](/img/mesh_gizeh_normal.jpg)

![One random colour per tile on Google Photorealistic 3D Tiles around Notre-Dame de Paris: every tile is its own object, at its own level of detail](/img/tiles_random_google.jpg)

Mesh tilesets are the most common kind: photogrammetry of a site, a city model, Google Photorealistic
3D Tiles. Add the `tileset.json` and press Start. Each tile becomes a Blender mesh with its own
material and texture.

![The sea off Nice on Google Photorealistic 3D Tiles in the Solid view. Left, before: every tile bulges like a pillow. Right, now: the water is flat, with only thin tile outlines left](/img/skirt_normals.jpg)

## What is read

| | |
|---|---|
| Tile formats | b3dm and glb, 3D Tiles 1.0 and 1.1, implicit tiling included |
| Geometry compression | Draco, meshopt |
| Textures | JPEG, PNG, WebP, KTX2 |

With the cesium-native backend all of these are decoded by cesium-native. The pure Python backend
goes through Blender's glTF importer, which on some Blender versions does not read meshopt or KTX2.

**Texture formats in Blender.** Blender keeps no texture compressed on the GPU: every image ends as plain
pixels. A JPEG goes to Blender as the file it is, and Blender decodes it at the tile's first draw (7 ms at
1024 px). A KTX2 or PNG texture is decoded by cesium-native in a load thread and handed over as pixels:
quicker at the first draw (2 ms), heavier in memory (4 MB at 1024 px against 0.3 MB for the JPEG). So KTX2
saves bandwidth, not memory, in Blender; JPEG is the light choice in memory, and PNG the one to avoid in a
dataset made for Blender. The figures are on the [Performance](/dev/performance) page.

## Things to know

- **Level of detail**: *Max SSE* in LOD / Streaming. Lower is finer and heavier.
- **Back faces**: most photogrammetry is single-sided. *Faces*, in Nodes: Material, is on *Force
  double-sided* by default, so cut or open meshes show their inside.
- **Normals**: most photogrammetry, Google Photorealistic 3D Tiles included, comes without normals, and the add-on
  works them out. What can go wrong and how to choose: [Normals](#normals).
- **Lighting**: photogrammetry carries its light in its textures.
  [Nodes: Material Shader](/features/nodes-material) mixes it with Blender's lamps.
- **Edges and relief**: [Nodes: Compositor](/features/nodes-compositor) adds creases, ambient
  occlusion and haze.
- **Attributes**: building types, heights and other tables colour the tiles through
  [Nodes: Metadata](/features/nodes-metadata).
- **Editing**: tiles are ordinary meshes, but streaming replaces them as you move. One Geometry
  Nodes graph can edit them all: see [Nodes: Geometry](/features/nodes-geometry).

## Normals

A normal says which way a surface faces, so it decides how light shades it. Nothing needs setting: tiles are fixed
as they load, while streaming. In short:

- **A tile brings its normals**: they are kept. Triangles wound against their own normals are turned.
- **A tile brings none** (most photogrammetry, RealityCapture exports among them): Blender works them out. *Sharp
  Angle* (50 degrees by default) is the fold past which an edge stays sharp.
- **Triangles facing the wrong way**: a triangle on its own that faces away from the surface around it is turned.
  These are the red faces of Blender's *Face Orientation* overlay, darker once lit.
- **Tile borders**: with *Join across Tile Borders* (on by default) a border vertex takes the normal its neighbour
  has at that place, so no thin line shows between tiles under a raking light. This works for tiles that share
  their border vertices and for tiles that overlap.
- **Three lines under the fields** say what loading did since Start: tiles with normals, vertices joined and faces
  turned, border vertices that share a neighbour's normal.
- **Cut Overlapping Tiles** (off by default) is for X-ray only, on tilesets whose tiles overlap: cut at a plane,
  or without the triangles a neighbour also holds, whichever the tileset needs.

The rest of this section gives the detail and the pictures.

![The Sacré-Cœur on Google Photorealistic 3D Tiles, four times. Before 0.6.13, in clay: the dome is cut into patches of different greys. From the tiles, the default: the dome is smooth. Recompute, flat: every triangle of the dome shows. Blender's Face Orientation overlay in Solid view: grey all over, with a few red slivers](/img/normals_choices.jpg)

The fourth view is Blender's own check, *Face Orientation* in the viewport's overlays: a face seen from behind is red.
Here the faces already looked outwards before 0.6.13 (the same few red slivers, at the borders of tiles), so the patches
came from the vertices, not from faces turned the wrong way. On a tileset with red faces all over a surface, the faces
themselves are wound inwards. When the tiles bring normals that point outwards, the add-on turns those faces as they
load (since 0.6.15). Without normals nothing says which side is out: the tiles have to be exported again.

**The problem.** That average only works between triangles that share their vertices. Photogrammetry often keeps a
vertex twice, along a texture seam or around a triangle on its own, so the shading stops there: patches on a dome,
scattered darker triangles on a wall. A triangle can also be wound the other way from the surface it lies on: Blender
takes it for a back face and lights it from behind.

![A photogrammetry wall, twice. Lit: two darker triangles on a smooth painted wall. In Solid view with Blender's Face Orientation overlay: red triangles scattered over the grey wall, each one a back face](/img/normals_wrong.jpg)

**What the add-on does** to tiles without normals, as they load:

- vertices at the same place are joined, so the shading goes on across them. The texture does not move;
- a triangle wound the other way from its neighbours is turned back. So is a triangle on its own, with no neighbour
  to compare with, when it faces away from the surface around it (since 0.6.15);
- an edge sharper than *Sharp Angle* (50 degrees) stays sharp, and so does a real fold. The skirt around each tile,
  which hides cracks, no longer bends the shading like a pillow (the sea off Nice, above).

In tiles that bring normals, a triangle wound against its own normals is turned too (since 0.6.15): the normals say
which side is out.

![A bumpy wall, before and after. Triangles with vertices of their own and triangles wound the other way showed as darker or lighter facets, and are gone. A real fold in the surface is still there](/img/normals_triangles.jpg)

**What you can choose**: *Normals*, in Nodes: Material, for every mesh tile. A change loads the tiles again.

| Normals | Take it when |
|---|---|
| *From the tiles* (default) | Almost always. The tiles' own normals when they have some, worked out as above when they have none |
| *Recompute, smooth* | A tileset brings bad normals: facets, dark triangles or patches that stay with the default |
| *Recompute, flat* | You want to see the triangles, or straight-edged buildings look inflated |

**Sharp Angle**, under it, is the fold past which an edge stays sharp where normals are worked out. Lower it when
straight-edged buildings look inflated; raise it when round shapes show facets. A change loads the tiles again, from
the cache.

![The same dome with Sharp Angle at 20, 50 and 180 degrees. At 20 the dome and the turret show flat facets. At 50 the dome is smooth and the walls keep their corners. At 180 the corners of the walls and the turret are rounded off](/img/normals_sharp_angle.jpg)

**Join across Tile Borders**, on by default, gives neighbouring tiles the same normals along their common border
(since 0.6.18). Each tile's normals come from its own triangles, so a border vertex was shaded from the half of the
surface its tile holds, and a thin line showed between two tiles under a raking light. Both sides now take the normal
of the whole surface there. Neighbouring tiles of the same level of detail meet in one of two ways, and both are
handled:

- **A shared border**, as rusty-tiles writes it: both tiles hold the same vertices along it, and each vertex gets the
  normal of the faces of both tiles around it.
- **An overlap**, as RealityCapture writes it (since 0.6.19): each tile runs a few triangles into its neighbour, with
  triangles of its own, so no vertex is shared. A tile's border vertex then lies on the neighbour's surface, and takes
  the normal the neighbour has at that place.

Where two levels of detail meet, nothing is changed. A real corner of the surface on a border stays sharp. A third
line under the fields counts the border vertices that took a neighbour's normal.

![A lit surface made of many tiles, three times. With each tile's own normals: thin lines along the tile borders. With Join across Tile Borders: no lines. The difference between the two: a grid of thin lines, the tile borders](/img/normals_borders.jpg)

The two lines above that one say what loading did since Start: how many mesh tiles came with normals, the share of
vertices joined and how many faces were turned. *0 with normals* and few vertices joined on a tileset that still shows
darker triangles may mean its vertices are close but not at the same place, which joining does not catch: please
[report it](https://github.com/Iconem/blender_ogc3dtiles/issues) with the tileset.

### Cut Overlapping Tiles

Some tilesets, RealityCapture's among them, let each tile run two or three triangles into its neighbours. An
opaque render does not show it. Wherever surfaces add up it does: in [X-ray](/features/point-clouds#x-ray-on-meshes)
with *Mesh edges* near 0, the bands are drawn twice and show as lighter stripes along every tile border.

**Cut Overlapping Tiles**, under the Normals fields and off by default, removes the bands (since 0.6.20):
It is useful in X-ray only: an opaque render looks the same with or without it.

- For each pair of tiles shown side by side, one plane is placed in the middle of the overlap of their two
  bounding boxes, and each tile loses what it has beyond that plane, where the other tile is. It works between
  two levels of detail as well.
- Tiles are cut as they come, a few per step (since 0.6.21; 0.6.20 waited for the stream to settle). When a
  neighbour is replaced by its children or its parent the plane moves, and the tile is cut again. A render waits
  for all the cuts.
- The triangles a plane crosses are split along it, with their UVs and normals; the cut mesh keeps the normals of
  the whole one, so the shading does not change along the cut.
- Each cut tile keeps its whole mesh beside the cut one (named `OGC3D uncut ...`): 0.7 to 0.9 MB more a tile of
  8,000 triangles, next to 9 MB for its image. Turning the option off puts every tile back as it was loaded.
- The neighbours along one face of a tile share one plane, so that three tiles that meet in a corner leave no
  hole between them (since 0.6.23).
- It applies to tilesets whose bounding boxes all have the same axes and fit their tiles (within 5 mm or 2 % of
  the box). Other tilesets are left as they are.
- The plane suits tilers that split along a plane and let triangles stick out past it (RealityCapture, some
  Metashape exports). City meshes of another tiler (Freiburg, München, Zürich and others) give two neighbours the
  very same triangles along a border that follows triangle edges, metres away from any plane. There one of the
  two tiles drops the triangles the other also holds, and no plane is used (since 0.6.24). This needs no
  bounding box, so it also runs where the boxes each have their own axes.
- The add-on picks the method for each tileset, on its first pairs of neighbours: where nearly all the doubled
  triangles are the neighbour's own (90 % or more), they are dropped; otherwise tiles are cut at planes. The
  console says which ([what was measured](/dev/gltf-to-blender#other-tilers-that-overlap-their-tiles)).
- Where two levels of detail meet on such a city mesh, the triangles differ. The coarser tile then loses what
  the finer tiles beside it cover; its triangles that are covered in part are split in sixteen first, so a
  band a quarter of a triangle wide can remain (since 0.6.25). This costs about 0.1 s a coarse tile: it is done
  once the view has been still for a second, and before a render.

![München seen from above in X-ray, twice: as loaded on the left, with lighter stripes and patches where two tiles hold the same triangles, and after Cut Overlapping Tiles on the right, without them](/img/cut_same_triangles_near.jpg)

![The same from further away: lighter jagged stripes along the tile borders on the left, none on the right](/img/cut_same_triangles_far.jpg)

*München (Esri's ArcGIS Reality city mesh) in X-ray with Mesh edges at 0: as loaded, and with Cut Overlapping
Tiles. Here no plane is used: one of two neighbours drops the triangles the other also holds.*

On a RealityCapture scan (eleven views from 0.35 to 12 m around two places, 3 to 76 tiles of 8,000 triangles
each): the stripes covered up to 7 % of the pixels and are gone in every view, and no black pixel is left along the cuts
(until 0.6.22 a dash of 9 or 10 pixels showed in two of the views, where three tiles meet in a corner). Lit by a low sun, 0.03 to 0.05 % of the
pixels differ between the option off and on. A cut takes 5.2 ms a tile in the median (3.6 to 7.7 ms from the
10th to the 90th percentile, 259 tiles), on Blender's main thread; it took 21 ms in 0.6.20, which used Blender's
bisect.

On München's public mesh (two views from 120 and 400 m, 49 and 317 tiles): the stripes covered 13 to 14 % of the
pixels and are gone, and no black pixel is added. Dropping the shared triangles takes 19 ms a tile in the median
(7 to 41 ms from the 10th to the 90th percentile, 457 drops), most of it reading the neighbours' meshes.

To check a tileset yourself: *Solid* view, then *Face Orientation* in the viewport's Overlays. Red is a back face.

Normals only show where light does: in *Solid* view, with *Lit* or *Clay* tiles, or with the shared shader nodes. With
*Shadeless*, no choice changes anything. Where two levels of detail meet a line can remain, since borders are joined
between tiles of the same level only: with *Clay*, *Smooth Normals* at 0
[hides it](/features/nodes-material#presets).

Joining vertices by position is also what Ben Dyson's fork of the add-on does. How it is done here, with
its cost: [Normals and shading](/dev/gltf-to-blender#normals-and-shading).
