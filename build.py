"""
Build script: creates blenderanimbotesque.zip for Blender addon installation.
Usage: python build.py
"""

import zipfile
import os

ADDON_NAME = "blenderanimbotesque"
RELEASE_DIR = "release"
OUTPUT_ZIP = f"{RELEASE_DIR}/{ADDON_NAME}.zip"
FILES = ["__init__.py"]

os.makedirs(RELEASE_DIR, exist_ok=True)

with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for f in FILES:
        zf.write(f, arcname=f"{ADDON_NAME}/{f}")

print(f"Built {OUTPUT_ZIP}")
