#!/usr/bin/env bash
# Environment setup script for cloud sessions. Runs as root when the environment is built; must finish in a few
# minutes and exit 0 so the result is cached. Written on 2026-12-24 and NOT yet run on the cloud machine:
# lane S0 runs it, fixes what fails and records the outcome in tools/cloud/ENVIRONMENT-REPORT.md.
set -u
export DEBIAN_FRONTEND=noninteractive

apt-get update -y || echo "setup: apt-get update failed"
# osmium-tool and gdal for map extracts; the libraries below are what headless Blender needs at import time.
apt-get install -y --no-install-recommends \
  osmium-tool gdal-bin \
  libgl1 libegl1 libxi6 libxkbcommon0 libsm6 libxrender1 libxfixes3 libxxf86vm1 \
  || echo "setup: some apt packages failed"

# Python packages every lane uses. Lanes pin their own extras in their requirements.txt.
python3 -m pip install --break-system-packages --quiet \
  numpy scipy shapely pyproj trimesh pygltflib jsonschema pytest openpyxl \
  || echo "setup: pip install failed"

exit 0
