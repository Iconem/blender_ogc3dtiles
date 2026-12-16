---
title: "Upstream requests"
description: "What the add-on needs from the projects it builds on: requests still to open, the threads we opened, the ones we watch, the ones that closed"
---

What we need from the projects the add-on depends on or works next to, kept in one place: what is still to
open, the issues and pull requests we opened, the threads of others we commented on or follow, and the ones
that closed. Each entry says what the add-on does in the meantime, or why the thread matters to it. States
were read from GitHub on **2026-12-04**; a row that was read again later says so. "Ours" means opened by `jo-chemla`.

- An issue and the pull request that answers it share one row.
- Every table can be folded. Watched and closed threads start folded.
- Rows are grouped by repository.
- Left out: the add-on's own issues, and threads of those projects with no bearing on it (the web viewers'
  React components, example pages and measuring tools, CesiumJS threads that are not about 3D Tiles).

When a request is posted, move its row to [Still open, opened by us](#still-open-opened-by-us). When a thread
closes, move it to [Merged or closed](#merged-or-closed) and drop the workaround its row names.

## To open

Needs the docs name as upstream work, with no issue or pull request of their own yet.

<details open>
<summary>8 requests</summary>

| Request | To | Status | Our workaround |
|---|---|---|---|
| **A composite's `RTC_CENTER` moves its other inner tiles**: in a `cmpt`, a b3dm's centre is kept model-wide by `Model::merge`, so a b3dm first shifts every later inner tile and a later b3dm loses its centre. On CesiumJS's `Composite` sample the instanced boxes stand 6,369 km above the buildings | CesiumGS/cesium-native, a new issue | [Drafted](#a-composites-rtc_center-moves-its-other-inner-tiles), not posted | None: composite tiles with a b3dm centre are rare |
| **The two branches proposed on issue 2**: [`batch/bindings`](https://github.com/jo-chemla/cesium-native-python/tree/batch/bindings) (callbacks that take Python's lock safely, `CachingAssetAccessor(accessor, cache)`, a default certificate bundle on Linux, a docstring on `ViewState`, a minimal preparer example, tests) and [`ci/release-partial`](https://github.com/jo-chemla/cesium-native-python/tree/ci/release-partial) (a build and the tests on pull requests, the `macos-15` runner, a release that keeps the wheels that built when a runner is lost) | calebbuffa/cesium-native-python, one or two pull requests, proposed in [a comment on issue 2](https://github.com/calebbuffa/cesium-native-python/issues/2#issuecomment-6860018015) | Built and tested on the fork since 2026-11-13. The maintainer answered on 2026-12-10: one pull request for all of it, and we were made collaborators of the repository. [Our answer](#answer-to-the-maintainer-on-issue-2-one-pull-request-the-import-name-b3) is drafted. The pull request is prepared on the fork branch [`pr/batch`](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch) (2026-12-13, tests and Windows wheels pass there), [its description is drafted](#pull-request-to-cesium-native-python-the-batch-the-release-workflow-boxtileexcluder-the-rename), and it is not opened | The `certifi` bundle passed to curl, a lock file next to the cache, our own preparer; wheels are released from the fork |
| **`BoxTileExcluder`**: a tile excluder for oriented boxes in C++, next to `RasterizedPolygonsTileExcluder` | calebbuffa/cesium-native-python, a pull request; the same class is asked of cesium-native in [#1486](https://github.com/CesiumGS/cesium-native/issues/1486) | Written and built on the fork branch [`feat/box-tile-excluder`](https://github.com/jo-chemla/cesium-native-python/tree/feat/box-tile-excluder) on 2026-12-02. Proposed on issue 2 in [the batch update of 2026-12-10](https://github.com/calebbuffa/cesium-native-python/issues/2#issuecomment-7597759303), with [its numbers on #1486](https://github.com/CesiumGS/cesium-native/issues/1486#issuecomment-7593228774) the same day. Accepted: it joins the one pull request, and is in [`pr/batch`](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch) | The excluder in Python, which takes Python's lock once per tile visited: over Rome a selection takes 54 to 61 ms in a *cut* mode, against 4 ms with the class ([Performance](/dev/performance#clip-boxes-tested-by-the-binding)) |
| **A request pool and the hand-overs under one hold of the GIL**: `ThreadPoolAssetAccessor(accessor, max_threads)`, the wrapped accessor's requests on threads of their own with a count of those under way, and `Tileset.load_tiles(keep_gil=True)` | calebbuffa/cesium-native-python, a pull request after the batch and the bump | Written, tested and measured on the fork branches [`perf/request-pool`](https://github.com/jo-chemla/cesium-native-python/tree/perf/request-pool) and [`perf/load-tiles-keep-gil`](https://github.com/jo-chemla/cesium-native-python/tree/perf/load-tiles-keep-gil) on 2026-12-13 ([Performance](/dev/performance#round-11-the-bindings-request-pool-one-hold-of-the-lock-a-wider-frame)). No description drafted yet | The add-on's own turn of the main thread; Ben Dyson's accessor in Python, off |
| **Subtree JSON: `data:` buffers go to the asset accessor**: `SubtreeFileReader::loadJson` resolves every buffer `uri` against the subtree's address and requests it, a `data:` URI included, which curl refuses. `GltfReader` decodes them itself. Still so in v0.67.0 | CesiumGS/cesium-native, a new issue | [Drafted](#subtree-json-data-buffers-are-requested-through-the-asset-accessor) on 2026-12-13, not posted | The add-on answers `data:` requests itself (`asset_fixes.decode_data_uri`) |
| **Subtree JSON: `contentAvailability` as one object is read as "no content"**: the form of the `3DTILES_implicit_tiling` extension, which CesiumJS wraps into an array. With it, GeoTOP Delft loads no tile, in v0.59 and in v0.67 (tried 2026-12-13) | CesiumGS/cesium-native, a new issue | [Drafted](#subtree-json-contentavailability-as-one-object-is-read-as-no-content) on 2026-12-13, not posted | The add-on wraps the object into an array (`asset_fixes.complete_subtree_json`) |
| **A tile with `contents` loads nothing**: `TilesetJsonLoader` reads `content` only, so a 3D Tiles 1.1 tile with several contents is empty. CesiumJS's `MultipleContents` sample shows no tile, in v0.59 and in v0.67 (tried 2026-12-13) | CesiumGS/cesium-native, a new issue | [Drafted](#a-tile-with-contents-loads-nothing) on 2026-12-13, not posted | None |
| **`AssetRequest.response` does not keep its request alive**: `future.wait().response` on a temporary request reads freed memory, a segmentation fault on Linux | calebbuffa/cesium-native-python: a commit to add to the first pull request, or a pull request of its own | Fixed with a test on the fork branch [`fix/response-keep-alive`](https://github.com/jo-chemla/cesium-native-python/tree/fix/response-keep-alive), one commit on top of `pr/batch` (2026-12-13); also in `perf/combined` | The add-on keeps the request in a variable |

</details>

### Withdrawn

- **cesium-native-python, several finished tiles handed over in one call, and the load threads' array work in
  C++**: no longer asked of the maintainer. Since 2026-12-10 we are collaborators of the repository, so both are
  our own work in the binding, listed on the [Roadmap](/dev/roadmap#the-binding-cesium-native-python).

- **cesium-native-python, `b3dm` tiles with padding** (item B1 of issue 2): retracted on 2026-10-22.
  cesium-native loads padded tiles; the failure was Blender's glTF importer refusing a GLB with trailing bytes,
  on the Python backend, fixed there by trimming.
- **cesium-native-python, an orthographic `ViewState`** (item B2 of issue 2): nothing to change. The binding has
  had the overload since its first commit, and the add-on uses it since 0.6.1
  ([Non-perspective cameras](/dev/cesium-native#non-perspective-cameras-orthographic-panoramic)).

## Drafts, not posted yet

Requests and comments that are written but not posted yet, kept here ready to paste (each block has a copy
button). Each is removed from this page once it is posted, and its row, if it has one, moves to
[Still open, opened by us](#still-open-opened-by-us).

### Answers to the maintainer on issues 2, 6 and 8

<details open>
<summary>Drafts</summary>

Three comments, answering his of 2026-12-10 on [#2](https://github.com/calebbuffa/cesium-native-python/issues/2#issuecomment-7597759303), [#6](https://github.com/calebbuffa/cesium-native-python/issues/6) and [#8](https://github.com/calebbuffa/cesium-native-python/issues/8). Written 2026-12-16, **not posted**. The import name is settled on our side: `cesium_native`, not `cesna`.

On #2, one pull request, the import name, B3:

````md
**One PR**: will do. [`batch/bindings`](https://github.com/jo-chemla/cesium-native-python/tree/batch/bindings), [`ci/release-partial`](https://github.com/jo-chemla/cesium-native-python/tree/ci/release-partial) and [`feat/box-tile-excluder`](https://github.com/jo-chemla/cesium-native-python/tree/feat/box-tile-excluder) go in together, with the package rename to `cesium-native-python`.

**Import name**
- Fully agree on not taking `import cesium`: that name should stay free for Cesium, the company.
- I'd go for `import cesium_native`: same name as `pip install cesium-native-python`, and it says what it wraps.
- `cesna` is short, but not descriptive enough: hard to guess from the package name, or to search for.
- Nothing is released on PyPI yet, so now is the right time. The rename is [one commit](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch%2Bimport-cesium_native), ready to go in the same PR if you're fine with it.

**B3**: measured again, not an issue anymore, I'd close it.
- The numpy work on the load threads is 3 to 4 ms of processor time per tile. With 4 worker threads instead of 20, Google's tiles of Rome fill as fast, so moving it to C++ would not load a view sooner.
- What did matter is now in C++: `BoxTileExcluder`, 4 ms per selection instead of 54 to 61 ms.

*Drafted with the help of Claude.*
````

On #6, the collaborator invitation:

````md
Thanks for the trust, happy to carry more of the load!

**How I'd work**
- Protecting `main` sounds good: changes through PRs, CI green, either of us can merge.
- Fixes, CI and docs: I merge once CI is green.
- Anything that changes the Python API: I ping you and leave it open a few days, then merge if you have no objection.

**What only you can do**
- The PyPI side: add this repo as a [trusted publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) for `cesium-native-python` (workflow `wheels.yml`, environment `pypi`). The publish job is already there, a `v*` tag then does the rest.
- Turn on the branch protection.

*Drafted with the help of Claude.*
````

On #8, the bump:

````md
Straight to the latest then: v0.67 is ported on [`pr/bump-v0.67`](https://github.com/jo-chemla/cesium-native-python/tree/pr/bump-v0.67).

- Wheels build on Linux, Windows and macOS ([run](https://github.com/jo-chemla/cesium-native-python/actions/runs/49092616497)), tests pass on the Windows one.
- [iconem/blender_ogc3dtiles](https://github.com/Iconem/blender_ogc3dtiles) runs on it unchanged: same tiles and same vertices as on v0.59, in the same time.
- It brings the memory-safety fixes of the Draco and meshopt decoders, and puts us closer to 3D Tiles 2.0.

I'll open it as a second PR, right after the batch one of #2. The first CI run will be long (1 to 3 h per system), since vcpkg rebuilds every port.

*Drafted with the help of Claude.*
````

</details>

### Pull request to cesium-native-python: the batch, the release workflow, `BoxTileExcluder`, the rename

<details open>
<summary>Draft</summary>

A pull request on [calebbuffa/cesium-native-python](https://github.com/calebbuffa/cesium-native-python/compare/main...jo-chemla:cesium-native-python:pr/batch), from the fork branch [`pr/batch`](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch): the three branches cherry-picked onto upstream `4b55c1a` (no conflict), plus the rename of the distribution. Prepared 2026-12-13, **not opened**. On the fork its tests pass ([19 passed on Linux, CPython 3.12](https://github.com/jo-chemla/cesium-native-python/actions/runs/49081943792)) and its Windows wheels build ([run](https://github.com/jo-chemla/cesium-native-python/actions/runs/49081942610)).

Import name: `cesium_native` is our choice (2026-12-16), proposed to the maintainer in the answer above. It is one commit on top, and the other name is there too: [`pr/batch+import-cesium_native`](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch%2Bimport-cesium_native) and [`pr/batch+import-cesna`](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch%2Bimport-cesna), both green on the fork. Once it is settled, fast-forward `pr/batch` to the one chosen and replace the *Import name* line below. The add-on imports the binding under any of the three names (`cesium_native`, `cesna`, `cesium`), on main since 2026-12-13.

Title: **Bindings batch, `BoxTileExcluder`, CI on pull requests, partial releases, package renamed to `cesium-native-python`**

````md
The batch of [#2](https://github.com/calebbuffa/cesium-native-python/issues/2#issuecomment-7597759303) as one PR, on top of `4b55c1a`. [iconem/blender_ogc3dtiles](https://github.com/Iconem/blender_ogc3dtiles) has been running on these branches since November.

**Bindings**
- `GilSafeCallable`: Python callables captured by cesium-native continuations (`run_in_worker_thread`, `run_in_main_thread`, `run_in_thread_pool`, the iTwin token refresh, the OAuth open-url callback) were destroyed on worker threads without the GIL.
- `CachingAssetAccessor(accessor, cache)`: takes an existing `ICacheDatabase`, so `SqliteCache(path, max_items)` sets the item limit, or one cache backs several accessors.
- `CurlAssetAccessor` on Linux: with no certificate set, `CURL_CA_BUNDLE` / `SSL_CERT_FILE`, else the first system bundle found. The default that #9 lacked.
- `BoxTileExcluder`: an `ITileExcluder` for oriented boxes in C++, next to `RasterizedPolygonsTileExcluder`. A Python excluder takes the GIL once per tile visited: 54 to 61 ms per selection over Google's tiles of Rome, 4 ms with the class. Also asked of cesium-native in [CesiumGS/cesium-native#1486](https://github.com/CesiumGS/cesium-native/issues/1486).
- `Node.ext_instance_features`: the classes were bound, the getter was missing.
- A docstring on `ViewState(view_matrix, projection_matrix, viewport_size)` (the flipped Y row), and `examples/minimal_preparer.py`.

**CI**
- `ci.yml`: one Linux wheel and pytest on pull requests and pushes to main, about 20 min with the vcpkg cache.
- `wheels.yml`: `macos-15` (GitHub retired `macos-14`); a release keeps the wheels that built when a runner is lost, and stays a pre-release until the set is complete.

**Rename**
- Distribution: `cesium-python` → `cesium-native-python` (pyproject, CMake project, README).
- Import name: unchanged in this branch. It is one mechanical commit, ready both ways: [`cesium_native`](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch%2Bimport-cesium_native) or [`cesna`](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch%2Bimport-cesna). Tell me which and I push it here.

**Checked**
- 19 tests pass on Linux ([run](https://github.com/jo-chemla/cesium-native-python/actions/runs/49081943792)), wheels build on Windows ([run](https://github.com/jo-chemla/cesium-native-python/actions/runs/49081942610)).

**Next**: the bump to cesium-native v0.67 as a second PR on top of this one.

*Drafted with the help of Claude.*
````

</details>

### Pull request to cesium-native-python: cesium-native v0.67

<details open>
<summary>Draft</summary>

A second pull request on [calebbuffa/cesium-native-python](https://github.com/calebbuffa/cesium-native-python), from the fork branch [`pr/bump-v0.67`](https://github.com/jo-chemla/cesium-native-python/tree/pr/bump-v0.67), stacked on [`pr/batch`](https://github.com/jo-chemla/cesium-native-python/tree/pr/batch): to open once the first one is merged, or against it. Prepared 2026-12-13, **not opened**. Wheels build on the three systems on the fork ([run](https://github.com/jo-chemla/cesium-native-python/actions/runs/49092616497)); the tests ran on the Windows CPython 3.13 wheel (24 passed, 2 for Linux skipped), not yet on Linux or macOS, where a pull request will run them. The add-on was run on that wheel without a change, see [what was rechecked](/dev/cesium-native#after-the-bump-what-was-rechecked-in-the-add-on).

Title: **Bump cesium-native from v0.59 to v0.67**

````md
The bump of [#8](https://github.com/calebbuffa/cesium-native-python/issues/8), straight to v0.67.0 as agreed, on top of the batch PR. Four commits: the submodule, the CMake library lists, the bindings and stubs, the tests.

**Why**: the out-of-bounds fixes of the Draco and meshopt decoders (v0.65, v0.66), and the `ViewState` changes of v0.64 and v0.65.

**What changes for Python**
- Removed: `cesium.gltf.ExtKhrGaussianSplattingHintsValue` (gone from cesium-native).
- SPZ: colours are no longer converted to float by default. `spz_decoder_options.force_float_accessors = True` on `TilesetContentOptions` or `GltfReaderOptions` gives the old behaviour. The default is left as cesium-native has it.
- `SubtreeAvailability.subtree()` returns a copy (or `None`); `create_empty` raises on failure; `content_id` must be 0.

**Kept as it was**, with a shim where the C++ moved or changed:
- `register_all_tile_content_types()` (`register_all_converter_types()` is the new name).
- `Tileset.for_each_tile` / `for_each_content` callbacks, without the new `refine` argument.
- `get_position_accessor_view` / `get_normal_accessor_view` return float32 `(N, 3)`, now for quantized accessors too.
- Module and class locations: `cesium.gltf.ImageAsset`, `Ktx2TranscodeTargets`, `cesium.tiles.selection.BoundingVolume`, `cesium.raster_overlays.GeoJsonDocumentRasterOverlay`.

**New**
- `SpzDecoderOptions`, `MeshPrimitiveModeOptions`, and their options on `GltfReaderOptions` and `TilesetContentOptions`.
- `cesium.gltf.get_color_accessor_view(model, primitive, color_set_index=0)`.
- `SubtreeAvailability.from_gltf(...)` and `.model()`.

**Not bound yet**: `Tile.group`, the `ViewState` measure and visibility delegates, `VectorTilesRasterOverlay`, bounding volume intersection tests, `FileFormat`. A tile with several `contents` still loads only `content` in cesium-native's loader.

**Checked**
- Wheels build on Linux, Windows and macOS ([run](https://github.com/jo-chemla/cesium-native-python/actions/runs/49092616497)); pytest on the Windows cp313 wheel.
- [blender_ogc3dtiles](https://github.com/Iconem/blender_ogc3dtiles) streams on it unchanged: Google 3D Tiles, a photomesh, Cesium World Terrain, `pnts` with Draco, voxels, `i3dm`, SPZ splats. Same tiles and the same vertices as on v0.59, in the same time; splat colours differ by 0.3 % (the SPZ default above).

**CI**: the vcpkg baseline changes, so the first run rebuilds every port (1 to 3 h per system).

*Drafted with the help of Claude.*
````

</details>

### Subtree JSON: `data:` buffers are requested through the asset accessor

<details open>
<summary>Draft</summary>

A new issue on [CesiumGS/cesium-native](https://github.com/CesiumGS/cesium-native/issues/new). Checked in the source of v0.67.0 and tried on a v0.67.0 build on 2026-12-13.

Title: **Subtree JSON: a buffer with a `data:` URI is requested through the asset accessor**

````md
- `SubtreeFileReader::loadJson` resolves every buffer `uri` against the subtree's URL and requests it from the `IAssetAccessor` ([SubtreeFileReader.cpp#L317-L331](https://github.com/CesiumGS/cesium-native/blob/v0.67.0/CesiumTilesetJsonReader/src/SubtreeFileReader.cpp#L317-L331)), a `data:` URI included.
- `CurlAssetAccessor` then fails with "URL using bad/illegal format", the subtree has no availability, and no tile of the tileset loads.
- `GltfReader` decodes `data:` URIs before it asks for external data ([decodeDataUrls.cpp](https://github.com/CesiumGS/cesium-native/blob/v0.67.0/CesiumGltfReader/src/decodeDataUrls.cpp)); the subtree reader could do the same.
- CesiumJS loads these subtrees: its buffer requests go through `fetch`, which reads `data:` URIs.

**Where it shows:** subtree JSON written by converters that inline small availability buffers as base64. In [iconem/blender_ogc3dtiles](https://github.com/Iconem/blender_ogc3dtiles), through [calebbuffa/cesium-native-python](https://github.com/calebbuffa/cesium-native-python), we answer `data:` requests in a wrapper around the asset accessor.

*Drafted with the help of Claude.*
````

</details>

### Subtree JSON: `contentAvailability` as one object is read as "no content"

<details open>
<summary>Draft</summary>

A new issue on [CesiumGS/cesium-native](https://github.com/CesiumGS/cesium-native/issues/new). Tried on v0.59.0 and v0.67.0 builds on 2026-12-13: no tile with the object, the whole tileset once the object is wrapped into an array.

Title: **Subtree JSON: `contentAvailability` written as one object loads no content**

````md
- The `3DTILES_implicit_tiling` extension wrote a subtree's `contentAvailability` as one object; 3D Tiles 1.1 made it an array.
- With the object form, cesium-native reads no content availability and no tile of the tileset loads, without an error. Example: [GeoTOP Delft voxels](https://bedrock.engineer/geotop-voxels/geotop_delft_10x/tileset.json).
- CesiumJS accepts both and wraps the object into an array ([ImplicitSubtree.js#L589-L594](https://github.com/CesiumGS/cesium/blob/1.148.1/packages/engine/Source/Scene/ImplicitSubtree.js#L589-L594)).
- A possible fix: the same wrap when the subtree JSON is read, or at least a warning that the property was dropped.

*Drafted with the help of Claude.*
````

</details>

### A tile with `contents` loads nothing

<details open>
<summary>Draft</summary>

A new issue on [CesiumGS/cesium-native](https://github.com/CesiumGS/cesium-native/issues/new). Checked in the source of v0.67.0 and tried on v0.59.0 and v0.67.0 builds on 2026-12-13. Search the tracker once more before posting: no open issue was found on 2026-12-13.

Title: **A tile with `contents` (3D Tiles 1.1, several contents) loads nothing**

````md
- `TilesetJsonLoader` reads a tile's `content` only ([TilesetJsonLoader.cpp#L426-L440](https://github.com/CesiumGS/cesium-native/blob/v0.67.0/Cesium3DTilesSelection/src/TilesetJsonLoader.cpp#L426-L440)). A tile that has `contents`, the 3D Tiles 1.1 form for several contents, is treated as a tile without content.
- On CesiumJS's [`MultipleContents` sample](https://github.com/CesiumGS/cesium/tree/1.148.1/Specs/Data/Cesium3DTiles/MultipleContents/MultipleContents) (`tileset_1.1.json`: one tile, two contents) nothing is rendered.
- Is this planned? Loading the first content, or each content as a tile of its own under the tile, would already show such tilesets.

*Drafted with the help of Claude.*
````

</details>

### A composite's `RTC_CENTER` moves its other inner tiles

<details open>
<summary>Draft</summary>

A new issue on [CesiumGS/cesium-native](https://github.com/CesiumGS/cesium-native/issues/new). Checked in the source of v0.67.0 on 2026-12-09. Left out of the two issues posted on 2026-12-11 (#1524, #1525), kept here.

Title: **A composite's `RTC_CENTER` moves its other inner tiles**

````md
- `B3dmToGltfConverter` writes the b3dm's `RTC_CENTER` as a model-wide `CESIUM_RTC` ([B3dmToGltfConverter.cpp#L168-L183](https://github.com/CesiumGS/cesium-native/blob/v0.67.0/CesiumGltfConverters/src/B3dmToGltfConverter.cpp#L168-L183)); `I3dmToGltfConverter` bakes its own into the root nodes ([I3dmToGltfConverter.cpp#L1001-L1003](https://github.com/CesiumGS/cesium-native/blob/v0.67.0/CesiumGltfConverters/src/I3dmToGltfConverter.cpp#L1001-L1003)).
- `CmptToGltfConverter` then joins the inner models with `Model::merge` ([CmptToGltfConverter.cpp#L110-L119](https://github.com/CesiumGS/cesium-native/blob/v0.67.0/CesiumGltfConverters/src/CmptToGltfConverter.cpp#L110-L119)), which keeps the first model's extensions and drops the others' (only `EXT_structural_metadata` is merged, [Model.cpp#L138](https://github.com/CesiumGS/cesium-native/blob/v0.67.0/CesiumGltf/src/Model.cpp#L138)).
- So a b3dm first shifts every later inner tile by its centre, and a b3dm after the first loses its centre. On CesiumJS's [`Composite` sample](https://github.com/CesiumGS/cesium/tree/1.148.1/Specs/Data/Cesium3DTiles/Composite/Composite) (a b3dm with `RTC_CENTER`, then an i3dm with absolute positions) the boxes stand 6,369 km above the buildings. CesiumJS draws each inner tile on its own, as the [composite spec](https://github.com/CesiumGS/3d-tiles/tree/main/specification/TileFormats/Composite) expects.
- A possible fix: before merging, bake each inner model's `CESIUM_RTC` into its root nodes with `applyRtcToNodes`, as the i3dm path already does.

*Drafted with the help of Claude.*
````

</details>

Blender's [AI Contributions Policy](https://developer.blender.org/docs/handbook/contributing/ai_contributions/) covers bug reports: the reporter writes the description in their own words, understands and has checked everything in it, and clearly marks any text or script passed along from a tool. Maintainers may close a report they suspect does not follow it. So the two drafts below are material to rewrite by hand, not text to paste, and the scripts are to be marked as written with Claude. Neither goes as a comment on #121019, which is a task for the module's own planning: each is filed as its own report that mentions it. Read 2026-12-11. **Postponed on 2026-12-11** until Jonathan has rewritten both in his own words.

### Depsgraph update after editing one mesh scales with the number of objects (eye-hidden ones included)

<details open>
<summary>Draft</summary>

A bug report on [projects.blender.org](https://projects.blender.org/blender/blender/issues/new) (Bug report template). Drafted 2026-12-02; kept as a report of its own, since Blender's triage takes one bug per report. The tracker was searched on 2026-12-11 (fourteen queries): no report of the same cost; the script was run again that day on 5.2.3 LTS and 5.3.0, with the same scaling on both. The repro script it names (`deg_repro.py`) is kept with the private drafts, not in the repository: attach it when posting.

Title: **Depsgraph update after editing one mesh scales with the number of objects (eye-hidden ones included)**

````md
**System Information**
Operating system: Windows 11 Pro
Graphics card: NVIDIA RTX A1000 Laptop GPU

**Blender Version**
Broken: 5.3.0, 5.2.3 LTS
Worked: none found (5.2.3 LTS scales the same way)

**Short description of error**
Moving one vertex of one mesh, then `view_layer.update()`, takes time in proportion to all the objects in the
view layer, not to what changed. Objects hidden with the eye (`hide_set`) cost as much as shown ones; only
objects with *Disable in Viewports* (`hide_viewport`) or in an excluded collection are free.

Plain mesh objects (a quad each, its own mesh, no modifier, no material, no parent). Median of 15, ms:

| Objects | All shown | 90 % hidden by the eye | 90 % `hide_viewport` | 90 % in an excluded collection |
|---|---|---|---|---|
| 1,000 | 9.4 | 8.2 | 0.4 | 0.5 |
| 3,000 | 28 | 40 | 1.6 | 2.5 |
| 10,000 | 155 | 106 | 10 | 11 |

Moving one object costs about a third of that, toggling one object's eye about two thirds. An update with
nothing tagged costs nothing.

Reading `deg_eval.cc` and `deg_eval_flush.cc`, each evaluation seems to walk every operation node a few
times whatever was tagged (`calculate_pending_parents_if_needed`, `schedule_graph` per stage, the flush
initialisation over every ID node, `deg_graph_clear_tags`). I haven't profiled which of these weighs most.

This matters for add-ons that keep many objects and change a few at a time: a streamed 3D Tiles scene
with 1,500 tile objects pays 20 to 30 ms of update for each batch of new tiles, almost all of it for
objects that did not change. Hiding them with the eye does not help, and `hide_viewport` triggers a
relations rebuild each time it is toggled.

Is the per-update cost expected to scale like this? An evaluation that visits only the tagged
operations and their dependents would make it proportional to the change.

No existing report found for this. #121019 (Depsgraph: Modernization) is the closest task.

**Steps to reproduce**
1. `blender --background --factory-startup --python deg_repro.py` (attached).
2. It builds the scenes above and prints the medians for one vertex moved, one object moved, one eye
   flipped and nothing changed.

*Drafted with the help of Claude.*
````

</details>

### Setting a node input or an Image Texture's image in one material scales with the number of materials

<details open>
<summary>Draft</summary>

A bug report on [projects.blender.org](https://projects.blender.org/blender/blender/issues/new) (Bug report template). Drafted 2026-12-02; kept as a report of its own, since Blender's triage takes one bug per report. The tracker was searched on 2026-12-11: no report of the same cost; the script was run again that day on 5.2.3 LTS and 5.3.0, with the same scaling on both. The repro script it names (`node_write_repro.py`) is kept with the private drafts, not in the repository: attach it when posting.

Title: **Setting a node input or an Image Texture's image in one material scales with the number of materials**

````md
**System Information**
Operating system: Windows 11 Pro
Graphics card: NVIDIA RTX A1000 Laptop GPU

**Blender Version**
Broken: 5.3.0, 5.2.3 LTS
Worked: none found (5.2.3 LTS scales the same way)

**Short description of error**
In a file with N materials (10 nodes each, one Image Texture), writing one value from Python into ONE
node of ONE material takes time in proportion to N. Writing the image that is already set costs the same
as changing it. Median of 30, ms:

| Materials in the file | Image set on a node | Same image set again | Socket default value |
|---|---|---|---|
| 10 | 0.013 | 0.013 | 0.014 |
| 1,000 | 0.087 | 0.087 | 0.087 |
| 3,000 | 0.51 | 0.49 | 0.50 |
| 10,000 | 1.57 | 1.55 | 1.57 |

It looks like the RNA update of a node property goes through every node tree of the file (node tree
update propagation) rather than the one tree that owns the node, and does so even when the value did not
change.

This matters when an add-on gives each new object its own material: in a streamed 3D Tiles scene with
3,000 tile materials, each new tile's image costs 0.5 ms to assign, and grows with the scene.

Could the update be limited to the tree that owns the node (and the trees that use it as a group), and
skipped when the value is unchanged?

No existing report found for this. #98501 and #97375 were regressions of node edits from Python in
3.1, fixed since; they scaled with the size of one tree, not with the number of trees in the file.

**Steps to reproduce**
1. `blender --background --factory-startup --python node_write_repro.py` (attached).
2. It builds the files above and prints the medians.

*Drafted with the help of Claude.*
````

</details>

## Pull requests received

Four pull requests by Ben Dyson on [jo-chemla/blender_ogc3dtiles](https://github.com/jo-chemla/blender_ogc3dtiles/pulls), opened 2026-12-10 after [issue 6](https://github.com/jo-chemla/blender_ogc3dtiles/issues/6). Read 2026-12-12.

| Pull request | State |
|---|---|
| [#9](https://github.com/jo-chemla/blender_ogc3dtiles/pull/9), requests on threads of their own and Concurrent Requests 64 | Not merged as Python: the pool is built in the binding (`ThreadPoolAssetAccessor`, a C++ accessor on the fork branch [`perf/request-pool`](https://github.com/jo-chemla/cesium-native-python/tree/perf/request-pool), 2026-12-13), with his version as the reference. *Concurrent Requests* stays at 20: 64 was not faster on Google, Cesium ion or a photomesh ([Performance](/dev/performance#requests-on-a-pool-in-the-binding-and-concurrent-requests-at-64)). [Answered 2026-12-12](https://github.com/jo-chemla/blender_ogc3dtiles/pull/9#issuecomment-7652366525) |
| [#10](https://github.com/jo-chemla/blender_ogc3dtiles/pull/10), streaming progress in the viewport | Merged 2026-12-12, with a preference to turn it off and a fixed place as a fallback; in 0.6.12 |
| [#11](https://github.com/jo-chemla/blender_ogc3dtiles/pull/11), BlenderGIS GeoScene | Parked: too complex for now. Reply drafted below, not posted |
| [#12](https://github.com/jo-chemla/blender_ogc3dtiles/pull/12), sidebar reorganised | Not to be merged, nothing taken from it. Reply drafted below, not posted |

### Reply on pull request 11 (GeoScene), not posted

````md
Read it through. The fit and its tests are solid: `tileset/georef.py` with no bpy, and the error table.

**Why I'm parking it for now**
- 3,300 lines over the origin code, with confirmation dialogs, a pending origin and a reference written by itself: more than I can review and keep working at the moment.
- It also changes what Globe Navigation and Origin at 3D Cursor may do.

**If you want to shrink it**
- Only follow the keys when `SRID`, `crs x`, `crs y` are there, behind *Use Scene Georeference*; plain ENU otherwise, nothing written.

No date on my side, I'd rather say so than leave it open without an answer.

*Drafted with the help of Claude.*
````

### Reply on pull request 12 (sidebar), not posted

````md
A lot of care in this, and the before/after screens help. I won't merge it though.

**Why**
- 50 files and most of `ui/__init__.py` rewritten: I can't review it against the work going on in the same panels, and it carries #11.
- Several behaviour changes ride along: Max SSE 8 → 16, settings moved to Preferences, older files' values ignored.

I'll close it, with thanks for the work that went into it!

*Drafted with the help of Claude.*
````

## Still open, opened by us

<details open>
<summary>26 requests</summary>

| Request | To | Status |
|---|---|---|
| A first release and a PyPI package, so that the add-on installs the wheel from upstream and not from our fork; design choices on the parked items (Python's lock in the load-thread callback, the SQLite cache shared by two processes, geometric error on `TileLoadResult`, cache options, properties against methods). Opened to ask for Python 3.13 wheels, it became the thread of the Blender integration's feedback | [calebbuffa/cesium-native-python#2](https://github.com/calebbuffa/cesium-native-python/issues/2), issue | Opened 2026-06-08. Four pull requests merged from it; [The batch update of 2026-12-10](https://github.com/calebbuffa/cesium-native-python/issues/2#issuecomment-7597759303) was answered the same day: one pull request, the bump may go to v0.67, and a question on the import name (`cesna` instead of `cesium`). We were made collaborators |
| Bump the vendored cesium-native from v0.59 to v0.66, in two steps. It brings the memory-safety fixes of the Draco and meshopt decoders, tiles with several contents, `VEC3` metadata columns and the view states a panorama would use ([what to recheck after the bump](/dev/cesium-native#after-the-bump-what-was-rechecked-in-the-add-on)) | [calebbuffa/cesium-native-python#8](https://github.com/calebbuffa/cesium-native-python/issues/8), issue | Opened 2026-11-11. Answered on 2026-12-10, here and on issue 2: go ahead, straight to the latest version. Ported to v0.67 on the fork branch [`pr/bump-v0.67`](https://github.com/jo-chemla/cesium-native-python/tree/pr/bump-v0.67) on 2026-12-13, [its pull request is drafted](#pull-request-to-cesium-native-python-cesium-native-v067), not opened |
| Cut tile geometry by a box or a polygon with a clipping `GltfModifier`, and leave out the tiles of a box with a tile excluder in C++. The add-on clips in its materials and tests boxes from Python ([Clipping](/features/clipping)) | [CesiumGS/cesium-native#1486](https://github.com/CesiumGS/cesium-native/issues/1486), issue | Opened 2026-11-02. Cesium agreed it belongs in cesium-native; [our reply of 2026-11-10](https://github.com/CesiumGS/cesium-native/issues/1486#issuecomment-6769509999) lists cuts that need no mesh boolean library; [numbers for the box excluder](https://github.com/CesiumGS/cesium-native/issues/1486#issuecomment-7593228774) added on 2026-12-10 |
| A `ViewState` that takes an eye position, a culling volume and a function computing each tile's error, for panoramic, fisheye and other cameras that are not a pinhole. The add-on selects for six 90° views of a cube meanwhile ([Non-perspective cameras](/dev/cesium-native#non-perspective-cameras-orthographic-panoramic)) | [CesiumGS/cesium-native#1501](https://github.com/CesiumGS/cesium-native/issues/1501), issue | Opened 2026-11-14. No answer yet |
| Let an application choose the tile load order: a comparison function, or a choice between a few built-in orders, on `TilesetOptions`. The order is fixed today: a group, then the angle to the view direction times the distance ([Which tiles load, and in which order](/dev/cesium-native#which-tiles-load-and-in-which-order)). The add-on only sets the options around it (`forbid_holes` on, `preload_siblings` off) | [CesiumGS/cesium-native#1524](https://github.com/CesiumGS/cesium-native/issues/1524), issue | Opened 2026-12-11. No answer yet |
| `CurlAssetAccessor` on `curl_multi`: a few threads for hundreds of requests, the worker threads left to decoding. Today a request holds a worker thread for its whole round trip, so no more requests are in flight than there are cores ([Requests in flight](/dev/cesium-native#requests-in-flight)). Meanwhile: Ben Dyson's accessor, which runs the requests on threads of their own; ported into the add-on, off by default | [CesiumGS/cesium-native#1525](https://github.com/CesiumGS/cesium-native/issues/1525), issue | Opened 2026-12-11. No answer yet |
| Size the points of an additively refined point cloud from the deepest loaded octree node around each point, so that a coarse tile's points shrink where finer tiles are shown. It is the method of the add-on's [adaptive size](/features/point-clouds#adaptive-size-under-finer-tiles-beta); the picture in the issue is a Blender render | [CesiumGS/cesium-unreal#1914](https://github.com/CesiumGS/cesium-unreal/issues/1914), issue | Opened 2026-11-04. [Our note of 2026-11-16](https://github.com/CesiumGS/cesium-unreal/issues/1914#issuecomment-6917500391) points to the three.js pull request below |
| The same adaptive point size for implicit `ADD` octrees in `PointCloudEffectsPlugin`. The [Point clouds](/features/point-clouds#adaptive-size-under-finer-tiles-beta) page shows its comparison picture | [NASA-AMMOS/3DTilesRendererJS#1783](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/1783) and [#1792](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/1792), issue and its pull request | Opened 2026-10-29 and 2026-11-14. Reviewed by the maintainer on 2026-12-04: adaptive size on implicit octrees accepted, with changes asked for (the active-nodes texture updated in place, tiles loaded before the plugin, a leak when a root is removed, naming); milestone v0.5.6. The changes are on the pull request since 2026-12-11 (master merged in, a changelog entry, the Potree example checked in a browser; lint and the 777 unit tests pass), with [a comment that goes through the review](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/1792#issuecomment-7633638968). Waiting for the next review |
| A reference thread on the `KHR_gaussian_splatting` glTF extension for splats in 3D Tiles: the splat tiles the add-on reads ([Gaussian splats](/features/gaussian-splats)) | [NASA-AMMOS/3DTilesRendererJS#863](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/863) and [mrdoob/three.js#30101](https://github.com/mrdoob/three.js/issues/30101), issues | Opened 2024-12-11 |
| Zoom with a middle-click drag in `EnvironmentControls`. A navigation gesture of the viewer, not a need of the add-on | [NASA-AMMOS/3DTilesRendererJS#788](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/788), issue | Opened 2024-10-07. Its pull request, #789, was closed on 2025-03-06 |
| Let a 3D Tiles traversal go breadth first, so that a low screen-space error does not fill the view one deep branch at a time. The same question as [the load order](/dev/cesium-native#which-tiles-load-and-in-which-order) in cesium-native | [CesiumGS/cesium#12377](https://github.com/CesiumGS/cesium/issues/12377), issue | Opened 2024-12-17 |
| A colour for the back faces of tile meshes, to read a photomesh from the inside. In Blender this is a choice in the material, so the add-on needs nothing here | [CesiumGS/cesium#11391](https://github.com/CesiumGS/cesium/issues/11391), issue | Opened 2023-07-04 |
| A pointer to py3dtiles' work on merging tilesets with insertion and update, for the `merge` command. Tilesets that only reference other tilesets are what [a tileset of tilesets](/features/several-tilesets#a-tileset-of-tilesets) streams | [CesiumGS/3d-tiles-tools#168](https://github.com/CesiumGS/3d-tiles-tools/issues/168), issue | Opened 2025-01-24 |
| Compute the 2D footprints of the tilesets a tileset references, down to a given level, without loading the data in a viewer | [CesiumGS/3d-tiles-tools#177](https://github.com/CesiumGS/3d-tiles-tools/issues/177), issue | Opened 2025-04-15 |
| Root files not named `tileset.json` in the `pipeline` command | [CesiumGS/3d-tiles-tools#186](https://github.com/CesiumGS/3d-tiles-tools/issues/186), issue | Opened 2025-07-09. A pipeline that works was found the same day; the thread was reopened and stays open |
| A command that decompresses KTX2 textures, to run over every tile of a tileset for software that cannot read them. The add-on decodes KTX2 through cesium-native | [CesiumGS/gltf-pipeline#665](https://github.com/CesiumGS/gltf-pipeline/issues/665), issue | Opened 2024-07-16 |
| Copy a lone, unpadded accessor whole in `interleaveAccessors`. It speeds up the writing of point tiles in 3dtiled, the middleware that serves COPC, Potree and other tiled formats to the add-on as 3D Tiles | [donmccurdy/glTF-Transform#1877](https://github.com/donmccurdy/glTF-Transform/pull/1877), pull request | Opened 2026-11-16. Reviewed on 2026-12-10: a simpler copy asked for, pushed the same day; checks pass, not merged yet |
| A thread to track an export of PotreeConverter's octrees to 3D Tiles. Potree clouds reach the add-on through a converter today | [potree/PotreeConverter#671](https://github.com/potree/PotreeConverter/issues/671), issue | Opened 2024-12-20 |
| `foreach_set` and `foreach_get` copy one item at a time for numpy `int32` arrays on Windows, and for signed buffers on unsigned properties. The add-on hands its integer arrays over as `intc` to stay on the fast path ([Performance](/dev/performance#integer-arrays-on-windows)) | [blender/blender#167412](https://projects.blender.org/blender/blender/issues/167412), bug report on projects.blender.org (Blender's tracker is not on GitHub) | Opened 2026-11-30. Labelled as needing information from the developers |
| The add-on in the list | [pka/awesome-3d-tiles#8](https://github.com/pka/awesome-3d-tiles/pull/8), pull request | Opened 2026-11-04. No answer yet (read 2026-12-10) |
| Whether the converter behind the site is available, then how its tiles follow the draft `KHR_gaussian_splatting_compression_spz_2` extension. The add-on reads its tilesets and honours its `EXT_splat_opacity` | [WilliamLiu-1997/3DGS-PLY-3DTiles-Converter-Website#1](https://github.com/WilliamLiu-1997/3DGS-PLY-3DTiles-Converter-Website/issues/1), issue | Opened 2026-09-10. Answered; [our note of 2026-11-12](https://github.com/WilliamLiu-1997/3DGS-PLY-3DTiles-Converter-Website/issues/1#issuecomment-6835029027) on the extension |
| Convert a COPC file to a 3D Tiles 1.1 implicit octree with the same hierarchy, without tiling it again | [mfbonfigli/gotiler#67](https://github.com/mfbonfigli/gotiler/issues/67), issue | Opened 2025-09-25. Version 3 reads COPC but tiles it again; kept open by the maintainer |
| Expose the walk of Spark's level of detail tree in its JavaScript API, to convert RAD splat scenes to 3D Tiles | [sparkjsdev/spark#372](https://github.com/sparkjsdev/spark/issues/372), issue | Opened 2026-06-16. Answered: not doable yet |
| Support for streamed SOG splat scenes | [sparkjsdev/spark#375](https://github.com/sparkjsdev/spark/issues/375), issue | Opened 2026-06-19 |
| The LCC splat format chunks space in X and Y only, not in Z, which is a limit for tall structures | [xgrids/LCCWhitepaper#4](https://github.com/xgrids/LCCWhitepaper/issues/4), issue | Opened 2026-06-26. No answer yet |
| Reading a `.3tz` tileset archive from a static host fails across origins, because of the range request it starts with | [zalmoxes-laran/3d-tiles-renderer-3tz#1](https://github.com/zalmoxes-laran/3d-tiles-renderer-3tz/issues/1) and [#2](https://github.com/zalmoxes-laran/3d-tiles-renderer-3tz/pull/2), issue and its pull request | Opened 2026-11-23. No answer yet (read 2026-12-10) |

</details>

## Still open, watched by us

Opened by others. We commented, were asked, or follow the thread.

<details>
<summary>31 threads opened by others</summary>

| Thread | In | Status |
|---|---|---|
| A user asks how to render the tilesets the binding loads | [calebbuffa/cesium-native-python#6](https://github.com/calebbuffa/cesium-native-python/issues/6), issue | Opened 2026-10-22. [Our answer of 2026-11-12](https://github.com/calebbuffa/cesium-native-python/issues/6#issuecomment-6828272518) gives the add-on as a worked example of a renderer on top of it |
| Tiles on the other side of the globe are not culled. A worldwide tileset of tilesets makes requests for datasets below the horizon | [CesiumGS/cesium-native#596](https://github.com/CesiumGS/cesium-native/issues/596), issue | Opened 2023-02-22. [Our comment of 2026-11-29](https://github.com/CesiumGS/cesium-native/issues/596#issuecomment-7257019321) asks for horizon culling |
| Mapbox Vector Tiles in cesium-native. Vector tiles cannot come through the add-on's overlays until then ([Raster overlays](/features/raster-overlays)) | [CesiumGS/cesium-native#1377](https://github.com/CesiumGS/cesium-native/issues/1377), issue | Opened 2026-05-27. [Our comment of 2026-11-29](https://github.com/CesiumGS/cesium-native/issues/1377#issuecomment-7256037274) gives our uses: water and land-cover masks for procedural content; [a follow-up of 2026-12-11](https://github.com/CesiumGS/cesium-native/issues/1377#issuecomment-7619809393) asks for buildings extruded at runtime |
| External assets of glTF 2.1, a part of 3D Tiles 2.0. For the binding's next bumps | [CesiumGS/cesium-native#1465](https://github.com/CesiumGS/cesium-native/issues/1465), issue | Opened 2026-10-12. Followed |
| Let clipping polygons change the geometry and not only hide pixels, so that physics, picking and shadows see the cut. The request that cesium-native#1486 builds on | [CesiumGS/cesium-unreal#1644](https://github.com/CesiumGS/cesium-unreal/issues/1644), issue | Opened 2025-03-31. Followed |
| Gaussian splats in Cesium for Omniverse, with the question of what goes into cesium-native | [CesiumGS/cesium-omniverse#750](https://github.com/CesiumGS/cesium-omniverse/issues/750), issue | Opened 2025-07-22. Followed |
| Follow-ups for draping imagery on 3D Tiles. The add-on drapes through cesium-native's raster overlays | [CesiumGS/cesium#12643](https://github.com/CesiumGS/cesium/issues/12643), issue | Opened 2025-05-30. Three comments of ours, the [last on 2025-07-11](https://github.com/CesiumGS/cesium/issues/12643#issuecomment-3062468103): the imagery level chosen for a tile, providers that miss a level |
| Follow-ups for SPZ splats, among them what a reader may assume about the glTF around the splats | [CesiumGS/cesium#12682](https://github.com/CesiumGS/cesium/issues/12682), issue | Opened 2025-06-21. Followed |
| Time-dynamic 3D Tiles: tilesets with a time axis | [CesiumGS/cesium#12977](https://github.com/CesiumGS/cesium/pull/12977), pull request | Opened 2025-10-11. Followed |
| A packaging format for a tileset in one file (`.3tz`, `.3dtiles`) | [CesiumGS/3d-tiles#727](https://github.com/CesiumGS/3d-tiles/issues/727), issue | Opened 2023-01-03. [Our question of 2024-08-27](https://github.com/CesiumGS/3d-tiles/issues/727#issuecomment-2311872813): reading such a file by range requests, without unpacking it |
| What "geolocated" means for a tileset. The add-on has to tell a tileset placed on the globe from one without a location | [CesiumGS/3d-tiles#803](https://github.com/CesiumGS/3d-tiles/issues/803), issue | Opened 2025-05-06. Followed |
| The vertical offset of a sample tileset listed in the specification's resources | [CesiumGS/3d-tiles#885](https://github.com/CesiumGS/3d-tiles/issues/885), issue | Opened 2026-10-05. [Our comments of 2026-10-06](https://github.com/CesiumGS/3d-tiles/issues/885#issuecomment-6016388258): where the tileset comes from, ways to express its transform |
| Improvements to `EXT_georeference` | [CesiumGS/glTF#139](https://github.com/CesiumGS/glTF/pull/139), pull request | Opened 2026-10-09. [Our comment of 2026-10-19](https://github.com/CesiumGS/glTF/pull/139#issuecomment-6270129059), as a producer of tilesets in ECEF and in projected coordinate systems |
| Improvements for merging tilesets, among them a hierarchy when there are many inputs | [CesiumGS/3d-tiles-tools#201](https://github.com/CesiumGS/3d-tiles-tools/issues/201), issue | Opened 2026-04-03. [Our comment of 2026-04-15](https://github.com/CesiumGS/3d-tiles-tools/issues/201#issuecomment-4255507449) links our #168 |
| The draft `KHR_gaussian_splatting_compression_spz_2` extension. The add-on reads tiles that use it ([Gaussian splats](/features/gaussian-splats#gltf-extensions-honoured-and-ignored)) | [KhronosGroup/glTF#2531](https://github.com/KhronosGroup/glTF/pull/2531), pull request | Opened 2025-09-29. Followed |
| L-GSC, another compression of splats in glTF | [KhronosGroup/glTF#2551](https://github.com/KhronosGroup/glTF/pull/2551), pull request | Opened 2026-01-16. [Our comment of 2026-09-10](https://github.com/KhronosGroup/glTF/pull/2551#issuecomment-5616114512) asks for a link to the reference implementation |
| Import of `EXT_meshopt_compression` in Blender's glTF importer, which the add-on's Python backend relies on. Without it, meshopt tiles need cesium-native to be decoded | [KhronosGroup/glTF-Blender-IO#1460](https://github.com/KhronosGroup/glTF-Blender-IO/issues/1460), issue | Opened 2021-08-27. [Our comments of 2026-04-15](https://github.com/KhronosGroup/glTF-Blender-IO/issues/1460#issuecomment-4253154029) |
| KTX and KTX2 textures in Blender's glTF importer and exporter | [KhronosGroup/glTF-Blender-IO#1896](https://github.com/KhronosGroup/glTF-Blender-IO/issues/1896), issue | Opened 2023-04-05. [Our comment of 2026-04-23](https://github.com/KhronosGroup/glTF-Blender-IO/issues/1896#issuecomment-4303850000) |
| Import of `KHR_texture_basisu` | [KhronosGroup/glTF-Blender-IO#1920](https://github.com/KhronosGroup/glTF-Blender-IO/issues/1920), issue | Opened 2023-05-17. Still open, though the pull request that enables it was merged (under *Merged or closed*). [Our comment of 2024-05-22](https://github.com/KhronosGroup/glTF-Blender-IO/issues/1920#issuecomment-2124762456) |
| Load the tiles near the centre of the screen first ([the load order](/dev/cesium-native#which-tiles-load-and-in-which-order)) | [NASA-AMMOS/3DTilesRendererJS#424](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/424), issue | Opened 2023-12-21. [Our comments of March 2024](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/424#issuecomment-1975183149): how CesiumJS mixes its priorities into one number |
| What is missing of implicit tiling | [NASA-AMMOS/3DTilesRendererJS#608](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/608), issue | Opened 2024-07-11. Followed |
| Plugins for other tiled formats: the formats that reach the add-on through a converter | [NASA-AMMOS/3DTilesRendererJS#943](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/943), issue | Opened 2025-01-23. Our comments since February 2025, the [last on 2026-11-23](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/943#issuecomment-7096138880): Potree, COPC, tiled splats, `.3tz` |
| Improvements to its vector tiles | [NASA-AMMOS/3DTilesRendererJS#1579](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/1579), issue | Opened 2026-05-17. [Our comment of 2026-05-18](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/1579#issuecomment-4475821235) |
| Extruded buildings from vector tiles, which nothing does for the add-on | [NASA-AMMOS/3DTilesRendererJS#1750](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/1750), issue | Opened 2026-09-16. Followed |
| Conversion from the original 3DGS PLY files to SPZ, the compression of the splat tiles | [nianticlabs/spz#5](https://github.com/nianticlabs/spz/issues/5), issue | Opened 2024-10-30. We listed the converters as they appeared, the [last on 2025-06-30](https://github.com/nianticlabs/spz/issues/5#issuecomment-3019748996) |
| Why SPZ is a format of its own, and not Parquet or another container | [nianticlabs/spz#7](https://github.com/nianticlabs/spz/issues/7), issue | Opened 2024-10-31. [Our comment of 2024-11-12](https://github.com/nianticlabs/spz/issues/7#issuecomment-2470599212) |
| Poor quality after a conversion from PLY to SPZ | [nianticlabs/spz#12](https://github.com/nianticlabs/spz/issues/12), issue | Opened 2024-12-05. [Our comment of 2025-01-27](https://github.com/nianticlabs/spz/issues/12#issuecomment-2615236728) |
| The Potree 2.0 file format, which has no specification besides this thread | [potree/potree#768](https://github.com/potree/potree/issues/768), issue | Opened 2020-02-14. [Our comment of 2024-10-15](https://github.com/potree/potree/issues/768#issuecomment-2414297142) lists the readers written from it |
| Google's 3D Tiles in a Potree scene, through 3DTilesRendererJS | [potree/potree#1408](https://github.com/potree/potree/pull/1408), pull request | Opened 2024-01-29. Three comments of ours, the [last on 2025-04-15](https://github.com/potree/potree/pull/1408#issuecomment-2804231829) |
| The tracker of another Blender add-on for 3D Tiles in Blender | [vvoovv/blosm#497](https://github.com/vvoovv/blosm/issues/497), issue | Opened 2024-05-22. Our comments since 2024 on tile formats and versions; [the add-on announced there on 2026-11-04](https://github.com/vvoovv/blosm/issues/497#issuecomment-6636250463) |
| Its list of public 3D Tiles datasets | [vvoovv/blosm#498](https://github.com/vvoovv/blosm/issues/498), issue | Opened 2024-05-22. We added open-data tilesets, the [last on 2025-10-28](https://github.com/vvoovv/blosm/issues/498#issuecomment-3455667096) |

</details>

## Merged or closed

<details>
<summary>49 entries, merged or closed</summary>

| Thread | In | Status |
|---|---|---|
| `pip install .` works on Windows, Linux and macOS | [calebbuffa/cesium-native-python#3](https://github.com/calebbuffa/cesium-native-python/pull/3), pull request, ours | Opened 2026-10-22, merged the same day |
| Wheels built in CI for the three systems and CPython 3.11 to 3.13, the Pythons Blender ships, with release and PyPI jobs | [calebbuffa/cesium-native-python#4](https://github.com/calebbuffa/cesium-native-python/pull/4), pull request, ours | Opened 2026-10-22, merged 2026-11-05 |
| Content types registered at import, integer and normalized accessor views, node transforms as arrays, `ImageAsset.pixels`, a check in `write_glb`, docstrings. Each removed a workaround of the add-on | [calebbuffa/cesium-native-python#5](https://github.com/calebbuffa/cesium-native-python/pull/5), pull request, ours | Opened 2026-10-22, merged 2026-11-05 |
| Python subclasses of `GltfModifier` can override `apply()` | [calebbuffa/cesium-native-python#7](https://github.com/calebbuffa/cesium-native-python/pull/7), pull request, ours | Opened 2026-11-02, merged 2026-11-05 |
| Every HTTPS request of the Linux wheel failed outside Red Hat's family of distributions, reported by Ben Dyson | [calebbuffa/cesium-native-python#9](https://github.com/calebbuffa/cesium-native-python/issues/9), issue | Opened 2026-11-12, closed 2026-11-27. The add-on passes the `certifi` bundle since 0.6.1 ([our answer](https://github.com/calebbuffa/cesium-native-python/issues/9#issuecomment-6824078178)); a default for the binding is on the `batch/bindings` branch |
| The add-on in the README's community projects | [CesiumGS/cesium-native#1488](https://github.com/CesiumGS/cesium-native/pull/1488), pull request, ours | Opened 2026-11-04, merged 2026-11-09 |
| `GltfModifier` kept working with raster overlays. A clipping modifier on a tileset with overlays needs it | [CesiumGS/cesium-native#1307](https://github.com/CesiumGS/cesium-native/pull/1307), pull request, followed | Opened 2026-02-16, merged 2026-11-04 |
| Load glTF 2.1 models as tilesets, which is 3D Tiles 2.0. The binding will have to follow the renamed and split libraries of its pull requests ([#1464](https://github.com/CesiumGS/cesium-native/pull/1464), [#1467](https://github.com/CesiumGS/cesium-native/pull/1467), [#1473](https://github.com/CesiumGS/cesium-native/pull/1473), [#1477](https://github.com/CesiumGS/cesium-native/pull/1477), [#1478](https://github.com/CesiumGS/cesium-native/pull/1478)) | [CesiumGS/cesium-native#1453](https://github.com/CesiumGS/cesium-native/issues/1453), issue, followed | Opened 2026-09-23, closed 2026-11-23 by [#1508](https://github.com/CesiumGS/cesium-native/pull/1508); its pull requests merged from 2026-11-05 to 2026-11-23 |
| A prototype of geometry clipping with a mesh boolean library | [CesiumGS/cesium-unreal#1818](https://github.com/CesiumGS/cesium-unreal/issues/1818), issue, followed | Opened 2026-03-27, closed 2026-04-27: the library needs closed meshes, which tiles are not. Our #1486 proposes cuts that need no boolean |
| `KHR_mesh_quantization` and `EXT_meshopt_compression` | [CesiumGS/cesium-unreal#515](https://github.com/CesiumGS/cesium-unreal/issues/515), issue | Opened 2021-06-29, closed 2023-08-01: added in cesium-native, which is where the add-on gets them |
| A raster overlay from a URL pattern with `{z}/{x}/{y}` | [CesiumGS/cesium-unreal#863](https://github.com/CesiumGS/cesium-unreal/issues/863), issue, ours | Opened and closed 2022-05-26, solved then with a WMS server in front of the tiles. cesium-native has a URL template overlay since, and the add-on uses it |
| The root tile's scale applied to the tileset's geometric error | [CesiumGS/cesium#11047](https://github.com/CesiumGS/cesium/pull/11047), pull request | Opened 2023-01-24, merged 2023-01-25. [Our comment of 2023-06-09](https://github.com/CesiumGS/cesium/pull/11047#issuecomment-1584544790) reported a tileset that still vanished at some error settings |
| CesiumJS moves to the newer splat extensions and deprecates the first one | [CesiumGS/cesium#12837](https://github.com/CesiumGS/cesium/issues/12837), issue | Opened 2025-08-25, closed 2025-08-27 by [#12843](https://github.com/CesiumGS/cesium/pull/12843) |
| 2D footprints from a tileset | [CesiumGS/cesium#13244](https://github.com/CesiumGS/cesium/pull/13244), pull request | Opened 2026-03-03, closed 2026-04-08 without a merge: its author kept only the geometry access, in another pull request |
| Clipping polygons no longer use a distance texture. The reason the add-on does not clip with a mask ([notes](/dev/notes/clipping)) | [CesiumGS/cesium#13654](https://github.com/CesiumGS/cesium/pull/13654), pull request, followed | Opened 2026-07-28, merged 2026-08-28 |
| Clipping polygons with holes | [CesiumGS/cesium#13660](https://github.com/CesiumGS/cesium/pull/13660), pull request, cited in the same notes | Opened 2026-08-03, merged 2026-08-28 |
| Implicit subtrees expanded as the traversal reaches them, not all at once when a subtree file loads | [CesiumGS/cesium#13808](https://github.com/CesiumGS/cesium/pull/13808), pull request, followed | Opened 2026-09-16, merged 2026-09-23 |
| An open-data section in the specification's resources: public tilesets to try the add-on on | [CesiumGS/3d-tiles#778](https://github.com/CesiumGS/3d-tiles/pull/778), pull request, ours | Opened 2024-09-02, merged 2024-09-04 |
| Custom variables in implicit tiling's content URLs | [CesiumGS/3d-tiles#815](https://github.com/CesiumGS/3d-tiles/pull/815), pull request, followed | Opened 2025-06-30, closed 2026-09-18 without a merge: it went into implicit tiling in 3D Tiles 2.0 |
| `combine` failed on older tilesets whose content is addressed by `url` and not `uri` | [CesiumGS/3d-tiles-tools#43](https://github.com/CesiumGS/3d-tiles-tools/issues/43), issue, ours | Opened 2023-06-10, closed 2024-06-24 by [#139](https://github.com/CesiumGS/3d-tiles-tools/pull/139) |
| Let `merge` write only the root JSON and leave the tilesets where they are. It is how a tileset of tilesets is written without copying a tile | [CesiumGS/3d-tiles-tools#44](https://github.com/CesiumGS/3d-tiles-tools/issues/44) and [#140](https://github.com/CesiumGS/3d-tiles-tools/pull/140), issue and its pull request, ours | Opened 2023-06-10; the pull request opened 2024-07-04 and merged 2024-07-05 |
| Relative URIs for the children of a merged tileset | [CesiumGS/3d-tiles-tools#142](https://github.com/CesiumGS/3d-tiles-tools/pull/142), pull request, ours | Opened 2024-07-09, closed 2024-07-24: done by [#143](https://github.com/CesiumGS/3d-tiles-tools/pull/143), which we tested (merged 2024-07-24) |
| The options of `upgrade` did not reach gltf-pipeline, met while decompressing the KTX2 textures of a tileset | [CesiumGS/3d-tiles-tools#144](https://github.com/CesiumGS/3d-tiles-tools/issues/144), issue, ours | Opened 2024-07-16, closed 2024-07-25: answered in the thread |
| Many `b3dm` tiles into one glTF | [CesiumGS/3d-tiles-tools#46](https://github.com/CesiumGS/3d-tiles-tools/issues/46), issue | Opened 2023-06-12, closed 2023-08-29: covered by the extended `upgrade`. We commented on tile transforms and on software that cannot read 3D Tiles, [Blender among them](https://github.com/CesiumGS/3d-tiles-tools/issues/46#issuecomment-1657925230) |
| How to merge several tilesets into one | [CesiumGS/3d-tiles-tools#119](https://github.com/CesiumGS/3d-tiles-tools/issues/119), issue | Opened 2024-04-25, closed 2024-04-27, with `merge` and `combine` told apart |
| A server for `.3tz` and `.3dtiles` packages | [CesiumGS/3d-tiles-tools#86](https://github.com/CesiumGS/3d-tiles-tools/pull/86), pull request | Opened 2023-11-19, merged 2026-04-14. [We asked](https://github.com/CesiumGS/3d-tiles-tools/pull/86#issuecomment-4668690005) whether the runtimes would read packages themselves |
| A Draco extension for point clouds | [KhronosGroup/glTF#1809](https://github.com/KhronosGroup/glTF/issues/1809), issue, followed | Opened 2020-05-06, closed 2026-10-05 as not planned: meshopt compression covers it |
| glTF 2.1, which 3D Tiles 2.0 is built on, with its threads on external assets ([#2586](https://github.com/KhronosGroup/glTF/issues/2586)), the 64-bit binary format ([#2594](https://github.com/KhronosGroup/glTF/issues/2594)) and accessor component types ([#2596](https://github.com/KhronosGroup/glTF/issues/2596)) | [KhronosGroup/glTF#2585](https://github.com/KhronosGroup/glTF/issues/2585), issue, followed | Opened 2026-05-27, closed 2026-12-01: the specification is now a review draft |
| `KHR_texture_basisu` import and export in Blender's glTF add-on, with the libktx that ships with Blender 5.3. Tiles with KTX2 textures can then be read by Blender's importer too | [KhronosGroup/glTF-Blender-IO#2759](https://github.com/KhronosGroup/glTF-Blender-IO/pull/2759), pull request, followed | Opened 2026-09-17, merged 2026-10-17. The export half, [#2698](https://github.com/KhronosGroup/glTF-Blender-IO/pull/2698), merged the same day; the import half, [#2696](https://github.com/KhronosGroup/glTF-Blender-IO/pull/2696), was closed as #2759 does both |
| Fixes found while comparing its point clouds with the add-on's, among them Potree 1.8 datasets that did not load | [NASA-AMMOS/3DTilesRendererJS#1780](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/1780), pull request, ours | Opened 2026-10-28, merged 2026-11-03 |
| Implicit `ADD` tilesets drew nothing once the root met the error target | [NASA-AMMOS/3DTilesRendererJS#1781](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/1781) and [#1782](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/1782), issue and its pull request, ours | Opened 2026-10-29, merged 2026-11-03 |
| Better point clouds: size attenuation, adaptive size, eye-dome lighting | [NASA-AMMOS/3DTilesRendererJS#912](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/912), issue, ours | Opened 2025-01-08, closed 2026-09-10 with `PointCloudEffectsPlugin` and a Potree reader. [Our note on Potree colours](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/912#issuecomment-6901134824) was added on 2026-11-15 |
| Clip a tileset by a box, planes or a polygon | [NASA-AMMOS/3DTilesRendererJS#457](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/457), issue, ours | Opened 2024-01-17, closed 2024-01-26: clipping planes on the tiles' materials did it. The add-on clips in its materials too |
| Filtering the tiles shown. Our clipping question started there | [NASA-AMMOS/3DTilesRendererJS#401](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/401), issue | Opened 2023-09-20, closed 2024-02-02 with no change needed |
| Tiles queued depth first, so shallow tiles did not load when the cache was full | [NASA-AMMOS/3DTilesRendererJS#428](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/428), issue | Opened 2023-12-22, closed 2024-08-27 by [#723](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/723) |
| Load the centre of the screen first, as CesiumJS does | [NASA-AMMOS/3DTilesRendererJS#496](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/496), issue, ours | Opened 2024-03-01, closed 2024-03-02 as a duplicate of #424 |
| Some Cesium ion tilesets came out black: their material is unlit | [NASA-AMMOS/3DTilesRendererJS#475](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/475) and [#474](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/474), issue and its pull request, ours | Opened 2024-02-08, merged 2024-02-09 |
| Read a tileset packed in one file (`.3tz`, `.3dtiles`) | [NASA-AMMOS/3DTilesRendererJS#722](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/722), issue, ours | Opened 2024-08-27, closed 2026-05-15. A community plugin now reads `.3tz` by range requests |
| A `.3tz` reader | [NASA-AMMOS/3DTilesRendererJS#1568](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/1568), pull request, followed | Opened 2026-04-28, closed 2026-11-07 without a merge |
| Tiles in the view that did not load, and loading speed | [NASA-AMMOS/3DTilesRendererJS#754](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/754), issue, ours | Opened 2024-09-18, closed 2024-09-28: too many subjects for one issue, and no example to reproduce it |
| Implicit tiling subtrees stored as JSON | [NASA-AMMOS/3DTilesRendererJS#1731](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/1731), pull request, followed | Opened 2026-09-07, closed 2026-11-03 in favour of [#1784](https://github.com/NASA-AMMOS/3DTilesRendererJS/pull/1784) |
| Take out of the queue the tiles a camera move made useless | [NASA-AMMOS/3DTilesRendererJS#1711](https://github.com/NASA-AMMOS/3DTilesRendererJS/issues/1711), issue, followed | Opened 2026-08-24, closed 2026-09-16: already done |
| Decompress KTX2 textures | [donmccurdy/glTF-Transform#591](https://github.com/donmccurdy/glTF-Transform/issues/591), issue | Opened 2022-05-23, closed 2025-03-13 by [#1622](https://github.com/donmccurdy/glTF-Transform/pull/1622) |
| COPC and LAS 1.4 in the Potree viewer | [potree/potree#1381](https://github.com/potree/potree/pull/1381), pull request | Opened 2023-11-29, merged 2023-12-12 |
| Conversions at the scale of a country's lidar survey | [potree/PotreeConverter#697](https://github.com/potree/PotreeConverter/pull/697), pull request | Opened and merged 2026-09-22 |
| The add-on in the list | [agmmnn/awesome-blender#146](https://github.com/agmmnn/awesome-blender/pull/146), pull request, ours | Opened and merged 2026-11-27 |
| 3D Tiles streaming in Blender, asked for in 2022. The add-on answers it | [domlysz/BlenderGIS#689](https://github.com/domlysz/BlenderGIS/issues/689), issue, ours | Opened 2022-07-18, closed 2026-12-03, a month after [we announced the add-on there](https://github.com/domlysz/BlenderGIS/issues/689#issuecomment-6631996403) |
| Keep the extra per-point attributes of a LAS file in the tiles | [mfbonfigli/gotiler#68](https://github.com/mfbonfigli/gotiler/issues/68), issue, ours | Opened 2025-09-25, closed 2026-09-26: version 3 exports any attribute. The add-on colours points by such columns |
| A finer `resolution` setting for the point cloud tiler | [mfbonfigli/gotiler#62](https://github.com/mfbonfigli/gotiler/issues/62), issue, ours | Opened 2024-12-17, closed 2026-11-02: version 3 was rewritten without that setting |

</details>
