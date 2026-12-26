---
title: "Point clouds"
description: "How points are drawn and how large they are"
---

Point cloud tiles (`pnts`, or glTF tiles made of points) stream like meshes. Their settings are in
the **Point Clouds** section of the **Nodes: Geometry** panel (folded by default): how each point is drawn, and how large.

![Sacré-Cœur, Paris, as a point cloud in EEVEE](/img/points_sacre_colour.jpg)

## Display

| Mode | What you get |
|---|---|
| **Spheres** | A Blender point cloud: each point is a small sphere in Cycles and EEVEE. The cheapest. Colours show in Material Preview and Rendered; Solid shows the material colour. |
| **Tetrahedra** | Four vertices per point, as a real mesh. Colours also show in Solid, with *Color > Attribute* in the viewport shading popover. |
| **Discs** | A small disc on every point, turned along the point's normal when the tile has normals, otherwise toward the view. |

## Radius

| Mode | Point size |
|---|---|
| **Attenuated** (default) | From the spacing of the points in each tile, times *Point scale*, kept between *Min px* and *Max px* on screen. Coarse tiles get large points, fine tiles small ones, so the cloud looks filled at every zoom. |
| **Per tile** | The same, without the pixel limits. |
| **Uniform** | One radius, in metres, for every tile. |
| **Screen pixels** | Every point the same size on screen, wherever it is. The most exact and the heaviest: all point tiles are re-evaluated whenever the view moves. |

If points look too sparse or too fat, change *Point scale* first. *Min px* and *Max px* are 4 and 12 by
default.

The [Trinité clips](/guide/videos) use these defaults: *Attenuated*, *Point scale* 1, 4 to 12 px, *Adaptive
size under finer tiles* on, Max SSE 2. A render computes the pixel limits for the camera and the render
height (1080 px there), not for the viewport. At that density the points close up into a surface. Lowering
*Point scale* alone does not open gaps, since *Min px* holds every point at 4 px or more on screen.

![The Trinité 11 m from the façade, 1:1 crops of 1920 x 1080 Cycles frames: at Max SSE 2 the finest tiles have
more points than pixels; at Max SSE 16, with Point scale 0.3 and Min px 0.5, the coarser tiles show their points](/img/trinite_points_sse2_sse16.jpg)

### Adaptive size under finer tiles (beta)

Many point clouds add detail instead of replacing it (ADD refinement: Potree octrees streamed by 3dtiled,
most LiDAR tilesets). A coarse tile then stays on screen under its finer tiles, and its large points speckle
the dense areas. With **Adaptive size under finer tiles** (*Nodes: Geometry > Point Clouds*, under the radius fields), on by default in *Attenuated* and *Per tile*, each point
of a coarse tile takes half its radius for every finer level shown over it, and keeps its size where none is
shown, so nothing opens up at the edge of the detail. This is Potree's adaptive point size.

![A lion statue as an ADD octree, points at one size on the left and adaptive on the right: coloured per tile above, per octree level below](/img/points_adaptive_size.jpg)

The same method in a three.js viewer, from our pull request
[3DTilesRendererJS #1792](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/1792): one size for every point
on the left, adaptive on the right, coloured per tile (top) and per octree level (bottom). In the add-on,
*Color tiles by > Tile* (Random or Level) shows the same thing.

- It is per point, and costs one integer per tile: when the selection changes, only the tiles above those
  that appeared or disappeared are evaluated again.
- In *Attenuated*, *Min px* still applies: at a small window size the points are already at the minimum and
  little changes. *Per tile* shows it in full.
- It applies under X-ray too. Not for splats, *Uniform* or *Screen pixels*. cesium-native backend, Direct mesh.

## Lighting

Points are shaded by the scene's lights, like mesh tiles: their colour is the surface colour of a
matte material, and the sun, the lamps and the world act on the cloud, which casts and receives
shadows. A point has no surface of its own, so each one is shaded as the small sphere, tetrahedron
or disc it is drawn as. *Discs* gives the smoothest result on tiles that carry normals, since
the discs then follow the scanned surface. Files saved with an older version, where points showed
their colours without any light, are shaded the same way when opened.

To see the colours as they are, without any light, pick the **Shadeless** preset in the *Nodes: Material*
panel. It applies to every tile, meshes included.

## X-ray

![Gaussian splats of Kirants monastery: the splats, and the same view with X-ray on, in the splats' own colours and tinted](/img/xray_splats.jpg)

**X-ray**, a look of the *Nodes: Material* panel, shows point clouds and Gaussian splats as a radiograph: every point adds a little light
and hides nothing. Where many points line up along the view (a wall seen edge-on, a vault, the far
side of a building) the light adds up, so the structure reads through itself.

| Setting | What it does |
|---|---|
| **Strength** | Light added by each point, and by each mesh face seen edge-on (five times a point's). Lower it where a dense cloud, or walls lined up, burn to white. |
| **Splat radius** | Size of the points Gaussian splats become while X-ray is on, in metres. Point clouds keep the size their display gives them. |
| **Tint** and its colour | At 0 every tile keeps its own colours; at 1 they all take the tint, as on a radiograph; in between, a mix. |

- It needs a dark background: set the World colour to black, or render with a transparent film over
  a dark page. On a light background the added light does not show.
- It works in EEVEE and in Cycles; EEVEE is much faster here.
- It reads best on buildings and interiors. On a wide terrain it shows the tiles: a point cloud
  tile adds its points to its parent's, so where finer tiles are loaded there are more points per
  pixel and the X-ray is brighter, in rectangles. Lower *Strength*, or a lower *Max SSE* so that the
  whole view reaches the same level.
- Mesh tiles are X-rayed too unless **Meshes** is unticked: see [X-ray on meshes](#x-ray-on-meshes).

How it works: X-ray is a material effect. A shared shader group, `OGC3D X-ray`, sits in front of
the Material Output of every point material and mixes the usual shader with a Transparent shader
added to an Emission shader; the material is drawn blended while it is on. Points keep the shape
their display gives them: points, tetrahedra or discs. Gaussian splats are the one exception:
Blender draws them with its own splat renderer, which ignores materials, so while X-ray is on their
Splats modifier is swapped for the `OGC3D X-ray Points` geometry group, which makes plain points of
them with the same shader. Both groups can be edited. Ordinary transparency does not give this
look: semi-transparent points fade everything to an even fog, because each one also hides what is
behind it.

The **X-ray** [preset](/features/nodes-material#presets) at the top of the panel turns it on in one
click.

### X-ray on meshes

The X-ray looks give mesh tiles the same treatment (the **Meshes** checkbox under the X-ray settings,
ticked by default, leaves them out): every face adds its texture colour as light and hides nothing, front and back faces alike.
A building then shows its rooms, vaults and far walls through its roof, and a site with meshes and
point clouds reads as one radiograph.

| Setting | What it does |
|---|---|
| **Mesh edges** | 0: every face adds the same light, like a double exposure of the textures. Higher: faces seen edge-on (walls, outlines) stand out and faces turned to you fade, down to a line drawing around 3, the default. |

- It is the same `OGC3D X-ray` group, on each mesh material with its *Mesh* input at 1, and it works
  with or without the shared shader nodes. Clipping still cuts it.
- While it is on, mesh materials are drawn blended and no face is culled, whatever *Faces* says;
  both come back with any other look.
- Tint amount and its colour apply to meshes too.
- It is a different thing from the [X-ray slider of the shared shader nodes](/features/nodes-material#x-ray),
  which fades the faces turned toward you and needs no dark background.

## Colours

![IGN LiDAR HD around the Eiffel Tower coloured by LAS class, with eye-dome lighting](/img/beauty_edl_ign.jpg)

Points keep their own colour. To colour them by class or by intensity, see
[Nodes: Metadata](/features/nodes-metadata); to drape a map on them, see
[Raster overlays](/features/raster-overlays). The `OGC3D Points` node group is shown in
[Nodes: Geometry](/features/nodes-geometry).

## A cloud that stays sparse from afar

From far away a point cloud shows only the tiles near the top of its tree, which hold a thinned-out
copy of the cloud. How thin is the tiler's choice. A tiler that starts very coarse gives an overview
that looks like a scatter of dots, and a viewer then has to go many levels down, through many small
tiles, before the cloud looks solid.

One case found: a cloud of more than 150 million points made with gocesiumtiler. Its root tile keeps
one point per 20 m cell (33 points), each level halves the cell, and its first five levels hold
fewer than a million points; the geometric errors match those spacings. Its 40,000 tiles of a few
thousand points each are each in a separate `tileset.json`, which adds one download per tile and one
more wait at each level. What helps here: a larger *Max px*, so that coarse points grow to cover
their cell, and in the tiler a finer root cell, more points per tile and fewer `tileset.json` files.

Another scan of the same site, in Potree 1.7 (1.1 billion points), streamed through a Potree to 3D Tiles
middleware with implicit tiling, starts at a 1.3 m spacing: from close by, 2.4 million points in 218
tiles load within 15 s at a 2 px error, where the tileset above was still loading after 3 minutes.
Such a converter sets each tile's geometric error to its point spacing, so a lower *Max screen space
error* (2 to 4) than for meshes gives the detail a Potree viewer shows.

## GPU points (beta)

A first trial (0.6.25, extended in 0.6.26 and 0.6.27): point cloud tiles drawn by the add-on's own GPU calls in the viewport,
as the Point Cloud Visualizer add-on does, instead of through their *Points* Geometry Nodes modifier. Turn on
*GPU points (viewport)* in the add-on preferences, then **Draw Points on the GPU** under *Point Clouds* in
*Nodes: Geometry*.

![Four views of a point cloud of a Japanese castle drawn by the add-on's own GPU calls: lit, in clay, under an OpenStreetMap overlay, and clipped by a box and an outline](/img/gpu_points.jpg)

*The point cloud of Kakegawa castle (Shizuoka, Japan) from [Project PLATEAU](https://www.mlit.go.jp/plateau/), the
open 3D city data of Japan's Ministry of Land, Infrastructure, Transport and Tourism: 1.5 million points in 22
tiles, drawn by the shader alone.*

- One GPU batch per tile, built as tiles come (8 ms of a redraw at most), and one draw call each. Everything else
  is worked out for each point in the shader, from the scene's settings, live.
- **Look** ([Nodes: Material](/features/meshes)): *Lit* shades each point as a small sphere, by the scene's
  first sun (a light from the upper left without one); the world and the other lamps are not used. *Shadeless*
  shows the colours as they are. *Clay* is one colour, shaded the same way. *X-ray* adds every point's light and
  hides nothing, with *Strength* and *Tint*; the sum is made on the screen's values and not on linear light, so
  it is close to EEVEE's and not equal.
- **Sizes** follow [Radius](#radius). *Attenuated*: the tile's radius at the point's own distance, kept between
  *Min* and *Max* pixels, where the modifier takes one distance for the whole view. *Per tile* and *Uniform*:
  the radius in metres. *Screen pixels*: the same size for every point.
  [Adaptive size under finer tiles](#adaptive-size-under-finer-tiles-beta) is followed too.
- **Clipping** ([Clipping](/features/clipping)): the tileset's boxes and outlines, in its four modes, up to 8
  boxes, 16 outlines and 128 edges. A box being moved cuts as it moves. What does not fit is named under the
  button.
- **Raster overlays**: up to two a tile, mixed over the point colours.
- **Color correction** of the tileset (0.6.27): gamma, gain, exposure, saturation and contrast, with the same
  formulas as the material nodes and from the same numbers, so a slider moves both.
- It is a view. The tiles stay Blender objects and a render uses them as before; while it is on, their *Points*
  modifier is off in the viewport only, so Blender neither evaluates nor draws them.
- Not done, and not planned: metadata colours (*Color tiles by*), terrain blending, splats, selection, and
  points traced by Cycles. Turn the button off for those: the modifiers do them all. In a Cycles viewport
  (Rendered shading) the points are still drawn, over Cycles' picture: the same pixels as in Material Preview
  on the test cloud, with no light, shadow or reflection from Cycles. Colours go through the
  Standard view transform.
- Tried on that one cloud: the looks, clipping, the overlay and the colour correction were compared with the modifiers' picture from
  the shader's own output; drawing takes 0.3 to 1.5 ms a redraw. In 0.6.25, in Solid shading, a window redraw
  took 4.1 ms in the median (3.7 to 23.0) against 9.3 ms (7.1 to 21.3) with the modifiers, one run, measured
  one after the other: an indication, not a benchmark. Not tried yet on a large cloud, which is where it
  should matter, nor looked at by eye in Material Preview.

**Black specks in a cloud.** Some clouds hold points that are exactly black, and they show as specks in any
display. On that castle cloud they are in the source files: 6,794 of the 446,285 points of five tiles (1.5 %),
the same count tile by tile once loaded, and they come in runs, as points that never got a colour would.
Nothing in the add-on makes them. Each is drawn at the smallest size *Min px* allows, so they read as specks
from afar; lowering *Min px* makes them smaller.

## How it works

- A point tile is a mesh with vertices only, a `Col` colour attribute, and the shared `OGC3D Points`
  Geometry Nodes modifier.
- *Attenuated* uses 0.6 × the tile's mean point spacing, measured at the distance from the eye to the
  view's orbit centre (from the camera to the tiles when rendering). One distance for the whole scene
  gives every tile of a level the same radius, as CesiumJS' point cloud attenuation does. The sizes
  are recomputed only when that distance changes by more than 15 %, so tiles are re-evaluated while
  zooming, not while orbiting.
- *Screen pixels* reads the eye position from the `OGC3D View` Empty, per point.
- *Disc splats* keeps the glTF normal as the `ogc3d_normal` attribute.
