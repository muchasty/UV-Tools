# UV Tools and Batch FBX Export for Blender

Two Blender extensions (Blender 5.0 or newer), installed separately:

- **UV Tools**: Lightmap Auto UV, Sure UVW Map, UV Equalize.
- **Batch FBX Export**.

The version number is shown in the panel names (e.g. *UV Tools 2.1.0*), so an old copy is easy to spot.

| Tool | What it does |
|---|---|
| **Lightmap Auto UV** | Adds a lightmap UV map to every selected mesh: smart unwrap, then packing with a margin in lightmap pixels. Texture UVs are not touched. |
| **Sure UVW Map** | Box or best-planar projection in real-world units: one UV tile = *Tile Size* meters (1 m by default), also on scaled or rotated objects. |
| **UV Equalize** | Gives the selected objects the same UV scale: real-world (1 tile = N m), the active object's, or the average. |
| **Batch FBX Export** | Exports each selected object to its own FBX file. The scene is not modified. |

Every tool opens a settings dialog first and runs when you press **Enter** (or the button). **Esc** cancels. The last used settings are stored in the .blend file. After running, you can still adjust the result in the *Adjust Last Operation* panel.

## Install

1. Download `uv_tools-<version>.zip` and/or `batch_fbx_export-<version>.zip` from [Releases](https://github.com/muchasty/UV-Tools/releases).
2. In Blender, open **Edit > Preferences > Get Extensions**, then **⌄ > Install from Disk…**, and pick the zip.
3. Disable or remove the old single-file add-ons (*Lightmap Auto UV*, *Sure UVW Map*, *UV Equalize*, *Batch FBX exporter*). They use the same command names, so they must not be enabled together with the new ones.

The tools are in:

- **3D Viewport > Sidebar (N) > UV > UV Tools**
- **UV menu** (3D Viewport and UV Editor)
- **Object** menu (UV Equalize)
- **Sidebar > Export** and **File > Export** (Batch FBX)

## Lightmap Auto UV

![Lightmap Auto UV: settings dialog and the resulting lightmap UV layout](docs/images/lightmap-auto-uv.png)

- **Lightmap Resolution / Margin [px]**: the margin is computed for the given resolution (e.g. 4 px at 1024).
- **Packing** offers four packers:
  - *Smart UV Project* (default, fastest): uses the unwrap's own packing.
  - *Blender Packer*: repacks by bounding boxes.
  - *Lightmap Pack*: Blender's one-box-per-face packer.
  - *UVPackmaster*: uses the add-on (version 3 or 4) if it is installed, with the settings from its own panel (margin included). Otherwise the Blender Packer is used. *Margin [px]* is then used only for the unwrap.
- **Replace Existing Lightmap UV**: reuses the UV map with the same name, so the UV channel order does not change.
- Objects that already have 8 UV maps are skipped and reported.

## Sure UVW Map

![Sure UVW Map: the same 1 m checker on a rotated wall, a 1 m cube, a non-uniformly scaled pillar and a floor](docs/images/sure-uvw-map.png)

- **Tile Size [m]**: the real-world size of one UV tile. It respects the scene unit scale.
- **World Space**: uses object scale and rotation, so 1 m stays 1 m. Turn it off for the old behaviour, which uses mesh coordinates only.
- In Edit Mode only the selected faces are mapped.
- **Use Texture Aspect** is off by default. With a non-square texture, it would break the 1 tile = N m rule.

## UV Equalize

![UV Equalize dialog](docs/images/uv-equalize.png)

- **Real-World Size**: one UV tile = *Tile Size* meters on every selected object. No reference object is needed.
- **Active Object**: matches the UV scale of the active object (the original behaviour).
- **Average Islands and Pack**: first equalizes islands inside each object, so the scale holds per island, not only on average.

## Batch FBX Export

![Batch FBX Export: Sidebar panel and export dialog](docs/images/batch-fbx-export.png)

- **Export Path** is set in the Sidebar (Export tab) and in the dialog; both show the same path, stored in the .blend file.
- Two buttons: **Batch Export WORLD origin** keeps scene positions; **Batch Export SELF origin** exports every object at its own origin.
- **Apply Rotation & Scale** bakes them into the exported mesh only. Nothing changes in the scene.
- Files are named after the objects.

## Quick Favorites and keymaps

The tools keep their original command names, so existing Quick Favorites entries and shortcuts still work:

| Tool | Command |
|---|---|
| Lightmap Auto UV | `object.auto_lightmap` |
| Sure UVW Map | `object.sureuvw_operator` (`action='box'` / `'bestplanar'`) |
| UV Equalize | `uv.uv_equalize` |
| Batch FBX Export | `pea.batch_export` (`selforigin=False` / `True`) |

## Development

The tests run headless with the `bpy` module:

```bash
pip install bpy==5.2.* pytest
python -m pytest tests
python tools/build.py        # -> dist/uv_tools-<version>.zip, dist/batch_fbx_export-<version>.zip
```

## Authors and license

- UV Tools: Tomasz Muszyński, Jakub Uhlik, Alexander Milovsky.
- Batch FBX Export: Tomasz Muszyński, Patrick Jezek.

GPL-3.0-or-later (see [LICENSE](LICENSE)). UV Equalize is based on code released under GPL-2.0-or-later.
