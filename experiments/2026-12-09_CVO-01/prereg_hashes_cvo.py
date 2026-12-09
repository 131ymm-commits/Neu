#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CVO-01: хеши регистрации (sha256), как experiments/2026-11-30_OCFEAT-01/prereg_hashes_f.py.
  python3 prereg_hashes_cvo.py --write    — записать prereg_hashes_cvo.json при регистрации (нет файла списка или пустая папка — код 1)
  python3 prereg_hashes_cvo.py --verify   — сверить (задания теста и разбора начинают с этой сверки; расхождение — код 1 и СТОП)
Только стандартная библиотека: сверка идёт до установки пакетов. Пути — от корня репозитория.
Список (files):
  - код опыта, проверки, генератор заданий, HYPOTHESIS.md, DESIGN.md, PREREG-CVO-01.md, шаблоны заданий пилота; шаблоны jobs/*.sh;
  - пилот и сухие прогоны: задания gha_par/ из RUN_JOBS и все файлы их папок вывода gha_out/ из RUN_DIRS;
  - замок № 180 (tools/raw_status.py, tools/test_raw_status.py).
Чужого кода опыт не загружает: cvo.py, analyze_cvo.py, pilot_report.py и прочие импортируют только стандартную библиотеку, numpy,
anthropic и друг друга (это сверяет test_cvo.py). SPEND.md не входит: это учёт трат, он пополняется после регистрации.
Строки калибровки CVO-01 в tools/self_calibration.py сверяются отдельно: пока у всех исход None, они не должны меняться."""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
E = 'experiments/2026-12-09_CVO-01'
OWN = [f'{E}/{x}' for x in ('cvo.py', 'analyze_cvo.py', 'pilot_report.py', 'make_jobs_cvo.py', 'dry_test_cvo.py', 'dry_cvo.py',
                            'test_cvo.py', 'prereg_hashes_cvo.py', 'HYPOTHESIS.md', 'DESIGN.md', 'PREREG-CVO-01.md',
                            'jobs_cvo01_pilot1.sh', 'jobs_cvo01_pilot1b.sh', 'jobs_cvo01_pilot1c.sh', 'jobs_cvo01_pilot1d.sh',
                            'jobs_cvo01_pilot2.sh', 'jobs_cvo01_power2.sh', 'jobs_cvo01_power3.sh')]
RUN_NAMES = ['cvo01_dry', 'cvo01_pilot1', 'cvo01_pilot1_an', 'cvo01_pilot1b', 'cvo01_pilot1c', 'cvo01_pilot1d', 'cvo01_pilot2',
             'cvo01_power2', 'cvo01_power3', 'cvo01_test_dry']
RUN_JOBS = [f'gha_par/{n}.sh' for n in RUN_NAMES]
RUN_DIRS = [f'gha_out/{n}' for n in RUN_NAMES]
DEPS = ['tools/raw_status.py', 'tools/test_raw_status.py']
DST = os.path.join(HERE, 'prereg_hashes_cvo.json')
CALIB = 'tools/self_calibration.py'
CALIB_TAG = "('CVO-01'"


def files(root=ROOT, own=OWN, run_jobs=RUN_JOBS, run_dirs=RUN_DIRS, deps=DEPS, jobs_dir=f'{E}/jobs'):
    """Список регистрации: свои файлы, шаблоны jobs/ (какие есть при записи), задания и вывод пилота и сухих прогонов, замок № 180."""
    def ls(d):
        p = os.path.join(root, d)
        return sorted(f'{d}/{x}' for x in os.listdir(p) if os.path.isfile(os.path.join(p, x))) if os.path.isdir(p) else []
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
    cal = calib_rows(root, calib)
    pending = [c for c in ref['calib'] if re.search(r",\s*[0-9.]+,\s*None,", c)]
    if cal != ref['calib'] and len(pending) == len(ref['calib']):
        bad.append('строки калибровки CVO-01 изменились до исхода')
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
