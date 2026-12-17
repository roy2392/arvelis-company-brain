#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 edit.py
npx --yes hyperframes@0.10.25 render . --fps 30 --quality standard --workers 3 --output ../Caldova-Checkout-master.mp4
python3 finish.py
