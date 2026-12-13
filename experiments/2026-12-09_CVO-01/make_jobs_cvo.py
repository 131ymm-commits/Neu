#!/usr/bin/env python3
"""CVO-01: шаблоны заданий теста (PREREG-CVO-01 §12) по константам регистрации analyze_cvo.REG.
  python3 make_jobs_cvo.py --write   — записать jobs/*.sh (части теста, разбор, сухой прогон всей цепочки на заглушке)
  python3 make_jobs_cvo.py --check   — сверить jobs/*.sh с тем, что пишет генератор (код 1 при расхождении)
Части теста — по зёрнам подряд. Предел трат части — цена её задач × 1,25 вверх до $0,0001 (part_caps); сумма пределов — не больше
остатка бюджета, уже без $0,3 запаса (SPEND.md).
Задание копируется в gha_par/<имя>.sh дословно (замок cmp). Задания теста сырой вывод не считают: счёт — только в разборе."""
import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze_cvo as an  # noqa: E402
import cvo  # noqa: E402

E = 'experiments/2026-12-09_CVO-01'
JOBS = os.path.join(HERE, 'jobs')
HEAD = '''#!/bin/bash
# CVO-01 «СОВЕТ-ПРОТИВ-ОДНОЙ», {what} (PREREG-CVO-01 §12) — создано make_jobs_cvo.py; в gha_par/{name}.sh копируется дословно.
# Повтор после сбоя — то же имя после коммита вывода прежней попытки: в конец gha_par/{name}.sh дописывается строка «# попытка N»
# (замок cmp такие строки не считает), прогон продолжает с места по $OUT/answers.json, предел трат — общий на все попытки.
# Ключ — только секрет, не печатается. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E={E}
step() {{ local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }}
step "копия задания = шаблон" bash -c 'cmp <(grep -v "^# попытка " "$1") <(grep -v "^# попытка " "$2")' _ "$0" "$E/jobs/{name}.sh"
{verify}
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
'''
VERIFY = 'step "хеши регистрации" python3 $E/prereg_hashes_cvo.py --verify'
VERIFY_DRY = ('# сухой прогон идёт до регистрации: сверка хешей — для сведения, без остановки\n'
              'python3 $E/prereg_hashes_cvo.py --verify 2>&1 | tee -a "$OUT/steps.txt" || true')
SETUP = '''python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py analyze_cvo.py pilot_report.py test_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee -a "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
'''
KEY = '''if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "секрет ANTHROPIC_API_KEY пуст или не передан — тест не запускается" | tee "$OUT/stop.txt"; exit 0; fi
'''


MAX_IN_FLIGHT = 8          # правило частей (DESIGN §6): в полёте не больше 8 задач
COST_MARGIN = 1.25         # правило N (DESIGN §6): цена задачи теста × 1,25


def part_caps(reg):
    """Предел трат каждой части: число её задач × цена задачи теста × 1,25, вверх до $0,0001. Один общий предел на все части при
    N, не кратном числу частей, не помещается в остаток (N = 101 по 4 частям: 4 × 26 задач), поэтому у каждой части свой."""
    return [math.ceil((b - a + 1) * reg['est_item_usd'] * COST_MARGIN * 10_000 - 1e-6) / 10_000 for a, b in parts(reg)]


def check_reg(reg):
    """Константы регистрации годны для заданий: всё задано; части покрывают зёрна подряд без перекрытий; N оплачивается при цене
    задачи × 1,25 (правило N); сумма пределов частей (part_caps) не больше остатка бюджета; в полёте не больше 8 задач."""
    miss = [k for k in ('n0', 'seeds', 'K', 'best_head', 'parts', 'workers', 'est_item_usd', 'budget_left')
            if reg.get(k) is None]
    if miss:
        return [f'не задано: {", ".join(miss)}']
    bad = []
    lo, hi = reg['seeds']
    n = hi - lo + 1
    ps = parts(reg)
    cover = [s for a, b in ps for s in range(a, b + 1)]
    if cover != list(range(lo, hi + 1)) or len(ps) != reg['parts']:
        bad.append(f'части не покрывают зёрна {lo}–{hi} подряд: {ps}')
    if n * reg['est_item_usd'] * COST_MARGIN > reg['budget_left'] + 1e-9:
        bad.append(f"N = {n} не оплачивается: {n} × {reg['est_item_usd']} × {COST_MARGIN} > {reg['budget_left']}")
    caps = part_caps(reg)
    if sum(caps) > reg['budget_left'] + 1e-9:
        bad.append(f"сумма пределов частей {caps} = {sum(caps):.4f} больше остатка {reg['budget_left']}")
    if reg['parts'] * reg['workers'] > MAX_IN_FLIGHT:
        bad.append(f"в полёте {reg['parts']} × {reg['workers']} задач — больше {MAX_IN_FLIGHT}")
    return bad


def parts(reg):
    lo, hi = reg['seeds']
    n = hi - lo + 1
    j = reg['parts']
    size = -(-n // j)
    return [(lo + i * size, min(hi, lo + (i + 1) * size - 1)) for i in range(j) if lo + i * size <= hi]


def run_line(reg, items, answers, cap, stub=False):
    """Строка прогона части теста; пути вставляются как есть (с кавычками вызывающего); cap — предел трат части (part_caps)."""
    return (f'python3 $E/cvo.py run --items {items} --arms {",".join(reg["arms"])} --k {reg["K"]} --rounds {reg["rounds"]} '
            f'--cap-usd {cap:g} --est-item-usd {reg["est_item_usd"]} --workers {reg["workers"]} --max-tokens {reg["max_tokens"]} '
            f'--timeout-s 500 --effort {reg["effort"]}{" --stub" if stub else ""} --out {answers}')


def job_part(reg, i, seeds):
    name = f'cvo01_test_{i + 1}'
    lo, hi = seeds
    s = HEAD.format(what=f'тест, часть {i + 1} из {len(parts(reg))}: {reg["template"]}, n0 {reg["n0"]}, зёрна {lo}–{hi}', name=name, E=E,
                    verify=VERIFY)
    s += KEY + SETUP
    s += (f'step "задачи" bash -o pipefail -c "python3 $E/cvo.py gen --templates {reg["template"]} --seeds {lo}:{hi} --n0 {reg["n0"]} '
          f'--out \'$OUT/items.json\' | tee -a \'$OUT/gen.log\'"\n')
    cap = part_caps(reg)[i]
    s += f'c=0; ANTHROPIC_LOG=info {run_line(reg, chr(34) + "$OUT/items.json" + chr(34), chr(34) + "$OUT/answers.json" + chr(34), cap)} >> "$OUT/run.log" 2>&1 || c=$?\n'
    s += 'echo "прогон: код $c; по всем попыткам — повторов SDK: $(grep -c \'Retrying request\' "$OUT/run.log" || true); запросов: $(grep -c \'HTTP Request:\' "$OUT/run.log" || true); ответов 429: $(grep -c \'HTTP/[0-9.]* 429\' "$OUT/run.log" || true); ответов 5xx: $(grep -c \'HTTP/[0-9.]* 5[0-9][0-9]\' "$OUT/run.log" || true)" | tee -a "$OUT/steps.txt"\n'
    s += 'grep "^готово:" "$OUT/run.log" | tail -1 | tee -a "$OUT/steps.txt" || true   # задач, вызовов, потрачено, ошибка — для SPEND.md\n'
    s += 'python3 tools/raw_status.py "$OUT/answers.json" | tee -a "$OUT/raw_status.txt"\n'
    s += 'echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"\n'
    return name, s


def job_analysis(reg):
    name = 'cvo01_test_an'
    s = HEAD.format(what='разбор теста', name=name, E=E, verify=VERIFY) + SETUP
    ps = parts(reg)
    items = ' '.join(f'gha_out/cvo01_test_{i + 1}/items.json' for i in range(len(ps)))
    answers = ' '.join(f'gha_out/cvo01_test_{i + 1}/answers.json' for i in range(len(ps)))
    s += f'sha256sum {items} {answers} | tee -a "$OUT/machine.txt"\n'
    s += (f'c=0; python3 $E/analyze_cvo.py analyze --items {items} --answers {answers} --out "$OUT/analysis.json" '
          f'> "$OUT/analysis.txt" 2>&1 || c=$?\n')
    s += 'echo "разбор: код $c (1 — СТОП, вердикта нет)" | tee -a "$OUT/steps.txt"\n'
    s += 'echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"\n'
    return name, s


STUB_MIX = ' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C:'   # доля верных ответов 0,6; сбои API — 1 % вызовов совета
CAP_ITEMS = 3                                                          # упор в предел: задач в прогоне
CAP_EXTRA = 0.001                                                      # упор в предел: предел = граница вызова + $0,001


def job_dry(reg):
    """Сухой прогон всей цепочки теста на заглушке: те же задачи и строки прогона (с --stub), разбор; без ключа и трат.
    Разбор ответов заглушки обязан дать СТОП «ответы заглушки» (замок); затем тот же разбор с снятой пометкой — проверка цепочки
    в обоих вариантах замка знаком. Затем (рецензия ae1c97020ef4884ed, п. 7): упор в предел трат посреди задачи (цена задачи из
    регистрации заменена на $0,0001, предел — граница одного вызова + $0,001: первая задача стартует и обрывается пределом,
    остальные не начаты); смешанные ответы заглушки со сбоями API в совете и новым запуском (попытка 2 переделывает отброшенные)
    и разбор этих ответов — числа не вырождены (доли решённых между 0 и 1), пропуски размечены."""
    name = 'cvo01_test_dry'
    s = HEAD.format(what='сухой прогон всей цепочки теста на заглушке', name=name, E=E, verify=VERIFY_DRY) + SETUP
    ps = parts(reg)
    s += 'TMP=$(mktemp -d)   # задачи с правдой и ответы заглушки — во временной папке, не в репозитории; в $OUT — логи и разбор\n'
    for i, (lo, hi) in enumerate(ps):
        d = f'$TMP/part{i + 1}'
        s += f'mkdir -p "{d}" "$OUT/part{i + 1}"\n'
        s += (f'step "часть {i + 1}: задачи" bash -o pipefail -c "python3 $E/cvo.py gen --templates {reg["template"]} --seeds {lo}:{hi} '
              f'--n0 {reg["n0"]} --out \'{d}/items.json\' > \'$OUT/part{i + 1}/gen.log\'"\n')
        line = run_line(reg, f"'{d}/items.json'", f"'{d}/answers.json'", part_caps(reg)[i], stub=True)
        s += f'step "часть {i + 1}: прогон на заглушке" bash -c "{line} > \'$OUT/part{i + 1}/run.log\' 2>&1"\n'
    items = ' '.join(f'$TMP/part{i + 1}/items.json' for i in range(len(ps)))
    answers = ' '.join(f'$TMP/part{i + 1}/answers.json' for i in range(len(ps)))
    s += (f'c=0; python3 $E/analyze_cvo.py analyze --items {items} --answers {answers} --out "$OUT/analysis_stub.json" '
          f'> "$OUT/analysis_stub.txt" 2>&1 || c=$?\n')
    s += 'echo "разбор ответов заглушки: код $c; СТОП «ответы заглушки»: $(grep -c \'ответы заглушки\' "$OUT/analysis_stub.txt" || true)" | tee -a "$OUT/steps.txt"\n'
    s += (f'step "разбор с снятой пометкой заглушки" bash -c "python3 $E/dry_test_cvo.py --items {items} --answers {answers} '
          f'--out \'$OUT/analysis_dry.json\' > \'$OUT/analysis_dry.txt\' 2>&1"\n')
    # упор в предел трат посреди задачи
    cap_t = cvo.Budget(1.0, reg['model']).bound(cvo.START_IN_BYTES, reg['max_tokens']) + CAP_EXTRA
    line = run_line(dict(reg, est_item_usd=0.0001, workers=1), "'$TMP/part1/items.json'", "'$TMP/cap/answers.json'",
                    math.ceil(cap_t * 1e6) / 1e6, stub=True)
    s += 'mkdir -p "$TMP/cap" "$OUT/cap"\n'
    s += f'step "упор в предел трат: прогон {CAP_ITEMS} задач" bash -c "{line} --limit {CAP_ITEMS} > \'$OUT/cap/run.log\' 2>&1"\n'
    s += (f'step "упор в предел трат: одна отброшена посреди задачи, остальные не начаты, потрачено не больше предела" bash -o pipefail -c '
          f'"python3 $E/dry_test_cvo.py --cap-check \'$TMP/cap/answers.json\' --cap-items {CAP_ITEMS} | tee \'$OUT/cap/check.txt\'"\n')
    # смешанные ответы со сбоями API в совете; новый запуск переделывает отброшенные
    for i in range(len(ps)):
        d = f'$TMP/mix{i + 1}'
        line = run_line(reg, f"'$TMP/part{i + 1}/items.json'", f"'{d}/answers.json'", part_caps(reg)[i], stub=True) + STUB_MIX
        s += f'mkdir -p "{d}"\n'
        for att in (1, 2):
            s += (f'step "часть {i + 1}: смешанные ответы и сбои API в совете, попытка {att}" bash -c "{line} >> '
                  f'\'$OUT/part{i + 1}/mix_run.log\' 2>&1"\n')
        s += f'grep "^готово:" "$OUT/part{i + 1}/mix_run.log" | sed "s/^/часть {i + 1}, смешанные: /" | tee -a "$OUT/steps.txt" || true\n'
    mix = ' '.join(f'$TMP/mix{i + 1}/answers.json' for i in range(len(ps)))
    s += (f'step "разбор смешанных ответов (оба варианта замка)" bash -c "python3 $E/dry_test_cvo.py --items {items} --answers {mix} '
          f'--out \'$OUT/analysis_mix.json\' > \'$OUT/analysis_mix.txt\' 2>&1"\n')
    s += 'rm -rf "$TMP"\n'
    s += 'echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"\n'
    return name, s


def all_jobs(reg=None):
    reg = reg or an.REG
    out = [job_part(reg, i, sd) for i, sd in enumerate(parts(reg))]
    return out + [job_analysis(reg), job_dry(reg)]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)
    bad = check_reg(an.REG)
    if bad:
        print('СТОП: константы регистрации не годны —', '; '.join(bad))
        return 1
    jobs = all_jobs()
    if a.write:
        os.makedirs(JOBS, exist_ok=True)
        for name, s in jobs:
            open(os.path.join(JOBS, f'{name}.sh'), 'w', encoding='utf-8').write(s)
        print('записано:', ', '.join(n for n, _ in jobs))
        return 0
    bad = [n for n, s in jobs if not os.path.exists(os.path.join(JOBS, f'{n}.sh'))
           or open(os.path.join(JOBS, f'{n}.sh'), encoding='utf-8').read() != s]
    print('расхождения:', bad or 'нет')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
