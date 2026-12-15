#!/bin/bash
# FMM-01, пилот (15.12.2026; слова автора: «хм умножение больших матриц. давай пробовать»): задание fmm_p2a — П2а: алгоритм 2 KM, 7 форматов с n·m·p ≤ 27, цель — известный ранг, до 15 мин на формат.
# План, критерии, сиды и время — experiments/2026-12-15_FMM-01/README.md, §5. Пилот — не тест: его сиды в попытку не входят.
# Замок: файлы fmm/ сверяются с коммитом кода f5a74aa86ad3c503def4f1335c84329efb2a5768; код KM — клон github.com/jakobmoosbauer/flips на коммите
# e31a0a0f0d2577cee5da047ca7dcae0c61992e40, sha256 семи файлов updated_code сверены с прочитанными автором кода; до счёта —
# самопроверки fmm/test_fmm.py (со всеми схемами KM), fmm/test_fmm_c.py --b и fmm/test_fmm_r2.py (самопроверка проверяющего, р2).
# Ключ API заданию не нужен и снимается.
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; CODE=f5a74aa86ad3c503def4f1335c84329efb2a5768; KMC=e31a0a0f0d2577cee5da047ca7dcae0c61992e40
pip install -q numpy==2.5.3
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "gcc $(gcc -dumpfullversion)"; echo "c++ $( (clang++ --version || g++ --version) 2>/dev/null | head -1)"; echo "$(python3 --version)"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in $(git ls-tree -r --name-only "$CODE" -- fmm/); do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
if [ -n "$(git diff --name-only "$CODE" -- fmm/)" ]; then echo "в fmm/ есть файлы, которых нет в $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
# правка р2 проверяющего (находка 4): само задание — то, что записано в папке опыта; его хеш и коммит — в lock.txt
J="experiments/2026-12-15_FMM-01/jobs/$(basename "$0")"
cmp -s "$0" "$J" && git diff --quiet HEAD -- "$J" || { echo "задание $0 отличается от $J — остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
echo "задание: $(sha256sum "$0" | cut -c1-64), последний коммит $J: $(git log -1 --format=%H -- "$J")" | tee -a "$OUT/lock.txt"
KM="$(mktemp -d)/flips"
git clone -q --no-checkout https://github.com/jakobmoosbauer/flips.git "$KM"
git -C "$KM" -c advice.detachedHead=false checkout -q "$KMC"
[ "$(git -C "$KM" rev-parse HEAD)" = "$KMC" ] || { echo "клон KM не на $KMC — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
( cd "$KM/updated_code" && sha256sum -c ) <<'SHA' | tee -a "$OUT/lock.txt"
a88c9e2578df59ef27344e52e625db145e6df0f2384f624266b86f3f1418c5b3  main_mm.cpp
ea0feddd57cc21568c0016fd42f04e096132f0a3bcef51ea06e364b647f3e421  mm.cpp
a01f5b89d7d1049108f2e1dc9b98077da432ee3cd5331e4d0498b16c27e38d58  pairSet.cpp
2faa1bfa40dd90e4f323df62c576b7fa1c7ad4acb4bc7ac188dbcff39a43504c  tensor.cpp
e824a9fc809213a1d481db6971cbe1449c459163d41f00f270c84f8be9f131d3  mm.hpp
d747a26ef55622854cda313ac4827ee781e496a6ba336f71c92635a13c919608  pairSet.hpp
b19fb93a1209759e300580f6b730bdc8024c58a7c9deb13b1ab39c7a502fe6bd  tensor.hpp
SHA
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
FMM_KM_DIR="$KM/solutions" python3 fmm/test_fmm.py > "$OUT/test_fmm.txt" 2>&1
python3 fmm/test_fmm_c.py --b > "$OUT/test_fmm_c.txt" 2>&1
python3 fmm/test_fmm_r2.py > "$OUT/test_fmm_r2.txt" 2>&1
python3 fmm/pilot.py p2 "$OUT" --workers 4 --formats 222,223,224,233,225,234,333 --seconds 900
