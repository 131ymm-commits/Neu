#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCFEAT-01: шаблоны заданий GitHub Actions (процессор раннера, без ключей). Шаблоны лежат в jobs/ (они в хешах регистрации); в gha_par/ их
копируют только при запуске, отдельным коммитом в ходе по уведомлению; первый шаг каждого задания сверяет копию с шаблоном (cmp).
Стандарт — PREPROMPT ред. 4, §1: OUT через realpath; версии пакетов с == и их печать; machine.txt (GITHUB_SHA, GITHUB_RUN_ID, модель
процессора, число ядер — grep -c ^processor /proc/cpuinfo, sha256 входов); коды выхода шагов — steps.txt; шаги с каналом — bash -o pipefail
(ERRORS № 285); сверка sha256 замороженных файлов до счёта — prereg_hashes_f.py --verify (в заданиях после регистрации).
  python3 make_jobs_f.py test --m 24|40 --dir DIR   — 7·m заданий извлечения ocfeat_test_<голова>_T_X<X>_p3 (прибор test7 DISTILL-05: те же
                                                       версии пакетов, жадный вывод, 1100 задач), 3 повтора ocfeat_rep_… (головы и среды —
                                                       случайно, зерно SEED_REP) и задание анализа ocfeat_sum_test (один раз, после всех)
  python3 make_jobs_f.py dry --dir DIR              — сухой прогон ocfeat_dry2 (до регистрации, после правок совета 85): режим test целиком
                                                       на заглушках размера теста, СТОП-случаи сборки и повторов, пересчёт r_L′, время
  python3 make_jobs_f.py check [--dir DIR]          — замок № 205: шаблоны в DIR (по умолчанию jobs/) совпадают с выводом генератора побайтно;
                                                       m берётся из шаблона анализа; ocfeat_pilot_arch.sh (часть 1) и ocfeat_dry.sh (первый
                                                       сухой прогон) уже прогнаны — вне замка (одно имя — один прогон, ERRORS № 164)
main всегда возвращает код выхода (ERRORS № 233)."""
import filecmp
import glob
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'experiments/2026-11-25_DISTILL-05'))
import ocfeat_extract as XF  # noqa: E402
import make_jobs_d5 as MJ5  # noqa: E402   DISTILL-05: KEY — короткие имена голов, ocdiv.CROWD

KEY = MJ5.KEY
CROWD = MJ5.ocdiv.CROWD
SEED_REP, REP_N = 9_970_200, XF.REP_N                   # REP_N — один источник: ocfeat_extract (сверка повторов)
B_TEST = 10_000
HAND_MADE = ('ocfeat_pilot_arch.sh', 'ocfeat_dry.sh')   # уже прогнаны, их копии в gha_par/ — в хешах: часть 1 (вручную) и первый сухой
                                                        # прогон (до совета 85) — вне замка генератора; новый сухой прогон — ocfeat_dry2

HEAD = """#!/bin/bash
# OCFEAT-01 «ОЦЕНЩИК-ПРИЗНАК-СДВИГА»: {what}
# Файл создан make_jobs_f.py (процессор раннера, без ключей). Шаблон лежит в jobs/; запуск — копией в gha_par/ отдельным коммитом; первый шаг
# сверяет копию с шаблоном. Пишет только в $OUT (PREPROMPT ред. 4, §1); шаги с каналом — bash -o pipefail (ERRORS № 285).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_OCFEAT-01
step() {{ local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }}
step "копия задания = шаблон" cmp "$0" "$E/jobs/$(basename "$0")"
"""
MACHINE = """{{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${{GITHUB_SHA:-—}}"; echo "GITHUB_RUN_ID: ${{GITHUB_RUN_ID:-—}}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'
{extra}}} | tee "$OUT/machine.txt"
"""
EXTRACT = """export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_PROGRESS_BARS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
step "сверка хешей" bash -o pipefail -c "python3 $E/prereg_hashes_f.py --verify | tee '$OUT/hashes.log'"
python3 -m pip install -q --index-url https://download.pytorch.org/whl/cpu torch==2.11.0
python3 -m pip install -q transformers==5.20.2 numpy==2.5.3
python3 -c "import torch, transformers, numpy, platform; print('версии: python', platform.python_version(), 'torch', torch.__version__, 'transformers', transformers.__version__, 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{machine}step "извлечение" bash -o pipefail -c "python3 $E/ocfeat_extract.py --model {repo} --revision {rev} --envs {env} --out '$OUT' --bs 16 | tee '$OUT/extract.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
"""
ANALYSIS_ENV = """export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
"""
PIP_ANALYSIS = """python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
CORES=$(grep -c ^processor /proc/cpuinfo)
"""
TESTS = """step "тесты на заглушках" bash -c "python3 $E/test_ocfeat.py > '$OUT/tests.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests.log' && python3 $E/test_extract_f.py > '$OUT/tests_extract.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests_extract.log'"
"""
SUM_TEST = ANALYSIS_ENV + """step "сверка хешей" bash -o pipefail -c "python3 $E/prereg_hashes_f.py --verify | tee '$OUT/hashes.log'"
""" + PIP_ANALYSIS + """{machine}step "замок № 180" bash -o pipefail -c "python3 tools/test_raw_status.py | tee '$OUT/raw_status_test.log' | tail -1"
""" + TESTS + """step "повторы детерминизма (несовпадение — СТОП до бутстрепа)" bash -o pipefail -c "python3 $E/ocfeat_extract.py repcheck '$OUT/rep.json' | tee '$OUT/rep.log'"
step "сборка" bash -o pipefail -c "python3 $E/ocfeat_extract.py merge '$WORK/test' {m} 'gha_out/ocfeat_test_*_T_X*_p3' | tee '$OUT/merge.log'"
step "анализ" bash -o pipefail -c "python3 $E/ocfeat.py test '$OUT/test.json' '$WORK/test' --work '$WORK' --boot {B} --workers $CORES | tee '$OUT/test.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
"""
DRY = ANALYSIS_ENV + PIP_ANALYSIS + """{machine}""" + TESTS + """step "сухой прогон" bash -o pipefail -c "python3 $E/dry_ocfeat.py all '$OUT/dry.json' --work '$WORK' --workers $CORES | tee '$OUT/dry.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
"""


def machine(extra_lines):
    return MACHINE.format(extra=''.join(f'  {x}\n' for x in extra_lines))


def write(dst, name, what, body):
    p = os.path.join(dst, f'{name}.sh')
    with open(p, 'w', encoding='utf-8') as fh:
        fh.write(HEAD.format(what=what) + body)
    os.chmod(p, 0o755)
    return p


def all_jobs(m):
    """(голова, среда) в порядке ocdiv.CROWD × сред фазы testF (как make_jobs_d5.all_jobs)."""
    return [(nm, e['name']) for nm in CROWD for e in XF.envs_f(m)]


def rep_jobs(m):
    """Повторы на детерминизм: REP_N случайных заданий извлечения, зерно SEED_REP (как make_jobs_d5)."""
    import numpy as np
    allj = all_jobs(m)
    return [allj[i] for i in sorted(np.random.default_rng(SEED_REP).choice(len(allj), REP_N, replace=False))]


def extract_body(nm, env):
    repo, rev = CROWD[nm].split('@')
    mac = machine(['echo "sha256 кода: $(sha256sum $E/ocfeat_extract.py experiments/2026-11-17_OCDIV-02/ocdiv2_extract.py | cut -c1-16 | tr \'\\n\' \' \')"'])
    return EXTRACT.format(machine=mac, repo=repo, rev=rev, env=env)


def gen_test(dst, m):
    os.makedirs(dst, exist_ok=True)
    out = []
    for nm, env in all_jobs(m):
        out.append(write(dst, f'ocfeat_test_{KEY[nm]}_{env}', f'тест, {CROWD[nm]}, среда {env} (фаза testF, m = {m}), 1100 свежих задач; '
                         'прибор — как test7 DISTILL-05.', extract_body(nm, env)))
    for nm, env in rep_jobs(m):
        out.append(write(dst, f'ocfeat_rep_{KEY[nm]}_{env}', f'повтор задания ocfeat_test_{KEY[nm]}_{env} на другом раннере (детерминизм, '
                         f'описательно; выбор — зерно {SEED_REP}).', extract_body(nm, env)))
    mac = machine([f'echo "заданий теста: $(ls -d gha_out/ocfeat_test_*_T_X*_p3 2>/dev/null | wc -l) из {7 * m}, повторов: $(ls -d gha_out/ocfeat_rep_* 2>/dev/null | wc -l)"',
                   'echo "sha256 ответов теста (по списку файлов): $(ls gha_out/ocfeat_test_*_T_X*_p3/answers_*.json 2>/dev/null | sort | xargs -r sha256sum | sha256sum | cut -c1-16)"',
                   'echo "sha256 кода: $(sha256sum $E/ocfeat.py $E/ocfeat_extract.py | cut -c1-16 | tr \'\\n\' \' \')"'])
    out.append(write(dst, 'ocfeat_sum_test', f'анализ теста — один раз, после всех {7 * m} заданий извлечения и {REP_N} повторов '
                     f'(PREREG-OCFEAT-01.md): сверка хешей регистрации (расхождение — СТОП), замок № 180, тесты на заглушках (0 провалов), сверка '
                     f'повторов детерминизма (несовпадение — СТОП до бутстрепа, совет 85), сборка {m} сред testF (7·m файлов, иначе СТОП), анализ П1, '
                     f'П2, П4 (B = {B_TEST}) с описательным совета 85. Сборка — в mktemp -d, в вывод не идёт.', SUM_TEST.format(machine=mac, m=m, B=B_TEST)))
    return out


def gen_dry(dst):
    os.makedirs(dst, exist_ok=True)
    mac = machine(['echo "заданий «длины» (обучение FEAT-L): $(ls -d gha_out/ocdiv2_test_*_L_X*_p3 | wc -l)"',
                   'echo "sha256 кода: $(sha256sum $E/ocfeat.py $E/ocfeat_extract.py $E/dry_ocfeat.py | cut -c1-16 | tr \'\\n\' \' \')"'])
    return [write(dst, 'ocfeat_dry2', 'второй сухой прогон режима test целиком (после правок совета 85, до регистрации; первый — ocfeat_dry): '
                  'синтетические answers_*.json размера теста (7 голов × m сред × 1100 задач); пустой вход, потеря головы, повтор среды и '
                  'несовпадение повторов детерминизма — СТОП с кодом ≠ 0; детерминизм — два запуска; время анализа при m = 24 и 40 с новым '
                  'описательным. «Длина» — настоящий архив OCDIV-02: пересчёт r_L и r_L′ тем же кодом. Рабочий каталог — mktemp -d.',
                  DRY.format(machine=mac))]


def m_of(jobs_dir):
    """m из шаблона анализа (строка сборки) или None, если шаблонов теста ещё нет."""
    p = os.path.join(jobs_dir, 'ocfeat_sum_test.sh')
    if not os.path.exists(p):
        return None
    mm = re.search(r"ocfeat_extract\.py merge '\$WORK/test' (\d+) ", open(p, encoding='utf-8').read())
    return int(mm.group(1)) if mm else -1


def check(jobs_dir):
    """Замок № 205: каждый шаблон jobs_dir (кроме HAND_MADE) совпадает с выводом генератора побайтно, и генератор не даёт шаблонов,
    которых нет в jobs_dir. Возвращает (ok, сведения)."""
    m = m_of(jobs_dir)
    with tempfile.TemporaryDirectory() as td:
        made = gen_dry(td) + (gen_test(td, m) if m and m > 0 else [])
        names = {os.path.basename(p) for p in made}
        have = {os.path.basename(p) for p in glob.glob(os.path.join(jobs_dir, '*.sh'))} - set(HAND_MADE)    # шаблоны теста без шаблона
                                                                                                        # анализа — «лишние» в каталоге
        diff = sorted(n for n in names & have if not filecmp.cmp(os.path.join(td, n), os.path.join(jobs_dir, n), shallow=False))
        info = dict(m=m, generated=len(names), in_dir=len(have), missing_in_dir=sorted(names - have), extra_in_dir=sorted(have - names), differ=diff)
    ok = m != -1 and not (info['missing_in_dir'] or info['extra_in_dir'] or info['differ'])
    return ok, info


def main(argv=None):
    a = sys.argv[1:] if argv is None else list(argv)
    if not a:
        print(__doc__)
        return 2
    dst = os.path.abspath(a[a.index('--dir') + 1]) if '--dir' in a else os.path.join(HERE, 'jobs')
    try:
        if a[0] == 'test':
            out = gen_test(dst, int(a[a.index('--m') + 1]))
        elif a[0] == 'dry':
            out = gen_dry(dst)
        elif a[0] == 'check':
            ok, info = check(dst)
            print('замок шаблонов (№ 205):', 'совпадают' if ok else 'РАСХОЖДЕНИЕ', info)
            return 0 if ok else 1
        else:
            print(__doc__)
            return 2
    except (ValueError, IndexError) as e:
        print('СТОП:', e)
        return 1
    print('записано', len(out), 'файлов в', dst)
    return 0


if __name__ == '__main__':
    sys.exit(main())
