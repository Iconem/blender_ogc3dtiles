---
title: "Labs"
description: "Photo cameras and the phases timeline, in the sidebar's Labs tab"
---

The sidebar's *Labs* tab holds tools that are still experiments, one folding section each. A section shows once its
box is ticked under *Preferences > Add-ons > OGC 3D Tiles > Beta features*: *Photo cameras*, *Phases timeline*.

## Photo cameras

The photos of a photogrammetry project, each as a Blender camera where it was taken, over the tilesets of the
same place.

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

**Height Offset** is the Empty's own *Location Z*, in metres along the vertical. Some platform scenes have a
height base of their own, and store how far Google 3D Tiles must move to meet them (-158 m for the Sacré-Cœur).
The cameras start raised by the opposite (158 m): they fit Google 3D Tiles, and the scene's clouds in a
3dtiled tileset of tilesets, which raises them the same way. Over a cloud of such a scene loaded on its own, at its
own heights, type 0.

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
