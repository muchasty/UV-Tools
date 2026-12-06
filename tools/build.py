"""Build the installable extension: dist/uv_tools-<version>.zip (Edit > Preferences > Get Extensions > Install from Disk)."""

import pathlib
import tomllib
import zipfile

root = pathlib.Path(__file__).resolve().parents[1]
pkg = root / "uv_tools"
version = tomllib.loads((pkg / "blender_manifest.toml").read_text())["version"]
out = root / "dist" / f"uv_tools-{version}.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(pkg.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            z.write(f, f.relative_to(pkg))
    z.write(root / "LICENSE", "LICENSE")
print(out)
