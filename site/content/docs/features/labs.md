---
title: "Labs"
description: "Photo cameras, texel resolution and the phases timeline, in the sidebar's Labs tab"
---

The sidebar's *Labs* tab holds tools that are still experiments, one folding section each. A section shows once its
box is ticked under *Preferences > Add-ons > OGC 3D Tiles > Beta features*: *Photo cameras*, *Texel resolution*, *Phases timeline*.

## Photo cameras

Photos as Blender cameras, each where it was taken, over the tilesets of the same place: those of a photogrammetry
project, or any photo whose intrinsic and extrinsic parameters (lens, position, orientation) are known, such as archival
imagery posed on the [Iconem platform](https://app.iconem.com).

![A postcard of the Sacré-Cœur at half opacity over Google Photorealistic 3D Tiles, seen through its photo camera: the façade of the card on the façade of the tiles. Postcard: Musée Carnavalet - F. Fleury et Cie](/img/photo_camera_postcard.jpg)

- **From an Iconem Scene**: paste the address the browser shows on a scene of a public project of
  [app.iconem.com](https://app.iconem.com) (`…/project/public/<id>/scene/<id>`). Each photo that has a pose
  becomes a camera with the photo's field of view and lens shift. *Photos at most* (200 by default) spreads
  the choice evenly over the scene's photos: a scene can hold tens of thousands.
- **From a COLMAP Model**: a folder with `cameras.txt` and `images.txt`. With an *EPSG code* the model is on
  the Earth; without one it lands at the Blender origin in its own frame, under one Empty to move by hand. An
  Iconem export's `shift.txt` is read.
- **Look Through Photo**: the active photo camera becomes the scene camera, the render takes the picture's
  proportions (its longer side at 2,048 pixels at most), and the view goes through it.

### Pictures

- **They come by themselves.** With *Show Pictures* on, the photo camera that becomes the scene camera gets its
  picture, whether by *Look Through Photo*, Ctrl Numpad 0 or the scene's *Camera* field. It is fetched while
  Blender stays usable, and appears when it is there.
- **They go by themselves.** When another camera takes over, the picture of the one before is taken out of the
  .blend. Tick **Keep Picture** on a photo camera to leave its picture on it.
- **Load Pictures of Selected** fetches those of several cameras at once, and keeps them.
- **Show Pictures**, **Opacity** and **Front / Back** act on every photo camera at once. *Front* draws the
  picture over the scene, *Back* behind it, where no tile covers it. They are Blender's own *Background Images*
  of the camera (*Object Data* tab), which only show in the camera view (Numpad 0).

### Projector

A light at the lens of a photo camera throws the picture back on the tiles, as a slide projector would. It works in
**Cycles** and in **EEVEE**.

![Three steps. The Photo Cameras panel with Add Projector outlined, the same panel with Show the Projection outlined, and the EEVEE viewport turned around the Sacré-Cœur: the photo lies on the church in clay, on the surfaces its camera saw](/img/photo_projector_steps.jpg)

1. **Add Projector**, with one or more photo cameras selected. The picture is fetched if it is not there yet.
2. **Show the Projection** sets the view for it in one click: pale *Clay* tiles, a dark world, *Show Pictures* off and
   the Rendered view. It keeps your engine when that is EEVEE or Cycles. Your own world stays in the file.
3. Turn around it. What the camera did not see stays dark, because what stands in front throws its shadow.

To go back, choose the *Lit* preset in Nodes: Material, put your world back (*World* tab), and remove the light with the
cross. The slider beside it is the light's strength: at 1, a white pixel on a white wall facing the camera renders
white at any distance. With the tiles' own textures instead of clay, the two multiply.

The projector is a child of the camera and follows it. It reads the camera's focal length, sensor and lens shift, so a
camera that is zoomed or shifted keeps its picture in place.

![The same projection from the side in Cycles and in EEVEE: the same picture, at the same place, with the same shadows. In the shadows inside the frame, Cycles keeps the grey of the world and EEVEE is darker](/img/photo_projector_engines.jpg)

| | Cycles | EEVEE |
|---|---|---|
| What carries the picture | the light itself | the tiles' materials; the light only says where it falls |
| Falls on | everything | the tiles only |
| Projectors at a time | all | one: the scene camera's, else the one shown last |
| Other lights inside the frame | unchanged | take the picture's colours too, so shadows look darker |
| Far behind the subject | same strength | fades beyond three times the subject's distance |

In both, the tiles must answer to light: the *Lit* and *Clay* presets and the shared shader nodes show the projection,
*Shadeless* and *X-ray* do not. With the shared shader nodes, *Baked Light* keeps its own colours and the picture adds to it:
lower it to see more of the picture. How EEVEE does it: [a mask and a shared node group](/dev/gltf-to-blender#the-photo-projector-in-eevee).

### Downloads

Importing cameras downloads no pictures. Only the picture that is shown is fetched, at full size, into the
add-on's cache folder: looking through the same photo again downloads nothing. The .blend links to that file
rather than storing it; *File > External Data > Pack Resources* puts the pictures in. With *Show Pictures* off,
nothing is downloaded by itself.

### Where the cameras are

They sit in a collection `Photos · <scene>`, under one Empty parented to the Globe: they follow Globe
Navigation and a re-anchor, and stay on the Earth when the scene origin moves. A scene origin already
set, by a tileset or a search, is kept, and the cameras are placed against it; when nothing is placed yet, it
goes to the first photo. The collection can be chosen under *View source > Cameras of a
collection*: the tiles the photos see are streamed, each photo at the render's size.

**Height Offset** is the Empty's own *Location Z*, in metres. Some platform scenes have a
height base of their own, and store how far Google 3D Tiles must move to meet them (-158 m for the Sacré-Cœur).
The cameras start raised by the opposite (158 m): they fit Google 3D Tiles, and the scene's clouds in a
3dtiled tileset of tilesets, which raises them the same way. Over a cloud of such a scene loaded on its own, at its
own heights, type 0.

A platform scene can also carry a shift of its data, as a matrix. It brings the data into the scene's frame, where the
photos already are, so the cameras do not take it. This is how 3dtiled places them too.

The poses are used as the platform or COLMAP gives them: the add-on refines nothing, and no picture is warped. The
photos fit the scan they were placed on: left the picture, middle the scan seen through its camera, right both.

![A glass plate of the Sacré-Cœur, the scan of the church seen through the plate's camera, and the two at half opacity: every dome, window and roof line falls in place](/img/photo_camera_fit_plate.jpg)

![The same with the postcard of the façade: the picture, the scan through its camera, and both. Postcard: Musée Carnavalet - F. Fleury et Cie](/img/photo_camera_fit_postcard.jpg)

Over the scan itself nothing has to move. Over another tileset the photos are as right as the scan's place on Earth. The Sacré-Cœur's scan stands 2.4 m south of
Google's church (no turn, no change of size), so its photos do too. Moving the Empty 2.38 m along its Y (north)
brings them onto Google's church. The lasting remedy is a shift on the scene itself, in the platform.

### Limits

- Only UTM zones of WGS 84 (EPSG 326xx and 327xx), which every public Iconem scene uses.
- Public and shared scenes only: a scene of your own projects needs a login, which is not read.
- Lens distortion is not kept (COLMAP's radial terms are dropped).
- The platform's STAC catalogue (`/api/stac`) is not the source: its photo items carry a longitude and a
  latitude only, no height, orientation, lens or picture ([what it would need](/dev/roadmap#photo-cameras)).
- Tried on Blender 5.3 only. The address dialog and the folder picker were not tried by hand.

Checked on the public *Apollonia* scene (15 of its 16 photos have a pose): the point cloud of the site,
streamed through the photo camera of an archive picture of the colonnade and drawn through that camera, puts
every column on its column in the picture. On the Sacré-Cœur scene, a postcard of the façade falls on the façade of
Google 3D Tiles. A COLMAP model written the way the platform exports one lands its cameras within 0.05 mm of the
platform's.

## Texel resolution

Every face coloured by the size of one texture pixel on it, on a log scale: one colour per decade from 0.1 mm to
1 km. It shows where a scan is sharp and where its texture is stretched. It works on tiles and on any mesh that has a
UV map and a texture, in EEVEE and Cycles, and nothing is baked.

![On top, eight spheres with the legend's colours: purple at 0.1 mm per texel, then blue, cyan, green, yellow, orange, red and dark red at 1 km. Below, Google Photorealistic 3D Tiles over Paris coloured that way: green near the camera and yellow towards the horizon, with running colours on the left and the Discrete ramp on the right](/img/texel_resolution.jpg)

![The Texel Resolution panel: three buttons, the active object's texture size and median, the Discrete and Linear choice, the colour ramp with its stops, and the size each colour stands for](/img/texel_resolution_panel.jpg)

- **On the Selected Meshes** and **On the Tiles** add a Geometry Nodes modifier, *OGC3D Texel Resolution*. It works
  the number out per face, keeps it as the face attribute `texel_size` (metres per texel) and puts a material of the
  same name on the mesh. Tiles that stream in later get it too, within a second.
- **Remove** takes the modifier away: the meshes show their own materials again.
- **Discrete** or **Linear** sets how the colours go from one stop to the next. *Discrete* gives one flat colour per
  decade: the colour of *1 mm* then covers 1 mm to 1 cm. *Linear* lets the colours run into one another.
- The scale under it is the material's own colour ramp, in Blender's ramp editor: move a stop, add one or change its
  colour and the view follows. The list below names the size at each stop. **Reset the Colours** brings back the
  eight decades.
- Under the buttons, the active object's texture size and its median, smallest and largest texel size.
- The view needs *Material Preview* or *Rendered* shading.

The number is the square root of the face's area over its area in the texture, divided by the texture's size in
pixels. The texture's size is read from the image texture of each face's own material: on a mesh whose materials
have textures of several sizes, each face is measured with its own (since 0.6.25; the panel then says how many
sizes). With one size you can correct *Texture Width* and *Texture Height* on the modifier. Faces without area in
the texture are grey. *Read with OSL* still takes the first texture's size.

**Read with OSL (Cycles)** reads the same number without the modifier: an Open Shading Language script in the material
measures how far the position and the UVs move from one screen pixel to the next. The material alone is then enough,
on any object you put it on. It needs Cycles on the CPU or with OptiX, and the tick turns *Open Shading Language* on
in the render settings. The script takes the texture size of the active object.

Checked on Blender 5.3: the modifier's numbers are those of a direct calculation to 0.001 %, on triangles and quads
and on a scaled object. Spheres set one decade apart render the same colours in EEVEE, in Cycles and in Cycles with
OSL. On 2,657 Google tiles the modifiers took 3 seconds to add (1.1 ms a tile). The panel was opened in a window on one mesh; nobody has worked with it by hand yet.

## GPU Points (beta)

A first trial, since 0.6.25: point cloud tiles drawn by the add-on's own GPU calls in the viewport, as the Point
Cloud Visualizer add-on does, instead of through their *Points* Geometry Nodes modifier. Turn on *GPU points
(viewport)* in the add-on preferences, then **Draw Points on the GPU** in the *GPU Points* panel of the Labs tab.

- One GPU batch per tile, built as tiles come (8 ms of a redraw at most), and one draw call each.
- Point sizes follow *Point radius* (LOD / Streaming), worked out **for each point** in the shader. *Attenuated*:
  the tile's radius (0.6 × its spacing × *Point scale*) at the point's own distance, kept between *Min* and
  *Max* pixels, where the modifier takes one distance for the whole view. *Per tile* and *Uniform*: the radius
  in metres. *Screen pixels*: the same size on screen for every point.
- It is a view. The tiles stay Blender objects and a render uses them as before; while it is on, their *Points*
  modifier is off in the viewport only, so Blender neither evaluates nor draws them.
- Not done: materials and their nodes (metadata colours, X-ray, relight), clip boxes, splats, the Cycles
  viewport, selection, and *Adaptive size under finer tiles*. Colours go through the Standard view transform.
- Tried on one point cloud (PLATEAU's Kakegawa castle, 22 tiles, 1,540,231 points): drawing takes 0.3 to 0.5 ms
  a redraw, and a window redraw 4.1 ms in the median (3.7 to 23.0) against 9.3 ms (7.1 to 21.3) with the
  modifiers. One run, with the two measured one after the other: an indication, not a benchmark. Not tried
  yet on a large cloud, which is where it should matter.

## Phases

![Phases timeline on Google Photorealistic 3D Tiles over the Colosseum, north at the bottom: the year slider on top, with Clip to phases underneath. The volumes and dates are invented. One class per cell, so the 1990 blob overwrites the wall where they overlap, and the wall has a hole in it at year 250](/img/phases_colosseum.jpg)

- **Phases timeline.** In the sidebar's *Labs* tab, for closed meshes in a `Phases` collection, each with
  the custom properties `code` (1 to 255) and `year`, optionally `color`. *Build class grid*
  voxelizes them around the scene origin into a one-tile voxel tileset, later years winning
  where they overlap, and adds it to the list. After a Start, every other tileset is colored
  by it, and the year slider shows the phases built by then. *Clip to phases* hides the
  surface outside them too. `scripts/phase_volumes.py` builds a demo on invented volumes. The
  grid is one tile, with no coarser levels. See [docs/voxels.md](/dev/notes/voxels) for classes
  per cell and how the tileset is made.
- **Phases from strokes.** Needs Phases timeline. Draw on the monument with Annotate
  (stroke placement *Surface*) or a Grease Pencil object, then *Phase from strokes* in the
  Phases panel asks for a code, a year, a color and how to read the strokes.
  *Painted areas* (default): everything within the *Brush radius* of a stroke is in the
  phase, in depth too, so scribbling over an area fills it and it follows curved surfaces.
  The strokes are kept as a wire mesh with a `brush` property in the `Phases` collection.
  *Outlines*: each stroke is the outline of a flat area and becomes a prism, from *In front*
  metres toward the viewer to *Behind* metres away; an outline that wraps around a corner
  needs a stroke per face. *Build class grid* then treats both like any other volume.
  Checked with generated strokes, not yet with hand-drawn ones.
