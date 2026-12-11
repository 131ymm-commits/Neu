#!/bin/bash
# ТЕНЗОР-01, проба приёмки (пилот до PREREG; слова автора 10.12.2026 — experiments/2026-12-10_TENSOR-01/README.md).
# Ставит elan и Lean, берёт mathlib тега v4.36.0 (тег, toolchain и lake-manifest пишутся в вывод),
# собирает приёмщик клеток (четыре варианта ModuleOf — по очереди до первого собравшегося),
# прогоняет api_check.lean и все клетки: probe/*.lean (контроли с известным вердиктом) и cells/*/*.lean.
# Процессор раннера, без ключей. Ожидаемые вердикты — experiments/2026-12-10_TENSOR-01/PROBE.md (закоммичен до прогона).
# Попытка 3: свёртка проекций конструктора, вид каждой опоры, область по опорам-теоремам; контроль C3c;
# внешние клетки из FormalBook (глава 1, коммит 7df264a, Apache 2.0) — код книги в репозиторий не копируется.
# Попытка 4: поле ProjectionFunctionInfo.numParams (в попытке 3 — nparams по памяти, приёмщик не собрался);
# вывод прошлой попытки удаляется в начале, чтобы упавший прогон не оставлял прежние results.json и summary.txt.
# Попытка 5: внешняя клетка берёт из главы только преамбулу и свою секцию (в главе под mathlib v4.36.0
# две ошибки вне пяти доказательств — попытка 4); Data.Nat.PrimeFin → теория чисел.
# Попытка 6 (пилот строк блока 1, до PREREG): семь новых строк в Tensor/Rows.lean и rows.json; по контролю на строку —
# вывод формулировки из теоремы mathlib (ожидается forbidden; forbidden_missing проверяет имена списка); таблица модулей уточнена.
# Попытка 7: строка Vandermonde — Finset.HasAntidiagonal.antidiagonal (в попытке 6 полное имя Finset.antidiagonal
# вело к антидиагонали IsPWO, строки не собрались; ERRORS № 383); поиск замыкающих лемм (#find, exact?) — search/find_rows.lean.
# Попытка 8: список Sqrt2 дополнен леммами norm_num (найдены поиском попытки 7) и контроль R_Sqrt2_normnum; контроли
# слепых пятен приёмщика C9–C12; мутанты удаления (К1, mutants.py) на принятых клетках пилота; поиск, раунд 2.
set -u
OUT="$(realpath "$1")"
ROOT="$(pwd)"
EXP="$ROOT/experiments/2026-12-10_TENSOR-01"
W=/tmp/tensor_lean
T0=$(date +%s)
mkdir -p "$OUT"
# прежний вывод — прочь (кроме log.txt: его пишет workflow); упавший прогон не должен оставлять старые итоги (попытка 3)
find "$OUT" -mindepth 1 -maxdepth 1 ! -name log.txt -exec rm -rf {} +
{ echo "start_utc=$(date -u +%FT%TZ)"; echo "nproc=$(nproc)"; free -g | head -2; df -h / | tail -1; } > "$OUT/machine.txt" 2>&1

stage() { echo "== $1 ($(( $(date +%s) - T0 )) с)"; }

stage "elan"
curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -o /tmp/elan-init.sh
bash /tmp/elan-init.sh -y --default-toolchain none > "$OUT/elan.log" 2>&1 || { echo "elan не встал"; tail -n 50 "$OUT/elan.log"; exit 1; }
export PATH="$HOME/.elan/bin:$PATH"

stage "тег mathlib"
# тег закреплён по попытке 1 (последний vX.Y.Z на 10.12.2026): попытки пробы сравнимы между собой
TAG=v4.36.0
[ -n "$TAG" ] || { echo "тег mathlib не найден"; exit 1; }
rm -rf "$W"; cp -r "$EXP/lean" "$W"
sed -i "s/__MATHLIB_TAG__/$TAG/" "$W/lakefile.toml"
curl -sSfL "https://raw.githubusercontent.com/leanprover-community/mathlib4/$TAG/lean-toolchain" -o "$W/lean-toolchain" || { echo "нет lean-toolchain для $TAG"; exit 1; }
{ echo "mathlib_tag=$TAG"; echo "lean_toolchain=$(cat "$W/lean-toolchain")"; } | tee "$OUT/versions.txt"
cd "$W"

stage "lake update"
lake update > /tmp/lake_update.log 2>&1; rc=$?
tail -n 120 /tmp/lake_update.log > "$OUT/lake_update.log"
echo "lake update rc=$rc"
[ "$rc" = 0 ] || { tail -n 40 /tmp/lake_update.log; exit 1; }

stage "кеш mathlib"
lake exe cache get > /tmp/cache.log 2>&1; rc=$?
tail -n 60 /tmp/cache.log > "$OUT/cache_get.log"
echo "cache get rc=$rc"
[ "$rc" = 0 ] || { tail -n 40 /tmp/cache.log; exit 1; }
cp lake-manifest.json lean-toolchain lakefile.toml "$OUT/"
lean --version | tee -a "$OUT/versions.txt"

stage "сборка приёмщика"
VARIANT=none
for v in A B C D; do
  cp "variants/ModuleOf_$v.lean" Tensor/ModuleOf.lean
  lake build Tensor > "$OUT/build_$v.log" 2>&1; rc=$?
  echo "вариант ModuleOf $v: rc=$rc"
  if [ "$rc" = 0 ]; then VARIANT=$v; break; fi
  grep -E "error" "$OUT/build_$v.log" | head -n 20
done
echo "module_variant=$VARIANT" | tee -a "$OUT/versions.txt"
[ "$VARIANT" != none ] || { echo "приёмщик не собрался ни в одном варианте"; tail -n 60 "$OUT/build_D.log"; exit 1; }

stage "api_check"
timeout 900 lake env lean api_check.lean > "$OUT/api_check.txt" 2>&1
echo "api_check rc=$? ошибок: $(grep -c ': error' "$OUT/api_check.txt")"

stage "внешние клетки FormalBook"
FB_COMMIT=7df264a4d5e57f9036acdf85f7a2702b3ad82a06
rm -rf /tmp/formalbook
if git clone -q --depth 1 https://github.com/mo271/FormalBook /tmp/formalbook && git -C /tmp/formalbook fetch -q --depth 1 origin "$FB_COMMIT" && git -C /tmp/formalbook checkout -q FETCH_HEAD; then
  echo "formalbook=$(git -C /tmp/formalbook rev-parse HEAD)" | tee -a "$OUT/versions.txt"
  python3 "$EXP/formalbook_cells.py" /tmp/formalbook/FormalBook/Chapter_01.lean "$W/external" "$FB_COMMIT"
else
  echo "FormalBook не скачан: внешних клеток нет"
fi

stage "клетки"
python3 "$EXP/run_cells.py" --proj "$W" --rows "$W/rows.json" --out "$OUT/results.json" probe/*.lean cells/*/*.lean $(ls external/*.lean 2>/dev/null) | tee "$OUT/summary.txt"

stage "мутанты удаления (К1)"
rm -rf mutants
python3 "$EXP/mutants.py" make --results "$OUT/results.json" --proj "$W" --out mutants
cp mutants/manifest.json "$OUT/mutants_manifest.json"
if ls mutants/*.lean >/dev/null 2>&1; then
  python3 "$EXP/run_cells.py" --proj "$W" --rows "$W/rows.json" --out "$OUT/mutants_results.json" mutants/*.lean | tee "$OUT/mutants_summary.txt"
  python3 "$EXP/mutants.py" classify --manifest mutants/manifest.json --results "$OUT/mutants_results.json" --out "$OUT/k1.json"
fi

stage "поиск замыкающих лемм, раунд 2"
timeout 1500 lake env lean search/find_rows2.lean > "$OUT/search2.txt" 2>&1
echo "search2 rc=$? строк вывода: $(wc -l < "$OUT/search2.txt")"

stage "конец"
df -h / | tail -1 >> "$OUT/machine.txt"
echo "{\"total_s\": $(( $(date +%s) - T0 )), \"mathlib_tag\": \"$TAG\", \"module_variant\": \"$VARIANT\"}" > "$OUT/timing.json"
cat "$OUT/timing.json"
