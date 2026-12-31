#!/bin/bash
# Внутри коробки: настоящие архивы против GNU tar и против порч, которых проверки не заметили
set -eo pipefail
python3 -B /run17/real.py /w/targz /w/arc /w/result.json /w/real.json /w/mutants.jsonl
