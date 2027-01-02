#!/bin/bash
# FMM-01 р2 проверяющего, находка 4: стенд замка заданий. Временный git-репозиторий (не репозиторий проекта): fmm/ и копия
# задания в experiments/…/jobs и в gha_par/. Замок — строки задания fmm_p1.sh от «git cat-file» до строки «KM=» (на a616f8aa —
# сверка fmm/ с коммитом кода; с патчем patch_jobs_lock.diff — ещё сверка самого задания с копией в папке опыта).
# Случаи: чисто; правка fmm/flip.c; правка параметров задания в gha_par/ (закоммичена, копия в папке опыта — прежняя).
# bash lock_stand.sh ПАПКА_ИСХОДНАЯ ПАПКА_С_ПАТЧЕМ   (обе — из git archive: fmm/ и experiments/2026-12-15_FMM-01/jobs/)
set -u
for SRC in "$(realpath "$1")" "$(realpath "$2")"; do
  W="$(mktemp -d)"; cd "$W" || exit 2
  git init -q; git config user.email s@s; git config user.name s
  mkdir -p fmm experiments/2026-12-15_FMM-01/jobs gha_par
  cp "$SRC"/fmm/* fmm/
  cp "$SRC/experiments/2026-12-15_FMM-01/jobs/fmm_p1.sh" experiments/2026-12-15_FMM-01/jobs/
  cp "$SRC/experiments/2026-12-15_FMM-01/jobs/fmm_p1.sh" gha_par/
  git add -A && git commit -qm base; BASE="$(git rev-parse HEAD)"
  echo "== $SRC"
  case_() {
    sed -n '/^git cat-file/,/^KM=/p' gha_par/fmm_p1.sh | sed '$d' > "$W.lock"
    local out; out="$(mktemp -d)"
    bash -c "set -euo pipefail; OUT='$out'; CODE='$BASE'; . '$W.lock'" gha_par/fmm_p1.sh >/dev/null 2>&1
    echo "  $1: выход $?"
  }
  case_ "чисто"
  echo "// правка" >> fmm/flip.c; case_ "правка fmm/flip.c"; git checkout -q fmm/flip.c
  sed -i 's/--workers 4/--workers 4 --dry/' gha_par/fmm_p1.sh; git add -A; git commit -qm job
  case_ "правка параметров задания в gha_par (закоммичена)"
  cd / && rm -rf "$W" "$W.lock"
done
