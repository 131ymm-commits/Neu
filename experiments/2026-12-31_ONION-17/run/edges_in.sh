#!/bin/bash
set -eo pipefail
git config --global --add safe.directory '*'
export RUSTUP_TOOLCHAIN=1.101.0 PYTHONDONTWRITEBYTECODE=1
timeout 1800 python3 -B /run17/edges.py /w/programs /w/out/edges.json 2>&1
