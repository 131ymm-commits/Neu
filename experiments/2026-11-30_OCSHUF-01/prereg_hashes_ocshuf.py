#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01: хеши регистрации (sha256). --write — записать prereg_hashes_ocshuf.json при регистрации; --verify — сверить
(задания теста начинают с этой сверки; расхождение — код 1 и СТОП). Пути — от корня репозитория.
Список: код опыта, тесты, расчёт чисел, гипотеза и PREREG, шаблоны заданий теста, вывод пилотов 2–4, их задания и сухих прогонов; код OCCOR-01
и OCGEO-01, от которого зависят калибровка, выбор и ИОИ; три файла answers.json (пилот OCCOR-01, тесты OCCOR-01 и OCMIX-01).
Строки калибровки OCSHUF-01 в tools/self_calibration.py сверяются отдельно (до исхода — исход None)."""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
E = 'experiments/2026-11-30_OCSHUF-01'
FILES = [f'{E}/{x}' for x in ('ocshuf.py', 'test_ocshuf.py', 'prereg_numbers_ocshuf.py', 'prereg_hashes_ocshuf.py', 'HYPOTHESIS.md',
                              'PREREG-OCSHUF-01.md', 'jobs/ocshuf_test_occor.sh', 'jobs/ocshuf_test_ocmix.sh')] + [
    'gha_out/ocshuf_pilot2/pilot.json', 'gha_out/ocshuf_pilot2/numbers.json', 'gha_out/ocshuf_pilot2/prereg_numbers.log',
    f'{E}/dry_ocshuf.py', 'gha_out/ocshuf_dry/dry_summary.txt', 'gha_out/ocshuf_dry/steps.txt',
    'gha_par/ocshuf_pilot3.sh', 'gha_out/ocshuf_pilot3/pilot.json', 'gha_out/ocshuf_pilot3/numbers.json',
    'gha_out/ocshuf_pilot3/prereg_numbers.log', 'gha_out/ocshuf_pilot3/steps.txt',
    'gha_par/ocshuf_pilot4.sh', 'gha_out/ocshuf_pilot4/pilot.json', 'gha_out/ocshuf_pilot4/numbers.json',
    'gha_out/ocshuf_pilot4/prereg_numbers.log', 'gha_out/ocshuf_pilot4/dry_summary.txt', 'gha_out/ocshuf_pilot4/steps.txt',
    'gha_par/ocshuf_numbers5.sh', 'gha_out/ocshuf_numbers5/numbers.json', 'gha_out/ocshuf_numbers5/prereg_numbers.log',
    'gha_out/ocshuf_numbers5/steps.txt',
    'experiments/2026-11-14_OCCOR-01/analyze_occor.py', 'experiments/2026-11-14_OCCOR-01/analyze_occor_test.py',
    'experiments/2026-11-14_OCGEO-01/analyze_ocgeo.py', 'experiments/2026-11-14_OCGEO-01/analyze_ocgeo_test.py',
    'experiments/2026-11-14_OCCOR-01/pilot/out/answers.json', 'experiments/2026-11-14_OCCOR-01/run/out/answers.json',
    'experiments/2026-11-14_OCMIX-01/run/out/answers.json']
DST = os.path.join(HERE, 'prereg_hashes_ocshuf.json')


def sha(p):
    return hashlib.sha256(open(os.path.join(ROOT, p), 'rb').read()).hexdigest()


def calib_rows():
    s = open(os.path.join(ROOT, 'tools/self_calibration.py'), encoding='utf-8').read()
    return [ln.strip() for ln in s.splitlines() if ln.strip().startswith("('OCSHUF-01'")]


def main(a):
    if '--write' in a:
        json.dump(dict(files={p: sha(p) for p in FILES if not p.endswith('prereg_hashes_ocshuf.json')}, calib=calib_rows()),
                  open(DST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'записано: {len(FILES)} файлов, строк калибровки {len(calib_rows())}')
        return 0
    ref = json.load(open(DST, encoding='utf-8'))
    bad = [p for p, h in ref['files'].items() if not os.path.exists(os.path.join(ROOT, p)) or sha(p) != h]
    cal = calib_rows()
    pending = [c for c in cal if re.search(r",\s*[0-9.]+,\s*None,", c)]
    if cal != ref['calib'] and len(pending) == len(ref['calib']):
        bad.append('строки калибровки OCSHUF-01 изменились до исхода')
    print('сверка хешей: ' + ('совпало (%d файлов)' % len(ref['files']) if not bad else 'расхождения ' + str(bad)))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
