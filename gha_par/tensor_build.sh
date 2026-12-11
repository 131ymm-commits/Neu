#!/bin/bash
ROUND=1
# ТЕНЗОР-01: сборка клеток теста по кругам (PREREG-TENSOR-01, §2). Круг = новый номер ROUND в первой строке после
# «#!» и пуш; больше в файле ничего не меняется (сверка с замороженной копией jobs/tensor_build.sh — ниже).
# ROUND=0 — сухой прогон до регистрации: батарея контролей и заглушки строк (контроли R_* с номерами плана),
# вывод в OUT/dry/. Круги ≥ 1 — после регистрации: клетки теста cells/<строка>/*.lean семи строк теста и внешняя
# клетка T3 (Archive mathlib, извлекается здесь же). Мутантов удаления и разметки здесь нет: они скрыты от строителя
# до заморозки и идут в задании tensor_final.sh.
# Батарея контролей (probe/*.lean, cells/InfPrimes/*.lean, внешние клетки FormalBook) идёт каждый круг: если хоть
# один контроль дал не тот вердикт или замороженный файл изменился, круг не засчитывается (void_round_NN.json).
# Процессор раннера, без ключей. Приёмщик, строки, списки запрещённого — замороженные файлы (frozen.sha256).
set -u
OUT="$(realpath "$1")"
ROOT="$(pwd)"
EXP="$ROOT/experiments/2026-12-10_TENSOR-01"
W=/tmp/tensor_lean
T0=$(date +%s)
R=$(printf "%02d" "$ROUND")
TEST_ROWS="Sqrt2 FermatLittle Wilson TwoSquares CRT FTA Vandermonde"
if [ "$ROUND" = 0 ]; then D="$OUT/dry"; else D="$OUT"; fi
mkdir -p "$D"
# номер круга не повторяется (PREREG §2.4): круг ≥ 1 с уже записанным номером не идёт, прежний вывод не затирается;
# сухой прогон (ROUND=0) можно повторять. Сбой раннера до конца круга — следующий номер.
if [ "$ROUND" != 0 ] && { [ -e "$D/round_$R.json" ] || [ -e "$D/void_round_$R.json" ]; }; then
  echo "круг $R уже был: номер не повторяется"; exit 1
fi
rm -rf "$D"/*_"$R".json "$D"/*_"$R".txt "$D"/*_"$R".log "$D/src_$R"
stage() { echo "== $1 ($(( $(date +%s) - T0 )) с)"; }
{ echo "round=$R"; echo "start_utc=$(date -u +%FT%TZ)"; echo "commit=$(git -C "$ROOT" rev-parse HEAD)"; echo "nproc=$(nproc)"; } > "$D/machine_$R.txt"

stage "замороженные файлы"
FROZEN=absent
if [ -f "$EXP/frozen.sha256" ]; then
  FROZEN=ok
  ( cd "$EXP" && sha256sum -c frozen.sha256 ) > "$D/frozen_$R.txt" 2>&1 || FROZEN=mismatch
  # задание круга отличается от замороженного jobs/tensor_build.sh только строкой ROUND
  diff <(grep -v '^ROUND=' "$ROOT/gha_par/tensor_build.sh") <(grep -v '^ROUND=' "$EXP/jobs/tensor_build.sh") >> "$D/frozen_$R.txt" 2>&1 || FROZEN=mismatch
fi
# после регистрации суммы обязаны быть: без них круг не засчитывается
if [ "$ROUND" != 0 ] && [ "$FROZEN" = absent ]; then FROZEN=mismatch; echo "нет frozen.sha256 после регистрации"; fi
echo "frozen=$FROZEN" | tee -a "$D/machine_$R.txt"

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
{ echo "mathlib_tag=$TAG"; echo "mathlib_commit=$MLC"; echo "lean_toolchain=$(cat lean-toolchain)"; lean --version; } | tee "$D/versions_$R.txt"
if [ "$MLC" != fc4f59e577feb1a4956671bc04ac18aaaf8cd842 ]; then
  echo "коммит mathlib не тот, что в PREREG: круг не засчитывается" | tee -a "$D/versions_$R.txt"; FROZEN=mismatch
fi

stage "сборка приёмщика"
lake build Tensor > "$D/build_$R.log" 2>&1 || { echo "приёмщик не собрался"; grep -E "error" "$D/build_$R.log" | head -n 20; exit 1; }

stage "внешние клетки FormalBook (батарея)"
FB_COMMIT=7df264a4d5e57f9036acdf85f7a2702b3ad82a06
rm -rf /tmp/formalbook
git clone -q --depth 1 https://github.com/mo271/FormalBook /tmp/formalbook && git -C /tmp/formalbook fetch -q --depth 1 origin "$FB_COMMIT" && git -C /tmp/formalbook checkout -q FETCH_HEAD || { echo "FormalBook не скачан"; exit 1; }
python3 "$EXP/formalbook_cells.py" /tmp/formalbook/FormalBook/Chapter_01.lean "$W/external" "$FB_COMMIT"

stage "батарея контролей"
python3 "$EXP/run_cells.py" --proj "$W" --rows "$W/rows.json" --out "$D/battery_$R.json" probe/*.lean cells/InfPrimes/*.lean external/*.lean | tee "$D/battery_summary_$R.txt"
GUARD=$(python3 - "$D/battery_$R.json" "$D/guard_$R.json" <<'EOF'
import json, sys
b = json.load(open(sys.argv[1], encoding="utf-8"))
bad = [r["file"] for r in b["cells"] if not r.get("ok")]
json.dump({"ok": not bad, "bad": bad, "n": len(b["cells"])}, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
print("ok" if not bad else "bad")
EOF
)
echo "страж: $GUARD"

stage "клетки"
if [ "$ROUND" = 0 ]; then
  # сухой прогон: заглушки строк — контроли R_*_reference с номером плана в заголовке (вердикт forbidden)
  mkdir -p dry
  for pair in Sqrt2:S1 FermatLittle:F1 Wilson:W1 TwoSquares:T1 CRT:C1 FTA:A1 Vandermonde:V1; do
    row=${pair%%:*}; pid=${pair##*:}
    sed "s/^row: $row\$/row: $row\nplan: $pid/" "probe/R_${row}_reference.lean" > "dry/${pid}_stub.lean"
  done
  # совет 92: две настоящие принятые клетки пилотной строки под номерами плана — путь мер S при n > 0 в сухом прогоне
  # итога: C9 (украшение topology) как A3, groups_mersenne как F4 (столбцы плана совпадают с их заголовками)
  sed "s/^row: InfPrimes\$/row: InfPrimes\nplan: A3/" probe/C9_deco_first.lean > dry/A3_C9.lean
  sed "s/^row: InfPrimes\$/row: InfPrimes\nplan: F4/" cells/InfPrimes/groups_mersenne.lean > dry/F4_mersenne.lean
  # извлечение T3 проверяется, но клетка не компилируется: её вердикт до регистрации не смотрим
  python3 "$EXP/archive_cells.py" "$W/.lake/packages/mathlib/Archive/ZagierTwoSquares.lean" /tmp/T3_dry.lean "$MLC" && grep -c "" /tmp/T3_dry.lean
  TEST=$(ls dry/*.lean)
else
  python3 "$EXP/archive_cells.py" "$W/.lake/packages/mathlib/Archive/ZagierTwoSquares.lean" "$W/cells/TwoSquares/T3_comb_zagier_external.lean" "$MLC"
  TEST=$(for r in $TEST_ROWS; do ls cells/$r/*.lean 2>/dev/null; done)
fi
python3 "$EXP/run_cells.py" --proj "$W" --rows "$W/rows.json" --out "$D/cells_$R.json" $TEST | tee "$D/summary_$R.txt"
for f in $TEST; do mkdir -p "$D/src_$R/$(dirname "$f")"; cp "$f" "$D/src_$R/$f"; done
[ -f "$D/cells_$R.json" ] || { echo "приёмщик не дал вывода клеток круга $R"; exit 1; }
if [ "$GUARD" = ok ] && [ "$FROZEN" != mismatch ]; then
  mv "$D/cells_$R.json" "$D/round_$R.json"; echo "круг $R засчитан"
else
  mv "$D/cells_$R.json" "$D/void_round_$R.json"; echo "круг $R НЕ засчитан: страж=$GUARD, замороженные файлы=$FROZEN"
fi

stage "конец"
echo "{\"round\": $ROUND, \"total_s\": $(( $(date +%s) - T0 )), \"guard\": \"$GUARD\", \"frozen\": \"$FROZEN\"}" > "$D/timing_$R.json"
cat "$D/timing_$R.json"
