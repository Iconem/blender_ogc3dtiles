---
title: "Roadmap"
description: "What is planned, and what is parked for later"
---

What is done is in the [Changelog](/changelog). This page lists only what is not.

## Next, in order

Set on 12 December 2026. The binding comes first; what waits on other people is on the
[Upstream](/dev/upstream) page.

1. One pull request to calebbuffa/cesium-native-python with what the fork carries: the batch of bindings, the
   release workflow, `BoxTileExcluder`, and the import name once it is settled.
2. The bump of cesium-native to v0.67, as a second pull request.
3. Performance work in the binding (below).
4. Preloading, and keeping tiles while orbiting.
5. Globe Navigation (beta): what is left below.
6. Camera import from a STAC collection or a COLMAP file.

## The binding (cesium-native-python)

Our own work since we are collaborators of the repository, built and measured on the
[fork](https://github.com/jo-chemla/cesium-native-python) first.

- [ ] Requests on a pool of their own, as a C++ asset accessor, with a count of the loads under way. It
  replaces the Python pool of [pull request 9](https://github.com/jo-chemla/blender_ogc3dtiles/pull/9); then
  *Concurrent Requests* 64 by default, once tested on Google and Cesium ion.
- [ ] Several finished tiles handed over under one hold of Python's lock: `Tileset.load_tiles` lets go of the
  lock and takes it back for each `prepare_in_main_thread` today, 1.2 to 2.2 ms a tile
  ([Performance](/dev/performance#round-10)). Taken once for all the hand-overs of a call instead.
- [ ] The load threads' array work in C++, without Python's lock: positions, indices, UVs, normals, colours
  and images of a whole model returned as numpy arrays in one call, in place of
  `native_mesh.extract_mesh_payload`. Measured small today, about 2 ms a tile.

## Performance and loading

- [ ] Preloading: a slightly wider field of view for the tile selection, so the tiles around the frame are
  in before the camera turns, and tiles loaded ahead along a camera path. Noted on 3 December 2026, not
  started.
- [ ] Keep tiles while orbiting, so that turning around a site does not unload and reload them. A switch
  exists in the code and is off: it costs 16 GB on an orbit until hidden tiles free their Blender images.

## Globe Navigation (beta)

- [ ] Scale back to 1:1 by itself before a render (a button today).
- [ ] Not tried yet: Lock Camera to View, orthographic views, quad view, the Cycles viewport, trackpads,
  clip boxes and overlays after a re-anchor.

## Features parked for later

- [ ] Camera import from a STAC collection or a COLMAP file: oriented photographs placed as cameras in the
  georeferenced scene, over a tileset. Noted on 5 December 2026 as important.
- [ ] An image from a URL template with deformable UVs, to warp onto any mesh, instead of an Image Plane.
- [ ] Voxel tiles on the tile pool. No need yet.
- [ ] Point clouds drawn by the add-on's own GPU calls in the viewport, outside EEVEE and Cycles, as the
  Point Cloud Visualizer add-on does: far more points on screen. Such points exist only in the viewport: no
  render, no material nodes, no clipping or blending through them. An optional viewport mode, not started.
  Measured for any tile drawn this way with Blender's `gpu` module (a batch and a texture per tile, no Blender
  data): 2.8 ms to build instead of 8.7 ms, then 1.5 to 2.7 ms per tile at every redraw from Python, so it
  would only pay off with few, large batches. See [Performance](/dev/performance).
- [ ] Voxels (beta): write the class grid as an octree pyramid.
- [ ] Voxels (beta): try [OpenVDB's `meshToVolume`](https://openvdb.org/documentation/doxygen/MeshToVolume_8h.html) and [trimesh](https://github.com/mikedh/trimesh) as voxelizers.
- [ ] Voxels (beta): burn classes into point clouds with PDAL ([draft](https://github.com/Iconem/blender_ogc3dtiles/blob/main/scripts/pdal_burn_classes.py)).

## Other projects

- [ ] Requests to other projects: see [Upstream](/dev/upstream#still-open-opened-by-us).
