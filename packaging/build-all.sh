#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bash ./build-deb.sh
bash ./build-appimage.sh
ls -la ../dist
