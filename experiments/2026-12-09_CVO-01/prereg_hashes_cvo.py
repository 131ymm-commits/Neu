#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CVO-01: хеши регистрации (sha256), как experiments/2026-11-30_OCFEAT-01/prereg_hashes_f.py.
  python3 prereg_hashes_cvo.py --write    — записать prereg_hashes_cvo.json при регистрации (нет файла списка или пустая папка — код 1)
  python3 prereg_hashes_cvo.py --verify   — сверить (задания теста и разбора начинают с этой сверки; расхождение — код 1 и СТОП)
Только стандартная библиотека: сверка идёт до установки пакетов. Пути — от корня репозитория.
Список (files):
  - код опыта, проверки, генератор заданий, HYPOTHESIS.md, DESIGN.md, PREREG-CVO-01.md, шаблоны заданий пилота; шаблоны jobs/*.sh;
  - пилот, мощность и сухие прогоны: задания gha_par/ из RUN_JOBS и все файлы их папок вывода gha_out/ из RUN_DIRS, с подпапками
    (рецензия ae1c97020ef4884ed, п. 7: прежде подпапки part1…4 сухого прогона не входили);
  - замок № 180 (tools/raw_status.py, tools/test_raw_status.py) и сам workflow заданий .github/workflows/neu-par.yml.
Чужого кода опыт не загружает: cvo.py, analyze_cvo.py, pilot_report.py и прочие импортируют только стандартную библиотеку, numpy,
anthropic и друг друга (это сверяет test_cvo.py). SPEND.md не входит: это учёт трат, он пополняется после регистрации.
Строки калибровки CVO-01 в tools/self_calibration.py сверяются отдельно (calib_diff): поля до исхода не меняются никогда, исход и
заметку можно дописать, строки не пропадают и не добавляются."""
import ast
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
E = 'experiments/2026-12-09_CVO-01'
OWN = [f'{E}/{x}' for x in ('cvo.py', 'analyze_cvo.py', 'pilot_report.py', 'make_jobs_cvo.py', 'dry_test_cvo.py', 'dry_cvo.py',
                            'test_cvo.py', 'prereg_hashes_cvo.py', 'power4_numbers.py', 'HYPOTHESIS.md', 'DESIGN.md', 'PREREG-CVO-01.md',
                            'jobs_cvo01_pilot1.sh', 'jobs_cvo01_pilot1b.sh', 'jobs_cvo01_pilot1c.sh', 'jobs_cvo01_pilot1d.sh',
                            'jobs_cvo01_pilot2.sh', 'jobs_cvo01_power2.sh', 'jobs_cvo01_power3.sh', 'jobs_cvo01_power4.sh')]
RUN_NAMES = ['cvo01_dry', 'cvo01_pilot1', 'cvo01_pilot1_an', 'cvo01_pilot1b', 'cvo01_pilot1c', 'cvo01_pilot1d', 'cvo01_pilot2',
             'cvo01_power2', 'cvo01_power3', 'cvo01_power4', 'cvo01_test_dry']
RUN_JOBS = [f'gha_par/{n}.sh' for n in RUN_NAMES]
RUN_DIRS = [f'gha_out/{n}' for n in RUN_NAMES]
DEPS = ['tools/raw_status.py', 'tools/test_raw_status.py', '.github/workflows/neu-par.yml']
DST = os.path.join(HERE, 'prereg_hashes_cvo.json')
CALIB = 'tools/self_calibration.py'
CALIB_TAG = "('CVO-01'"


def files(root=ROOT, own=OWN, run_jobs=RUN_JOBS, run_dirs=RUN_DIRS, deps=DEPS, jobs_dir=f'{E}/jobs'):
    """Список регистрации: свои файлы, шаблоны jobs/ (какие есть при записи), задания и вывод пилота и сухих прогонов, замок № 180."""
    def ls(d):
        p = os.path.join(root, d)
        if not os.path.isdir(p):
            return []
        return sorted(os.path.relpath(os.path.join(dp, x), root).replace(os.sep, '/') for dp, _, fs in os.walk(p) for x in fs)
    jobs = [x for x in ls(jobs_dir) if x.endswith('.sh')]
    outs = [x for d in run_dirs for x in ls(d)]
    return list(own) + jobs + list(run_jobs) + outs + list(deps)


def sha(p, root=ROOT):
    with open(os.path.join(root, p), 'rb') as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def calib_rows(root=ROOT, calib=CALIB):
    p = os.path.join(root, calib)
    if not os.path.exists(p):
        return []
    s = open(p, encoding='utf-8').read()
    return [ln.strip() for ln in s.splitlines() if ln.strip().startswith(CALIB_TAG)]


def parse_calib(rows):
    """Строки калибровки → {предсказание: кортеж}; разбор ast.literal_eval — числа в любой записи, в том числе 4.7e-05."""
    out = {}
    for s in rows:
        t = ast.literal_eval(s.strip().rstrip(','))
        out[t[1]] = t
    return out


def calib_diff(ref_rows, cur_rows):
    """Замок калибровки (рецензия ae1c97020ef4884ed, п. 3: прежний сверял условие по эталонным строкам, у которых исход всегда None,
    и не видел строк в e-записи): эксперимент, предсказание, где записано, словами и вероятность не меняются никогда; исход и
    заметку можно дописать; строки не пропадают и не добавляются."""
    try:
        ref, cur = parse_calib(ref_rows), parse_calib(cur_rows)
    except (ValueError, SyntaxError, IndexError, TypeError) as e:
        return [f'строка калибровки не разбирается: {e}']
    bad = [f'калибровка: нет строки {k}' for k in ref if k not in cur]
    bad += [f'калибровка: новая строка {k} после регистрации' for k in cur if k not in ref]
    bad += [f'калибровка: {k} — изменено ожидание' for k in ref if k in cur and tuple(cur[k][:5]) != tuple(ref[k][:5])]
    return bad


def write(root=ROOT, dst=DST, calib=CALIB, **kw):
    lst = files(root, **kw)
    miss = [p for p in lst if not os.path.exists(os.path.join(root, p))]
    empty = [d for d in kw.get('run_dirs', RUN_DIRS) if not files(root, own=[], run_jobs=[], run_dirs=[d], deps=[], jobs_dir='-')]
    if miss or empty:
        print('СТОП: нет файлов списка', miss, '| нет вывода в папках', empty)
        return 1
    rows = calib_rows(root, calib)
    with open(dst, 'w', encoding='utf-8') as fh:
        json.dump(dict(files={p: sha(p, root) for p in lst if os.path.basename(p) != os.path.basename(dst)}, calib=rows),
                  fh, ensure_ascii=False, indent=1)
    print(f'записано: {len(lst)} файлов, строк калибровки {len(rows)}')
    return 0


def verify(root=ROOT, dst=DST, calib=CALIB):
    if not os.path.exists(dst):
        print('сверка хешей: нет', os.path.relpath(dst, root), '— регистрации нет, СТОП')
        return 1
    ref = json.load(open(dst, encoding='utf-8'))
    bad = [p for p, h in ref['files'].items() if not os.path.exists(os.path.join(root, p)) or sha(p, root) != h]
    bad += calib_diff(ref['calib'], calib_rows(root, calib))
    print('сверка хешей: ' + ('совпало (%d файлов)' % len(ref['files']) if not bad else 'расхождения ' + str(bad[:20]) + (' …' if len(bad) > 20 else '')))
    return 0 if not bad else 1


def main(argv=None):
    a = sys.argv[1:] if argv is None else list(argv)
    if '--write' in a:
        return write()
    if '--verify' in a:
        return verify()
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
