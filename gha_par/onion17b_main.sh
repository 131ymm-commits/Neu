#!/usr/bin/env bash
# ONION-17B, основной прогон целиком: четыре программы с базой, остановка или остальное, сорванное повторяется здесь же. Порядок — stand/main.sh, план — experiments/2026-12-31_ONION-17B/PREREG-ONION-17B.md.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=7.2; source experiments/2026-12-31_ONION-17B/stand/paid.sh
PIECES=$PWD/gha_out/onion17b_digest/base/kit
bash "$E/stand/image.sh" "$K/kit"
source "$E/stand/main.sh"
