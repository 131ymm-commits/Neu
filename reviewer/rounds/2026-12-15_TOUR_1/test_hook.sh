#!/bin/bash
# Мои проверки крюка .githooks/pre-commit (коммит 407317d7, blob b8e3c539) на стенде-репозитории.
# bash test_hook.sh ИСХОДНИК_КОРНЯ СТЕНД [КРЮК]   (КРЮК — проверяемый файл крюка; по умолчанию ИСХОДНИК/.githooks/pre-commit)
# ledger.py на стенде — заглушка (verify-plans → 0): проверяется только часть 3 крюка (замок «регистрация»).
set -u
SRC=$1; ST=$2; HOOK=${3:-$1/.githooks/pre-commit}
rm -rf "$ST"; mkdir -p "$ST/tools" "$ST/.githooks" "$ST/reviewer/rounds/R3"
cp "$SRC/tools/reviewer_track.py" "$ST/tools/"
cp "$HOOK" "$ST/.githooks/pre-commit"; chmod +x "$ST/.githooks/pre-commit"
printf 'import sys\nsys.exit(0)\n' > "$ST/tools/ledger.py"
printf '[{"id": "П1", "prediction": "a", "criterion": "c", "p": 0.5}]' > "$ST/reviewer/rounds/R3/predictions.json"
: > "$ST/reviewer/track.jsonl"
cd "$ST" && git init -q && git config user.email x@x && git config user.name x && git config core.hooksPath .githooks
git add -A && git commit -qm base
closed() {  # строка раунда регистрации без находок и с одним предсказанием — этап закрыт
  printf '{"op": "round", "experiment": "%s", "round": 3, "stage": "регистрация", "predictions": 1, "dir": "reviewer/rounds/R3", "findings": []}\n' "$1" >> reviewer/track.jsonl
}
try() {  # имя, ожидание (pass|block)
  if git commit -qm "$1" > /tmp/hook_out.txt 2>&1; then got=pass; else got=block; fi
  if [ "$got" = "$2" ]; then echo "ok   $1 — $got"; else echo "FAIL $1 — ждал $2, вышло $got"; fi
  git reset -q --hard HEAD 2>/dev/null; git clean -qfd 2>/dev/null
}
# 1. Новый PREREG без раунда — блок
mkdir -p experiments/2026-12-15_A-1 && echo x > experiments/2026-12-15_A-1/PREREG-A-1.md && git add -A
try 'H1 PREREG без раунда регистрации' block
# 2. Этап закрыт — проходит
closed A-1; git add -A && git commit -qm 'track A-1'
mkdir -p experiments/2026-12-15_A-1 && echo x > experiments/2026-12-15_A-1/PREREG-A-1.md && git add -A
try 'H2 PREREG при закрытом этапе' pass
# 3. Переименование черновика в PREREG (git mv) — этап B-1 не закрыт
mkdir -p experiments/2026-12-15_B-1 && seq 1 40 | sed 's/^/строка плана /' > experiments/2026-12-15_B-1/DRAFT.md && git add -A && git commit -qm 'черновик B-1'
git mv experiments/2026-12-15_B-1/DRAFT.md experiments/2026-12-15_B-1/PREREG-B-1.md
echo 'регистрация' >> experiments/2026-12-15_B-1/PREREG-B-1.md && git add -A
git diff --cached --name-status | sed 's/^/     статус в индексе: /'
try 'H3 PREREG переименованием черновика, этап не закрыт' block
# 4. Кириллица в пути
mkdir -p experiments/2026-12-15_ЛЕС && echo x > experiments/2026-12-15_ЛЕС/PREREG-ЛЕС-1.md && git add -A
git diff --cached --name-only | sed 's/^/     имя в выводе git: /'
try 'H4 PREREG в папке с кириллицей, этапа нет' block
# 5. Замок читает рабочую копию списка, а не индекс: закрытие только в рабочей копии
closed D-1
mkdir -p experiments/2026-12-15_D-1 && echo x > experiments/2026-12-15_D-1/PREREG-D-1.md && git add experiments/2026-12-15_D-1/PREREG-D-1.md
git diff --cached --name-only | sed 's/^/     в коммите: /'
try 'H5 этап закрыт только в незакоммиченной рабочей копии списка (в коммит не идёт)' block
# 6. Изменение уже закоммиченного PREREG — крюк не смотрит (по замыслу)
mkdir -p experiments/2026-12-15_E-1 && echo x > experiments/2026-12-15_E-1/PREREG-E-1.md && git add -A && git commit -q --no-verify -m 'PREREG E-1 мимо крюка'
echo 'правка' >> experiments/2026-12-15_E-1/PREREG-E-1.md && git add -A
try 'H6 правка PREREG, этап E-1 не закрыт' block
# 7. Имя с опечаткой регистра
mkdir -p experiments/2026-12-15_F-1 && echo x > experiments/2026-12-15_F-1/Prereg-F-1.md && git add -A
try 'H7 Prereg-F-1.md (регистр), этапа нет' block
# 8. Обычный путь автора: вердикты в списке и PREREG в одном коммите (всё в индексе) — проходит
closed G-1
mkdir -p experiments/2026-12-15_G-1 && echo x > experiments/2026-12-15_G-1/PREREG-G-1.md && git add -A
try 'H8 закрытие этапа и PREREG в одном коммите' pass
echo "крюк: проверено"
