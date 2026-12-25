#!/bin/bash
# ONION-00 (слово автора 25.12.2026: «луковая система» телефона): проба цепочки на 12 приложениях с другим seed. В замер не входит.
set -euo pipefail
exec bash experiments/2026-12-25_ONION-00/jobs/onion00.sh "$1" 12 1
