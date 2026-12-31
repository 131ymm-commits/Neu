#!/bin/bash
# Проба стенда на игрушке с заранее известными ответами.
set -eo pipefail
ulimit -v 6000000
patch --version | head -1; git --version
python3 -B /run17/trial.py 2>&1
