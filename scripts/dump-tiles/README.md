# dump-tiles

Downloads one level of detail of a 3D Tiles mesh and merges it into a single `.glb`, textures included. Needs Node, not Blender.

```
npm install
node dump.mjs <tileset.json> 0.2            # count the tiles only
node dump.mjs <tileset.json> 0.2 out.glb    # download and merge
```

The number is the largest geometric error to accept, in metres. Each branch of the tileset stops at its first tile at or below it, so detail levels never overlap. `0` gives full detail.

- **Coordinates**: metres in the tileset's local frame, Y up. The root transform (local to globe) is not applied; it is saved in `asset.extras.rootTransform`, as 16 numbers in column-major order, for Z-up coordinates. Transforms of tiles below the root are applied.
- **Memory**: everything is held in memory, and a `.glb` stops at 4 GB. Full detail of a large tileset needs one file per tile instead.
- **Cracks**: small gaps can show where neighbouring tiles stop at different levels.
- **Not supported**: implicit tiling, `b3dm`, Draco, tilesets that need a key or a login.
