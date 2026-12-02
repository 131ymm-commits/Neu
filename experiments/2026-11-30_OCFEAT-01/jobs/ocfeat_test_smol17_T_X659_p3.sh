#!/bin/bash
# OCFEAT-01 «ОЦЕНЩИК-ПРИЗНАК-СДВИГА»: тест, HuggingFaceTB/SmolLM2-1.7B-Instruct@31b70e2e869a7173562077fd711b654946d38674, среда T_X659_p3 (фаза testF, m = 40), 1100 свежих задач; прибор — как test7 DISTILL-05.
# Файл создан make_jobs_f.py (процессор раннера, без ключей). Шаблон лежит в jobs/; запуск — копией в gha_par/ отдельным коммитом; первый шаг
# сверяет копию с шаблоном. Пишет только в $OUT (PREPROMPT ред. 4, §1); шаги с каналом — bash -o pipefail (ERRORS № 285).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_OCFEAT-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs/$(basename "$0")"
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_PROGRESS_BARS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
step "сверка хешей" bash -o pipefail -c "python3 $E/prereg_hashes_f.py --verify | tee '$OUT/hashes.log'"
python3 -m pip install -q --index-url https://download.pytorch.org/whl/cpu torch==2.11.0
python3 -m pip install -q transformers==5.20.2 numpy==2.5.3
python3 -c "import torch, transformers, numpy, platform; print('версии: python', platform.python_version(), 'torch', torch.__version__, 'transformers', transformers.__version__, 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'
  echo "sha256 кода: $(sha256sum $E/ocfeat_extract.py experiments/2026-11-17_OCDIV-02/ocdiv2_extract.py | cut -c1-16 | tr '\n' ' ')"
} | tee "$OUT/machine.txt"
step "извлечение" bash -o pipefail -c "python3 $E/ocfeat_extract.py --model HuggingFaceTB/SmolLM2-1.7B-Instruct --revision 31b70e2e869a7173562077fd711b654946d38674 --envs T_X659_p3 --out '$OUT' --bs 16 | tee '$OUT/extract.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
