# dump-tiles

Downloads one level of detail of a 3D Tiles mesh as glTF, textures included. Needs Node, not Blender.

```
npm install
node dump.mjs <tileset.json> 0.2                 # count only: tiles, triangles, decoded size
node dump.mjs <tileset.json> 0.2 out.glb         # one file, up to 4 GB
node dump.mjs <tileset.json> 0.2 out.gltf 1000   # chunks of at most 1000 MB (the default)
```

The first number is the largest geometric error to accept, in metres. Each branch of the tileset stops at its first tile at or below it, so detail levels never overlap. `0` gives full detail.

**Chunks.** A `.glb` cannot pass 4 GB, but a `.gltf` can have several buffers. The script goes down the tileset until a branch fits the size, and writes that branch as one `.glb` in `out_chunks/`: each chunk covers one area, and chunks can come from different levels of the tileset. Open a chunk alone, or open `out.gltf` to get them all: it uses the chunk files as its buffers, so keep them beside it. All share the same coordinates. Only one chunk is held in memory at a time.

- **Coordinates**: metres in the tileset's local frame, Y up. The root transform (local to globe) is not applied; it is saved in `asset.extras.rootTransform`, as 16 numbers in column-major order, for Z-up coordinates. Transforms of tiles below the root are applied.
- **Cracks**: small gaps can show where neighbouring tiles stop at different levels.
- **Not supported**: implicit tiling, `b3dm`, Draco, tilesets that need a key or a login.
