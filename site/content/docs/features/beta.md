---
title: "Beta features"
description: "The phases timeline and other experiments"
---

## Globe navigation

A section of the sidebar's *Scene Origin* panel, *Globe Navigation (beta)*, that is never folded, for moving around a whole planet without the view
running out of precision or of clipping range. Press **Globe Navigation**; a thin blue frame around the 3D
view shows it is on, and the same button stops it.

![Globe navigation over Tokyo on Google Photorealistic 3D Tiles: the thin blue frame around the 3D view and the label at the bottom show it is on](/img/globe_nav_frame.jpg)

| Gesture | What it does |
|---|---|
| Wheel | Zooms about the point under the cursor. |
| Middle drag | Orbits around the point under the cursor. |
| Shift + middle drag | Grabs the globe and turns it. |
| Numpad . | View Selected: glides to the selection over 0.3 s, and brings the world back to the scale that fits it (real size for a site). A selected dataset Empty is framed with its tiles. Also *Frame Selected (Globe)* in the Globe Navigation panel, for keyboards without a numpad; Blender's own *View > Frame Selected* moves the view but leaves the world at its scale. |

Everything else stays Blender's own navigation.

- An Empty, *OGC3D Globe*, carries every tileset. **Parent Selection to Globe** makes your own objects
  move with the planet.
- Far from the ground the wheel scales that Empty instead of moving the view. The panel shows the
  scale both as a multiplier (×0.01) and as 1:N (1:100), the same value typed either way. Typing one
  resizes the Empty about the point the view looks at, under a view that stays where it is, so the world
  grows or shrinks on screen. **The scale goes from ×1000 (1:0.001, a millimetre shown as a metre) down to
  ×0.00000001 (1:100,000,000, the Earth 13 cm wide).** The wheel only uses 1:1 and smaller: nearer than 1:1
  it moves the view, and it stops scaling at 1:100,000,000, where it moves the view again. **To 1:1, keeping the view** brings it back and moves the view to match, with
  nothing moving on screen. Do this before an export, where metres must be metres.
- A render does it by itself: with **1:1 before a render** ticked (it is by default), a render that starts
  with the Globe at another scale brings it back to 1:1 about the scene camera, so the picture is the same
  and lights, depth of field and clip distances are in metres again. The 3D views move to match and the
  Globe stays at 1:1 afterwards. Two cameras are left as they are, with a line in the console saying so: an
  orthographic camera, and an animated camera that is not parented to the Globe (its path was keyed in the
  scaled world). Tested for renders from the command line; F12 in a window is still to try.
- When the gestures stop, the scene origin moves under the view and the tiles are placed again in
  double precision. **Re-anchor Scene Origin** does it at once; it is greyed while Globe Navigation
  is off.
- Each time the origin moves this way the Globe is also levelled there: +Z up and +Y north at the new
  origin, with every 3D view turned with it, so nothing changes on screen. The vertical therefore leans
  by no more than the last few kilometres travelled (0.09° per 10 km). Objects that are not parented to
  the Globe do not turn with it. The Globe always keeps one scale for its three axes: if yours shows three
  different ones in the Item tab (a scene from a version before this fix, where the planet ended up
  squashed), the next move or **Reset Globe** puts it right.
- A place search, or a new scene origin typed in the Scene Origin panel, puts the Globe back in place
  at 1:1 with the view on the new origin. **Reset Globe** does the same for the current origin. It is the
  button to use when the vertical leans or the planet has gone out of sight: it works from any view.
- The panel shows the angle between the vertical and +Z. From half a degree it turns red, in the first
  panel too, beside **Reset Globe**. This happens after a grab that left the view looking at the sky, or
  in a camera view that cannot be moved, where the Globe is not levelled by itself. **Reset Vertical**,
  in the Globe Navigation panel, levels the Globe under the view without changing the picture, but it
  needs a view it can move.

## Terrain blending

Off by default: tick *Terrain blending* under *Preferences > Add-ons > OGC 3D Tiles > Beta features*.

A detailed dataset (a photogrammetry mesh, a point cloud) shown over a terrain or a globe fights with it:
the terrain pokes through the dataset wherever it is the higher of the two, and the dataset ends on a hard
edge. Terrain blending makes the terrain transparent under the dataset and lets the dataset's border
fade into the terrain.

![The Giza photogrammetry mesh over Cesium World Terrain. Blending off: the terrain covers part of the mesh. Then the three settings, each with one color per tileset beside it](/img/terrain_blend_giza.jpg)

1. Add the dataset and the background to the list: a *WGS84 globe*, a *Quantized-mesh terrain*, Cesium
   World Terrain, Google Photorealistic 3D Tiles or Bing.
2. Select the background. Under *Color correction*, tick **Terrain blending (beta)**. The box only
   shows on an entry of type *WGS84 globe* or *Quantized-mesh terrain*, and on any tileset whose root
   volume is more than 1000 km in radius once it streams (Google, Bing, Cesium World Terrain). A Cesium
   ion entry shows it before the first Start too, since it may be a terrain. A tileset of tilesets is never
   a background, however far apart its datasets are.
3. Start. Every other tileset that is shown blends into it, meshes and point clouds alike. A tileset whose eye
   is closed does not. A dataset's entry has no box of its own: a line under it names the terrain it blends into.

![The settings on a cut across a dataset's border. Seen from above: the dataset fades in over Dataset fade, the terrain is whole over Terrain inset and fades out over Terrain fade. Then the two opacities against the distance inside the border, and a cut seen from the side with Keep terrain below](/img/terrain_blend_settings.png)

| Setting | What it does |
|---|---|
| **Distances from the dataset's size** | On by default. The dataset fades over 5% of the width of the smallest dataset shown, the terrain inset and the terrain fade are half of that each, and the three fields are greyed. Untick it to type them. |
| **Dataset fade** | Metres over which a dataset fades in from its border. 0 keeps its hard edge. |
| **Terrain inset** | Metres inside a dataset's border where the terrain is still whole, so that there is terrain behind the faded border. |
| **Terrain fade** | Metres over which the terrain fades out past the inset. 0 is a sharp cut. |
| **Keep terrain below** | On by default. The terrain stays wherever it lies under the dataset, and only the terrain that would poke through it goes. It is the ground seen between the points of a sparse cloud, and under a dataset that floats. The number beside it is the margin: how far under the dataset's lowest point the terrain has to be. Raise it if terrain still shows through the dataset's ground. |
| **Height offset** | The background's own *Location Z*: raises or lowers it. Rarely needed. |
| **Match Dataset Heights to Terrain** | A button. Moves every dataset up or down onto this terrain, once: the dataset's heights are compared with the terrain's on the open ground they share, and its Empty moves by the median difference. Run it before judging the fades. The same button is on every dataset entry as *Match Height to Terrain*, with or without blending: see [Match Height to Terrain](/features/height-references#match-height-to-terrain). |

The distances are one setting for the scene, and they are live.

![A point cloud of the Geghard monastery over Cesium World Terrain. With Keep terrain below off, third row, the ground between the points is cut away](/img/terrain_blend_geghard.jpg)

- **What stays of each.** *Color tiles by > Tileset* (Nodes: Metadata) gives every tileset one color: it
  shows at once where the dataset ends and the terrain starts.
- **Why not lower the terrain, or cut it with a clipping polygon?** Both were tried. A terrain is not a
  constant height away from a dataset: over the Giza plateau, Cesium World Terrain is between 38 m under
  and 39 m over the photogrammetry. A polygon cut is sharp, and where the two heights differ at the border
  it shows as a gap. It also needs a polygon drawn by hand. Clipping is still the tool to remove
  one block of a city, and it stops the cut tiles from being downloaded, which blending does not.
- **How it works.** The tiles shown of the datasets are drawn from above into a small image, at most
  512 pixels wide: how many metres each ground cell is inside the covered area, and the lowest height of
  the datasets there. Tile materials read
  that image through the shared `OGC3D Blend` node group and mix with a Transparent BSDF. The image is
  saved in the .blend, so a saved scene, a frozen one and a render keep the fades after Stop.
- **Keep terrain below costs nothing more.** It is two more numbers in the same image lookup: the
  material compares the height of the pixel it shades with the dataset's lowest height in that ground
  cell. No polygon is dropped and no geometry is touched.
- **Cost.** A tile is drawn into the image once, when it arrives, in a few milliseconds. The image is
  rebuilt when the tiles shown change, in 30 to 120 ms, and at most every 3 seconds while you navigate
  (at once for a render, so a frame never has an old image). The slower part is Blender's. A tile's
  material is compiled once when the tile loads, with or without blending. Ticking the box changes the
  materials of the tiles already loaded, and those compile again: with a thousand terrain tiles in view
  the first EEVEE frame after ticking took 29 s instead of 3 s, and the next ones 5 s. Moving a slider,
  or tiles coming and going afterwards, compiles nothing more than usual.
- EEVEE and Cycles. The fade is dithered: a still render smooths it, a moving viewport shows grain.

Limits, for now:

- One image for the whole scene. Datasets hundreds of kilometres apart share its 512 pixels, so their
  borders get coarse. It is meant for one site and its surroundings.
- The lowest height comes from every point of the dataset, stray ones under the ground included. Where
  a cloud has such points the terrain is cut although it would sit under the real ground.
- Gaussian splats cut the terrain but do not fade themselves.
- A dataset cannot yet blend into another dataset (a square inside a city model inside Google).
- Datasets moved by hand through their own Empty in a tileset of tilesets need a Stop and Start to redraw
  the image. *Match Height to Terrain* redraws it itself.

## Photo cameras

Off by default: tick *Photo cameras* under *Preferences > Add-ons > OGC 3D Tiles > Beta features*.

*Photo Cameras (beta)*, in the sidebar's *Labs* tab: the photos of a photogrammetry project, each as
a Blender camera where it was taken, over the tilesets of the same place.

- **From an Iconem Scene**: paste the address the browser shows on a scene of a public project of
  [app.iconem.com](https://app.iconem.com) (`…/project/public/<id>/scene/<id>`). Each photo that has a pose
  becomes a camera with the photo's field of view and lens shift. *Photos at most* (200 by default) spreads
  the choice evenly over the scene's photos: a scene can hold tens of thousands.
- **From a COLMAP Model**: a folder with `cameras.txt` and `images.txt`. With an *EPSG code* the model is on
  the Earth; without one it lands at the Blender origin in its own frame, under one Empty to move by hand. An
  Iconem export's `shift.txt` is read.
- **Look Through Photo**: the active photo camera becomes the scene camera, the render takes the picture's
  proportions (its longer side at 2,048 pixels at most), and the picture is shown in the camera view.
- **Show Pictures**, **Opacity** and **Front / Back** act on every photo camera at once. *Front* draws the
  picture over the scene, *Back* behind it, where no tile covers it. They are Blender's own *Background Images*
  of the camera (*Object Data* tab), which only show in the camera view (Numpad 0).

Importing cameras downloads no picture. *Look Through Photo* fetches the one it shows, at full size, into the
add-on's cache folder; with *Show Pictures* off it fetches nothing. *Load Pictures of Selected* fetches those of
the selected cameras. The .blend refers to the files and does not hold them: *File > External Data > Pack
Resources* puts them in.

The cameras sit in a collection `Photos · <scene>`, under one Empty parented to the Globe: they follow Globe
Navigation and a re-anchor, and stay on the Earth when the scene origin moves. A scene origin already
set, by a tileset or a search, is kept, and the cameras are placed against it; when nothing is placed yet, it
goes to the first photo. The collection can be chosen under *View source > Cameras of a
collection*: the tiles the photos see are streamed, each photo at the render's size.

Limits:

- Only UTM zones of WGS 84 (EPSG 326xx and 327xx), which every public Iconem scene uses. Heights are taken as
  they are, like the point clouds of the same scene, so the two line up. Some scenes have a height base of
  their own: over Google 3D Tiles, the cameras of the Sacré-Cœur scene sit about 158 m too low.
- Public and shared scenes only: a scene of your own projects needs a login, which is not read.
- Lens distortion is not kept (COLMAP's radial terms are dropped).
- The platform's STAC catalogue (`/api/stac`) is not the source: its photo items carry a longitude and a
  latitude only, no height, orientation, lens or picture ([what it would need](/dev/roadmap#photo-cameras)).
- Tried on Blender 5.3 only. The address dialog and the folder picker were not tried by hand.

Checked on the public *Apollonia* scene (15 of its 16 photos have a pose): the point cloud of the site,
streamed through the photo camera of an archive picture of the colonnade and drawn through that camera, puts
every column on its column in the picture. A COLMAP model written the way the platform exports one lands its
cameras within 0.05 mm of the platform's.

## Preferences

Off by default, under *Preferences > Add-ons > OGC 3D Tiles > Beta features*:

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
- **Material controls.** The sliders of the shared shader nodes, in the Nodes: Material panel. See
  [Nodes: Material Shader](/features/nodes-material).
