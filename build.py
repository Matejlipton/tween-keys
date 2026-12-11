"""
Build script: creates release/tween_keys.zip.

The zip installs both as a Blender 4.2+ extension (Install from Disk) and as a
legacy add-on on Blender 4.0 / 4.1 (Add-ons > Install).

Usage: python build.py
"""

import os
import zipfile

ADDON_NAME = "tween_keys"
RELEASE_DIR = "release"
OUTPUT_ZIP = os.path.join(RELEASE_DIR, f"{ADDON_NAME}.zip")
FILES = ["__init__.py", "blender_manifest.toml", "README.md", "LICENSE"]

os.makedirs(RELEASE_DIR, exist_ok=True)

with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for f in FILES:
        zf.write(f, arcname=f"{ADDON_NAME}/{f}")

print(f"Built {OUTPUT_ZIP}")
