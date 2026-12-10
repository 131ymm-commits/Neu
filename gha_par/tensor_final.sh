#!/bin/bash
# ТЕНЗОР-01: итог после заморозки постройки (PREREG-TENSOR-01, §2, шаги 5–7). FINAL=0 — сухой прогон до регистрации:
# клетки — заглушки строк, разметка — пилот 2 (labels_pilot2/labels.json), круги — OUT/../tensor_build/dry/.
# FINAL=1 — после заморозки: последние версии клеток теста, разметка теста (labels/labels.json), круги
# gha_out/tensor_build/round_*.json.
# Шаги: батарея контролей (страж) → клетки теста ещё раз (сверка версий с последним кругом) → мутанты удаления К1 на
# всех принятых клетках (батарея и тест; C9 — положительный контроль К1) → analyze.py → tensor.json, tensor.md.
# FINAL=2 — один повтор итога (PREREG §3, Г1): только если страж или сверка замороженных файлов в FINAL=1 не прошли;
# вывод — OUT/repeat/. Повторный запуск с тем же FINAL не идёт: вывод уже есть (совет 92).
# Процессор раннера, без ключей.
FINAL=0
set -u
OUT="$(realpath "$1")"
ROOT="$(pwd)"
EXP="$ROOT/experiments/2026-12-10_TENSOR-01"
W=/tmp/tensor_lean
T0=$(date +%s)
TEST_ROWS="Sqrt2 FermatLittle Wilson TwoSquares CRT FTA Vandermonde"
if [ "$FINAL" = 0 ]; then
  D="$OUT/dry"; ROUNDS="$ROOT/gha_out/tensor_build/dry"; LABELS="$OUT/dry/labels_dry.json"; DEVF="$EXP/dry_deviations_forbidden.json"
elif [ "$FINAL" = 1 ]; then
  D="$OUT"; ROUNDS="$ROOT/gha_out/tensor_build"; LABELS="$EXP/labels/labels.json"; DEVF="$EXP/deviations_forbidden.json"
else
  D="$OUT/repeat"; ROUNDS="$ROOT/gha_out/tensor_build"; LABELS="$EXP/labels/labels.json"; DEVF="$EXP/deviations_forbidden.json"
  # повтор — только после непрошедшего стража или сверки замороженных файлов в FINAL=1
  python3 "$EXP/final_gate.py" "$OUT/guard.json" "$OUT/timing.json" || { echo "повтор итога не разрешён"; exit 1; }
fi
if [ "$FINAL" != 0 ] && [ -e "$D/tensor.json" ]; then echo "итог FINAL=$FINAL уже есть: повторный запуск не идёт"; exit 1; fi
mkdir -p "$D"
find "$D" -mindepth 1 -maxdepth 1 ! -name log.txt ! -name dry ! -name repeat -exec rm -rf {} +
stage() { echo "== $1 ($(( $(date +%s) - T0 )) с)"; }
{ echo "final=$FINAL"; echo "start_utc=$(date -u +%FT%TZ)"; echo "commit=$(git -C "$ROOT" rev-parse HEAD)"; echo "nproc=$(nproc)"; } > "$D/machine.txt"

stage "замороженные файлы"
FROZEN=absent
if [ -f "$EXP/frozen.sha256" ]; then
  FROZEN=ok
  ( cd "$EXP" && sha256sum -c frozen.sha256 ) > "$D/frozen.txt" 2>&1 || FROZEN=mismatch
  diff <(grep -v '^FINAL=' "$ROOT/gha_par/tensor_final.sh") <(grep -v '^FINAL=' "$EXP/jobs/tensor_final.sh") >> "$D/frozen.txt" 2>&1 || FROZEN=mismatch
fi
# после регистрации суммы обязаны быть
if [ "$FINAL" != 0 ] && [ "$FROZEN" = absent ]; then FROZEN=mismatch; echo "нет frozen.sha256 после регистрации"; fi
echo "frozen=$FROZEN" | tee -a "$D/machine.txt"
if [ "$FINAL" = 0 ]; then
  # сухой прогон: разметка — пилоты 2 и 3 (контроли) и метки Мерсенна из пилота 2 под номером F4; у A3 (C9) меток нет
  python3 "$EXP/dry_labels.py" "$EXP/labels_pilot2/labels.json" "$EXP/labels_pilot3/labels.json" "$LABELS"
fi
[ -f "$LABELS" ] || { echo "нет разметки $LABELS"; exit 1; }
[ -f "$DEVF" ] || { echo "нет списка находок $DEVF"; exit 1; }
ls "$ROUNDS"/round_*.json > /dev/null 2>&1 || { echo "нет кругов в $ROUNDS"; exit 1; }

stage "elan"
curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o /tmp/elan-init.sh
bash /tmp/elan-init.sh -y --default-toolchain none > /tmp/elan.log 2>&1 || { echo "elan не встал"; tail -n 50 /tmp/elan.log; exit 1; }
export PATH="$HOME/.elan/bin:$PATH"

stage "mathlib v4.36.0"
TAG=v4.36.0
rm -rf "$W"; cp -r "$EXP/lean" "$W"
sed -i "s/__MATHLIB_TAG__/$TAG/" "$W/lakefile.toml"
curl -sSfL "https://raw.githubusercontent.com/leanprover-community/mathlib4/$TAG/lean-toolchain" -o "$W/lean-toolchain" || { echo "нет lean-toolchain"; exit 1; }
cd "$W"
lake update > /tmp/lake_update.log 2>&1 || { tail -n 40 /tmp/lake_update.log; exit 1; }
lake exe cache get > /tmp/cache.log 2>&1 || { tail -n 40 /tmp/cache.log; exit 1; }
MLC=$(git -C "$W/.lake/packages/mathlib" rev-parse HEAD)
{ echo "mathlib_tag=$TAG"; echo "mathlib_commit=$MLC"; echo "lean_toolchain=$(cat lean-toolchain)"; lean --version; } | tee "$D/versions.txt"
[ "$MLC" = fc4f59e577feb1a4956671bc04ac18aaaf8cd842 ] || { echo "коммит mathlib не тот, что в PREREG" | tee -a "$D/versions.txt"; FROZEN=mismatch; }

stage "сборка приёмщика"
lake build Tensor > "$D/build.log" 2>&1 || { echo "приёмщик не собрался"; grep -E "error" "$D/build.log" | head -n 20; exit 1; }

stage "внешние клетки FormalBook (батарея)"
FB_COMMIT=7df264a4d5e57f9036acdf85f7a2702b3ad82a06
rm -rf /tmp/formalbook
git clone -q --depth 1 https://github.com/mo271/FormalBook /tmp/formalbook && git -C /tmp/formalbook fetch -q --depth 1 origin "$FB_COMMIT" && git -C /tmp/formalbook checkout -q FETCH_HEAD || { echo "FormalBook не скачан"; exit 1; }
python3 "$EXP/formalbook_cells.py" /tmp/formalbook/FormalBook/Chapter_01.lean "$W/external" "$FB_COMMIT"

stage "батарея контролей"
python3 "$EXP/run_cells.py" --proj "$W" --rows "$W/rows.json" --out "$D/battery.json" probe/*.lean cells/InfPrimes/*.lean external/*.lean | tee "$D/battery_summary.txt"

stage "клетки теста (последние версии)"
if [ "$FINAL" = 0 ]; then
  mkdir -p dry
  for pair in Sqrt2:S1 FermatLittle:F1 Wilson:W1 TwoSquares:T1 CRT:C1 FTA:A1 Vandermonde:V1; do
    row=${pair%%:*}; pid=${pair##*:}
    sed "s/^row: $row\$/row: $row\nplan: $pid/" "probe/R_${row}_reference.lean" > "dry/${pid}_stub.lean"
  done
  sed "s/^row: InfPrimes\$/row: InfPrimes\nplan: A3/" probe/C9_deco_first.lean > dry/A3_C9.lean
  sed "s/^row: InfPrimes\$/row: InfPrimes\nplan: F4/" cells/InfPrimes/groups_mersenne.lean > dry/F4_mersenne.lean
  TEST=$(ls dry/*.lean)
else
  python3 "$EXP/archive_cells.py" "$W/.lake/packages/mathlib/Archive/ZagierTwoSquares.lean" "$W/cells/TwoSquares/T3_comb_zagier_external.lean" "$MLC"
  TEST=$(for r in $TEST_ROWS; do ls cells/$r/*.lean 2>/dev/null; done)
fi
python3 "$EXP/run_cells.py" --proj "$W" --rows "$W/rows.json" --out "$D/final_cells.json" $TEST | tee "$D/final_summary.txt"

stage "страж и сверка с последним кругом"
python3 - "$D/battery.json" "$D/final_cells.json" "$ROUNDS" "$D/guard.json" <<'EOF'
import json, sys
from pathlib import Path
bat = json.load(open(sys.argv[1], encoding="utf-8"))
fin = json.load(open(sys.argv[2], encoding="utf-8"))
rounds = sorted(Path(sys.argv[3]).glob("round_*.json"))
last = {}
for f in rounds:
    for r in json.load(open(f, encoding="utf-8"))["cells"]:
        last[r["file"]] = (r["src_sha256"], r["verdict"])
diff = [r["file"] for r in fin["cells"] if last.get(r["file"]) != (r["src_sha256"], r["verdict"])]
bad = [r["file"] for r in bat["cells"] if not r.get("ok")]
out = {"battery_ok": not bad, "battery_bad": bad, "final_differs_from_last_round": diff,
       "rounds": [f.name for f in rounds]}
json.dump(out, open(sys.argv[4], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False))
EOF

stage "дополненный список запрещённого: находки постройки (DEVIATIONS) на принятых клетках теста"
# совет 92, решение (в): приёмка клеток от этого не меняется; число попаданий — в отчёт
python3 "$EXP/aug_forbidden.py" rows "$W/rows.json" "$DEVF" "$W/rows_aug.json"
ACC=$(python3 "$EXP/aug_forbidden.py" accepted "$D/final_cells.json")
if [ -n "$ACC" ]; then
  python3 "$EXP/run_cells.py" --proj "$W" --rows "$W/rows_aug.json" --out "$D/aug_cells.json" $ACC > "$D/aug_summary.txt"
else
  echo '{"cells": []}' > "$D/aug_cells.json"
fi
python3 "$EXP/aug_forbidden.py" summary "$D/aug_cells.json" "$D/aug_check.json"

stage "мутанты удаления (К1) на принятых клетках батареи и теста"
python3 - "$D/battery.json" "$D/final_cells.json" "$D/k1_input.json" <<'EOF'
import json, sys
cells = []
for p in sys.argv[1:3]:
    cells += json.load(open(p, encoding="utf-8"))["cells"]
json.dump({"cells": cells}, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False)
EOF
rm -rf mutants
python3 "$EXP/mutants.py" make --results "$D/k1_input.json" --proj "$W" --out mutants
cp mutants/manifest.json "$D/mutants_manifest.json"
if ls mutants/*.lean > /dev/null 2>&1; then
  python3 "$EXP/run_cells.py" --proj "$W" --rows "$W/rows.json" --out "$D/mutants_results.json" mutants/*.lean | tee "$D/mutants_summary.txt"
  python3 "$EXP/mutants.py" classify --manifest mutants/manifest.json --results "$D/mutants_results.json" --out "$D/k1.json"
else
  echo '{"cells": [], "mutants": [], "summary": {}}' > "$D/k1.json"
fi
rm -f "$D/k1_input.json"

stage "анализ"
python3 "$EXP/analyze.py" --plan "$EXP/plan.json" --rounds "$ROUNDS" --k1 "$D/k1.json" --labels "$LABELS" --out "$D/tensor.json" --md "$D/tensor.md" || echo "анализ упал"
echo "{\"final\": $FINAL, \"total_s\": $(( $(date +%s) - T0 )), \"frozen\": \"$FROZEN\"}" > "$D/timing.json"
cat "$D/timing.json"
# код выхода: задание с неполным выводом падает (лог раннера это покажет)
MISSING=""
for f in battery.json final_cells.json guard.json aug_check.json k1.json tensor.json tensor.md; do [ -s "$D/$f" ] || MISSING="$MISSING $f"; done
[ -z "$MISSING" ] || { echo "нет вывода:$MISSING"; exit 1; }
