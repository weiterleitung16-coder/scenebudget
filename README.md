# SceneBudget

**Local-first asset budget checks for indie and mobile game development.**

Early development · v0.1.0 prototype

AI-assisted and procedural game pipelines can generate hundreds of assets quickly. Oversized textures, excessive geometry and identical files are easy to miss until a build becomes slow or large. SceneBudget provides a repeatable, dependency-free first-pass audit before an asset enters the game.

## Quick start

Python 3.10+; no runtime dependencies.

```sh
python scenebudget.py path/to/assets --output report.json
python scenebudget.py path/to/assets --config examples/mobile.json --strict
python -m unittest discover -s tests -v
```

Optional local installation: `python -m pip install .`.

## Current capabilities

- Scan glTF 2.0 JSON and binary GLB models for raw mesh triangle counts, meshes, material slots and texture slots.
- Read external PNG/JPEG texture dimensions and estimate uncompressed RGBA8 memory.
- Flag configurable per-file budgets for geometry, dimensions and file size.
- Group byte-identical assets using SHA-256; no asset files are modified.
- Export machine-readable JSON and use nonzero exit codes in CI.

## Limitations

This is an early prototype, not a graphics profiler. Triangle counts describe unique mesh definitions, not the number rendered per frame or node instances. Texture memory estimates exclude mipmaps and actual GPU compression. Embedded images are not audited yet. File-size checks do not include external .bin buffers. Duplicate matching covers exact bytes only. Performance must still be measured on target hardware.

## Roadmap

- [ ] Embedded glTF/GLB textures and external buffer accounting
- [ ] Scene instances, LODs and per-scene budgets
- [ ] KTX2/ASTC texture reports
- [ ] HTML dashboard and reports across Git revisions
- [ ] Blender and Godot integration
- [ ] Community presets for mobile and desktop projects

Contributions and reproducible bug reports are welcome. This project is in early development; no adoption or production-readiness claims are made.

Licensed under MIT.
