#!/bin/bash
# Renders brand/*.html to PNG with the site's self-hosted fonts (run in CI after the fonts step). Usage: bash brand/render.sh
set -e
cd "$(dirname "$0")"
render(){ google-chrome --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --virtual-time-budget=8000 \
  --window-size="$2" --screenshot="$PWD/$1.png" "file://$PWD/$1.html" >/dev/null 2>&1; }
render x-header 1500,500
render x-avatar 400,400
render linkedin-cover 2256,382
ls -la *.png
