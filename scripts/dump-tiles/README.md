# dump-tiles

Downloads one level of detail of a 3D Tiles mesh as glTF, textures included. Needs Node, not Blender.

```
npm install
node dump.mjs <tileset.json> --geometric-error 0.2                                   # count only: tiles, triangles, decoded size
node dump.mjs <tileset.json> out.glb --geometric-error 0.2                           # one file, up to 4 GB
node dump.mjs <tileset.json> out.gltf --geometric-error 0 --chunk-max-MB 1000        # chunks, any total size
node dump.mjs <tileset.json> out.glb --geometric-error 0 --bbox-local -20,-10,-20,10,20,15
```

| Option | Meaning |
|---|---|
| `--input`, `--output` | Same as the first and second arguments |
| `--geometric-error` | Largest geometric error to accept, in metres. Default 0, full detail |
| `--bbox` | Clip box `west,south,minH,east,north,maxH`: longitude and latitude in degrees (EPSG:4326), and metres above the WGS 84 ellipsoid, not above sea level (the box of [3dtiled](https://github.com/Iconem/3dtiled-to-3dtiles)) |
| `--bbox-ecef` | Clip box `minX,minY,minZ,maxX,maxY,maxZ`: globe metres (EPSG:4978). Its sides follow the globe's axes, so on site the box is tilted: prefer `--bbox` for a level one |
| `--bbox-local` | Clip box `minX,minY,minZ,maxX,maxY,maxZ`: metres in the local frame, Z up. These are the coordinates Blender shows once the file is imported |
| `--chunk-max-MB` | Largest chunk of a `.gltf`. Default 1000 |

Each branch of the tileset stops at its first tile at or below the geometric error, so detail levels never overlap.

**Clip box.** Tiles outside it are not downloaded. In the others, triangles that miss the box are dropped; those on its faces stay whole, so the edge is jagged by one triangle. The count shows whole tiles, before that.

**Chunks.** A `.glb` cannot pass 4 GB, but a `.gltf` can have several buffers. The script goes down the tileset until a branch fits the size, and writes that branch as one `.glb` in `out_chunks/`: each chunk covers one area, and chunks can come from different levels of the tileset. Open a chunk alone, or open `out.gltf` to get them all: it uses the chunk files as its buffers, so keep them beside it. All share the same coordinates. Only one chunk is held in memory at a time.

- **Memory to open it**: `out.gltf` loads everything at once. Full detail of a 133-million-triangle tileset (5.4 GB) did not fit in Blender with 13 GB of free memory; its chunks opened one by one.
- **Cracks**: small gaps can show where neighbouring tiles stop at different levels.
- **Textures are copied as they are**: a tileset with KTX2 textures gives a glTF with KTX2 textures, which Blender's own importer does not read.
- **Not supported**: implicit tiling, `b3dm`, Draco, tilesets that need a key or a login.

## Coordinates

Metres in the tileset's local frame, Y up as glTF asks. Globe coordinates are too large for 32-bit vertices, so the transform from the local frame to the globe (EPSG:4978) is saved, not applied. It is the root transform of the tileset or, when the root has none, the first one below it that lands on the globe. All other transforms are applied.

It is saved as `rootTransform` in the `extras` of both the asset and the scene. `extras` is glTF's place for custom data: **`rootTransform` is this script's own name, no software applies it by itself**. Blender shows the scene's copy as a custom property of the scene. It is 16 numbers in column-major order, as in 3D Tiles, for Z-up coordinates:

```
x, y, z = X, -Z, Y                                   # glTF vertex (X, Y, Z) to Z up
globe = rootTransform * (x, y, z, 1)                 # in 64-bit floats
```
