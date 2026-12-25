#!/bin/bash
# ONION-01, шаг 0 (без трат): скачать восемь программ на закреплённых коммитах, поставить их в docker, записать версии библиотек, лицензии, справку команд.
# Чужой код собирается и запускается только внутри docker; секрета с ключом у этих команд в окружении нет.
set -euo pipefail
unset ANTHROPIC_API_KEY || true
export GIT_TERMINAL_PROMPT=0
OUT="$(realpath "$1")"; D="$(realpath experiments/2026-12-25_ONION-01)"; W="$(mktemp -d)"
echo "начало $(date -u +%H:%M:%S) ${GITHUB_SHA:-}"
python3 - "$D/programs.json" > "$W/list.txt" <<'PY'
import json, sys
for k, p in json.load(open(sys.argv[1]))['программы'].items(): print(k, p['url'], p['commit'], p['команда'])
PY
mkdir -p "$W/src" "$OUT/src" "$OUT/help"
while read -r id url c cmd; do
  git clone -q "$url" "$W/src/$id" < /dev/null
  git -C "$W/src/$id" checkout -q "$c"
  echo "$id $(git -C "$W/src/$id" log -1 --format='%H %cI') $(git -C "$W/src/$id" ls-files | wc -l) файлов" | tee -a "$OUT/commits.txt"
done < "$W/list.txt"
cat > "$W/Dockerfile" <<'DF'
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
RUN apt-get update -qq && apt-get install -y -qq git > /dev/null && rm -rf /var/lib/apt/lists/*
COPY src /src
RUN pip install -q --root-user-action=ignore coverage && for p in shyaml cfn-flip remarshal yamale csvtomd jtbl ydiff rst-lint; do echo "== $p"; pip install -q --root-user-action=ignore /src/$p || echo "НЕ ПОСТАВИЛАСЬ $p"; done
DF
docker build -q -t onion01-fetch "$W" 2>&1 | tail -5
docker run --rm --network none onion01-fetch pip freeze --all | tee "$OUT/freeze.txt"
while read -r id url c cmd; do
  echo "== $id"; docker run --rm --network none onion01-fetch sh -c "command -v $cmd && $cmd --help" > "$OUT/help/$id.txt" 2>&1 < /dev/null || echo "код выхода справки $?"
  head -2 "$OUT/help/$id.txt"
  python3 - "$W/src/$id" "$OUT/src/$id" <<'PY'
import os, shutil, sys, subprocess
src, dst = sys.argv[1:]; os.makedirs(dst, exist_ok=True); n = 0
for f in subprocess.run(['git', '-C', src, 'ls-files', '-z'], capture_output=True, check=True).stdout.decode('utf-8', 'surrogateescape').split('\0'):
    p = os.path.join(src, f)
    if not f or os.path.islink(p) or not os.path.isfile(p) or os.path.getsize(p) > 200_000: continue
    base = os.path.basename(f).lower(); ext = os.path.splitext(base)[1]
    if ext in ('.py', '.md', '.rst', '.txt', '.toml', '.cfg', '.yaml', '.yml', '.json', '.csv', '.org') or base.startswith(('license', 'licence', 'copying', 'unlicense', 'notice', 'readme')) or (ext == '' and '/' not in f):
        if any(s in f for s in ('.github/', '.gitlab', '.travis', 'node_modules')): continue
        os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True); shutil.copy(p, os.path.join(dst, f)); n += 1
print('скопировано', n)
PY
done < "$W/list.txt"
du -sh "$OUT/src"
echo "конец $(date -u +%H:%M:%S)"
