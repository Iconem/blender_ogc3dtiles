---
title: "Roadmap"
description: "What is planned, and what is parked for later"
---

What is done is in the [Changelog](/changelog). This page lists only what is not.

## Next, in order

Set on 12 December 2026. The binding comes first; what waits on other people is on the
[Upstream](/dev/upstream) page.

1. One pull request to calebbuffa/cesium-native-python with what the fork carries: the batch of bindings, the
   release workflow, `BoxTileExcluder`, and the rename to `import cesium_native`. Opened on 17 December 2026:
   [#10](https://github.com/calebbuffa/cesium-native-python/pull/10). Left open a few days for the maintainer's
   view, then merged.
2. The bump of cesium-native to v0.67, as a second pull request. Ported and built on the fork branch
   `pr/bump-v0.67`, the add-on runs on it unchanged
   ([what was rechecked](/dev/cesium-native#after-the-bump-what-was-rechecked-in-the-add-on)); to open after
   the first.
3. Performance work in the binding (below).
4. Preloading, and keeping tiles while orbiting.
5. Globe Navigation (beta): what is left below.
6. Camera import: a first version is in as [Photo Cameras (beta)](/features/labs#photo-cameras), from an Iconem
   platform scene or a COLMAP model; what is left is under [Photo cameras](#photo-cameras) below.

## The binding (cesium-native-python)

Our own work since we are collaborators of the repository, built and measured on the
[fork](https://github.com/jo-chemla/cesium-native-python) first.

Built and measured on 13 December 2026
([Performance, round 11](/dev/performance#round-11-the-bindings-request-pool-one-hold-of-the-lock-a-wider-frame)).
What is left of each:

- [ ] Requests on a pool of their own (`ThreadPoolAssetAccessor`, fork branch `perf/request-pool`) and the
  hand-overs of a call under one hold of Python's lock (`load_tiles(keep_gil=True)`, fork branch
  `perf/load-tiles-keep-gil`): written, tested, used by the add-on when the wheel has them. To go upstream
  after the two pull requests above, and into a released wheel. *Concurrent Requests* stays at 20: 64 was not
  faster on Google, Cesium ion or a photomesh.
- [ ] Measure both again on a busy machine, where the wait for the lock was ten times longer.
- The load threads' array work in C++ is not planned: it would not fill a view sooner (3 ms of processor time
  a tile over Rome, on threads that are not the limit).

- [x] A failed download is asked again on 408, 429, 5xx and a lost connection (17 December 2026): in the add-on
  with today's wheel, and as `RetryAssetAccessor` in the binding's v0.67 branch, used when the wheel has it.
- [ ] A tile that cannot load keeps its parent on screen. cesium-native counts a failed tile as ready and empty, so
  the parent gives way to its children and a hole stays, a 404 for instance. That part is cesium-native's:
  [asked on cesium-native #618](https://github.com/CesiumGS/cesium-native/issues/618#issuecomment-7822677385) on 17 December 2026.

## Performance and loading

- [ ] Preloading: tiles loaded ahead along a camera path. The wider frame is there as *Preload Margin*
  (LOD / Streaming), off by default: a tenth more time on the first view for the last 5 % of a small turn's
  tiles ([Performance](/dev/performance#preload-margin-a-wider-frame-for-the-selection)).
- [ ] Keep tiles while orbiting, so that turning around a site does not unload and reload them. A switch
  exists in the code and is off: it costs 16 GB on an orbit until hidden tiles free their Blender images.

- [ ] Foveated detail: full detail at the centre of the view and coarser tiles towards its edges, as CesiumJS does
  (`foveatedScreenSpaceError`). The load *order* is already centre first in cesium-native
  ([Which tiles load, and in which order](/dev/cesium-native#which-tiles-load-and-in-which-order)), but every tile is
  held to the same error, and there is no hook: neither a priority callback as in 3DTilesRendererJS, nor an error
  per tile. It needs that hook in cesium-native ([asked](/dev/upstream#still-open-opened-by-us)) or in the binding.
  Decided on 2026-12-24: wait for a custom priority callback upstream, and build nothing in the add-on meanwhile.

## Labs

- [x] Texel resolution as a live view: every surface coloured by the size of one texture pixel on it, one colour
  per decade from 0.1 mm to 1 km, with a legend. Geometry Nodes and a material, and an OSL script for Cycles
  ([Labs](/features/labs#texel-resolution), 0.6.16). A mesh with several texture sizes measures each face with its own (0.6.25).
  Still open: the same number at load as a tile property in [Nodes: Metadata](/features/nodes-metadata).
- [x] Normals that agree across tile borders (*Join across Tile Borders* under Normals). 0.6.18: neighbours of the
  same level that share their border vertices, tried on a rusty-tiles 0.4.2 tileset made from a mesh without normals
  (85 tiles, 351,000 triangles): 11,494 border vertices joined, the render changes along the tile borders only
  (1.4 % of the pixels), for 0.8 ms a tile on Blender's main thread. 0.6.19: neighbours that overlap without sharing
  a vertex, as RealityCapture writes them: 84 % of the leaves' border vertices of a scan take the neighbour's normal.
  Still open: borders where two levels of detail meet, and a look by eye over a whole scan under a raking light.
- [x] City meshes whose neighbours hold the same triangles (Freiburg, München...): one tile drops them, no
  plane (0.6.24). The add-on measures which method a tileset needs. Where two levels of detail
  meet, the coarser tile loses what the finer ones cover, 60 % of the doubled area on a tilted view of München,
  and the drop costs 9 ms a tile instead of 35 (0.6.25). Still open: the band a quarter of a triangle wide that
  remains there, and a look in a window by hand.
- [x] Cut overlapping tiles at the plane between them (*Cut Overlapping Tiles* under Normals, 0.6.20, off by
  default). RealityCapture tiles overlap their neighbours by a band two or three triangles wide, which shows in
  X-ray with *Mesh edges* at 0 as lighter stripes. Each tile is cut at the middle of its overlap with each
  neighbour on screen ([what was found](/dev/gltf-to-blender#how-realitycapture-lays-out-its-tiles-a-k-d-tree-whose-tiles-overlap)).
  Since 0.6.21 the cut is done on arrays, only on the triangles at a plane (5 ms a tile instead of 21), as tiles
  come. The dash of black pixels left in some corners is gone since 0.6.23 (neighbours along a face share one
  plane). Still open: not tried in a window by hand,
  nor on another tileset of this kind. Other tilers overlap too
  ([17 city meshes written by Esri's ArcGIS Reality, some Metashape exports](/dev/gltf-to-blender#other-tilers-that-overlap-their-tiles)).
  On ArcGIS Reality's meshes the border between two tiles is not a plane: since 0.6.24 tiles drop the
  triangles their neighbour also holds there (item above).

## Globe Navigation (beta)

- [ ] The scale back to 1:1 before a render (*1:1 before a render*, on by default) is tested from the
  command line only: F12 and *Render converged animation* in a window are to try. An orthographic camera and
  an animated camera that is not parented to the Globe are left at their scale, with a line in the console.
- [ ] Not tried yet: Lock Camera to View, orthographic views, quad view, the Cycles viewport, trackpads,
  clip boxes and overlays after a re-anchor.

## Photo cameras

[Photo Cameras (beta)](/features/labs#photo-cameras) reads an Iconem platform scene and a COLMAP text model.
Left to do:

- [x] The panel in a window, with the picture in the camera view (16 December 2026). The address dialog and
  the folder picker are still to try by hand.
- [x] Heights over other tilesets: the cameras take the scene's own offset to Google 3D Tiles, as its point
  clouds do in a tileset of tilesets (17 December 2026).
- [ ] A STAC reader. The platform's catalogue (`app.iconem.com/api/stac`, read 13 December 2026) cannot feed
  it yet: a photo item of the `media` collection has a two-number point, a title and dates, with no asset.
  A camera needs, per item: a height (a third coordinate), the picture as an asset, the lens (a vertical
  field of view, the picture's size, the view offset) and the orientation. The platform's own API already
  serves all of it as `camera_model` beside the scene's CRS, and that is what the add-on reads. STAC has no
  settled extension for a full camera pose that we know of: `view` gives an azimuth and an off-nadir angle
  only. Carrying `camera_model` and `proj:code` in the item's properties would be enough for this reader.
- [ ] Scenes behind a login (your own projects), through the add-on's key fields.
- [ ] Other CRS than the UTM zones of WGS 84, and heights above the geoid.
- [ ] COLMAP binary models (`.bin`), and lens distortion.
- [x] The picture projected onto the tiles from its camera, in Cycles ([Projector](/features/labs#projector),
  17 December 2026).
- [x] The projector in EEVEE, which has no textures in lights: the picture in the tiles' materials, lit by a masked white
  spot for the shadows (17 December 2026).
- [ ] The Sacré-Cœur scan moved 2.38 m north on the platform: it stands 2.4 m south of Google's church.

## Features parked for later

- [x] Camera import: oriented photographs placed as cameras in the georeferenced scene, over a tileset. Noted
  on 5 December 2026 as important; a first version on 13 December 2026, see [Photo cameras](#photo-cameras).
- [ ] An image from a URL template with deformable UVs, to warp onto any mesh, instead of an Image Plane.
- [ ] Voxel tiles on the tile pool. No need yet.
- [ ] Point clouds drawn by the add-on's own GPU calls in the viewport, outside EEVEE and Cycles, as the
  Point Cloud Visualizer add-on does: far more points on screen. Such points exist only in the viewport: no
  render, no material nodes, no clipping or blending through them. A first trial since 0.6.25
  ([GPU points](/features/point-clouds#gpu-points-beta)), with a size per point; looks, clipping, raster
  overlays and the size under finer tiles since 0.6.26. Still open: a try on a large cloud, a look by eye in
  Material Preview, metadata colours, X-ray summed on linear light.
  Measured for any tile drawn this way with Blender's `gpu` module (a batch and a texture per tile, no Blender
  data): 2.8 ms to build instead of 8.7 ms, then 1.5 to 2.7 ms per tile at every redraw from Python, so it
  would only pay off with few, large batches. See [Performance](/dev/performance).
- [ ] Voxels (beta): write the class grid as an octree pyramid.
- [ ] Voxels (beta): try [OpenVDB's `meshToVolume`](https://openvdb.org/documentation/doxygen/MeshToVolume_8h.html) and [trimesh](https://github.com/mikedh/trimesh) as voxelizers.
- [ ] Voxels (beta): burn classes into point clouds with PDAL ([draft](https://github.com/Iconem/blender_ogc3dtiles/blob/main/scripts/pdal_burn_classes.py)).

## Other projects

- [ ] Cesium for Unreal, ideas to bring there from this add-on, none started: the
  [adaptive point size](/features/point-clouds) of additively refined point clouds, and the
  [photo cameras](/features/labs#photo-cameras) (the photos of a project as cameras where they were taken, each
  picture fetched when it is looked through).

- [ ] Requests to other projects: see [Upstream](/dev/upstream#still-open-opened-by-us).
