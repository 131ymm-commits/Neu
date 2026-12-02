#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCFEAT-01: хеши регистрации (sha256), как experiments/2026-11-30_OCSHUF-01/prereg_hashes_ocshuf.py.
  python3 prereg_hashes_f.py --write    — записать prereg_hashes_f.json при регистрации (каждый файл списка должен быть; нет — код 1)
  python3 prereg_hashes_f.py --verify   — сверить (задания извлечения и анализа теста начинают с этой сверки; расхождение — код 1 и СТОП)
Только стандартная библиотека: в заданиях извлечения сверка идёт до установки пакетов. Пути — от корня репозитория.
Список (files):
  - код опыта, тесты, сухой прогон, генератор заданий, HYPOTHESIS.md, DESIGN.md, PREREG-OCFEAT-01.md; шаблоны jobs/*.sh;
  - разбор архива: вывод gha_out/ocfeat_pilot_arch/ (json, лог, шаги, машина, тесты) и его задание в gha_par/;
  - сухие прогоны: вывод gha_out/ocfeat_dry/ и gha_out/ocfeat_dry2/ (json, лог, шаги, машина, тесты) и их задания в gha_par/;
  - зарегистрированный код других опытов, от которого зависят мера, выбор, сборка и среды (DEPS — модули, которые загружают ocfeat.py,
    ocfeat_extract.py, make_jobs_f.py и dry_ocfeat.py; полноту сверяет тест), и замок № 180 (tools/raw_status.py, tools/test_raw_status.py);
  - эталоны: analysis.json теста OCDIV-02 (r_L) и pilot.json пилота 2 OCDIV-02 (сверка с архивом);
  - файлы ответов «длины» (тест OCDIV-02, 35) и архива «тысяч» DISTILL-05 (test7 и пилот 3, 238): по ним считаются r_L и r_T.
Строки калибровки OCFEAT-01 в tools/self_calibration.py сверяются отдельно: пока у всех исход None, они не должны меняться."""
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
E = 'experiments/2026-11-30_OCFEAT-01'
OWN = [f'{E}/{x}' for x in ('ocfeat.py', 'ocfeat_extract.py', 'make_jobs_f.py', 'dry_ocfeat.py', 'prereg_hashes_f.py', 'test_ocfeat.py',
                            'test_extract_f.py', 'HYPOTHESIS.md', 'DESIGN.md', 'PREREG-OCFEAT-01.md')]
RUNS = ['gha_out/ocfeat_pilot_arch/pilot_arch.json', 'gha_out/ocfeat_pilot_arch/pilot_arch.log', 'gha_out/ocfeat_pilot_arch/steps.txt',
        'gha_out/ocfeat_pilot_arch/machine.txt', 'gha_out/ocfeat_pilot_arch/tests.log', 'gha_par/ocfeat_pilot_arch.sh',
        'gha_out/ocfeat_dry/dry.json', 'gha_out/ocfeat_dry/dry.log', 'gha_out/ocfeat_dry/steps.txt', 'gha_par/ocfeat_dry.sh',
        'gha_out/ocfeat_dry/machine.txt', 'gha_out/ocfeat_dry/tests.log', 'gha_out/ocfeat_dry/tests_extract.log',
        'gha_out/ocfeat_pilot_arch/raw_status_test.log',
        # второй сухой прогон — после правок совета 85, на окончательном коде (до регистрации)
        'gha_out/ocfeat_dry2/dry.json', 'gha_out/ocfeat_dry2/dry.log', 'gha_out/ocfeat_dry2/steps.txt', 'gha_out/ocfeat_dry2/machine.txt',
        'gha_out/ocfeat_dry2/tests.log', 'gha_out/ocfeat_dry2/tests_extract.log', 'gha_par/ocfeat_dry2.sh']
DEPS = ['experiments/2026-11-14_OCCOR-01/analyze_occor.py', 'experiments/2026-11-14_OCGEO-01/analyze_ocgeo.py',
        'experiments/2026-11-14_OCGEO-01/analyze_ocgeo_test.py', 'experiments/2026-11-14_OCMIX-01/analyze_ocmix.py',
        'experiments/2026-11-15_OCINT-01/ocint.py', 'experiments/2026-11-15_OCPOST-01/ocpost.py', 'experiments/2026-11-15_OCPOST-01/ocpost_extract.py',
        'experiments/2026-11-15_OCREP-01/analyze_ocrep.py', 'experiments/2026-11-15_OCREP-01/analyze_ocrep_test.py',
        'experiments/2026-11-15_OCSHIFT-01/analyze_ocshift.py', 'experiments/2026-11-15_OCSHIFT-01/analyze_ocshift_test.py',
        'experiments/2026-11-16_OCDIV-01/ocdiv.py', 'experiments/2026-11-16_OCDIV-01/ocdiv_extract.py', 'experiments/2026-11-17_DISTILL-01/distill.py',
        'experiments/2026-11-17_OCDIV-02/ocdiv2.py', 'experiments/2026-11-17_OCDIV-02/ocdiv2_extract.py', 'experiments/2026-11-17_OCDIV-03/ocdiv3.py',
        'experiments/2026-11-18_DISTILL-02/distill02.py', 'experiments/2026-11-18_DISTILL-02/distill02_extract.py',
        'experiments/2026-11-18_OCDIV-04/ocdiv4.py', 'experiments/2026-11-18_OCDIV-04/ocdiv4_extract.py',
        'experiments/2026-11-19_DISTILL-04/distill04_extract.py', 'experiments/2026-11-19_DISTILL-04/rep_check_d4.py',
        'experiments/2026-11-25_DISTILL-05/distill05_extract.py', 'experiments/2026-11-25_DISTILL-05/make_jobs_d5.py',
        'tools/raw_status.py', 'tools/test_raw_status.py']
REFS = ['gha_out/ocdiv2_sum_test/analysis.json', 'gha_out/ocdiv2_sum_pilot2v2/pilot.json']
ANSWER_GLOBS = {'gha_out/ocdiv2_test_*_L_X*_p3/answers_*.json': 35, 'gha_out/distill05_test_*_T_X*_p3/answers_*.json': 168,
                'gha_out/distill05_p3_*_T_X*_p3/answers_*.json': 70}
DST = os.path.join(HERE, 'prereg_hashes_f.json')
CALIB = 'tools/self_calibration.py'


def files(root=ROOT):
    """Список регистрации: свои файлы, шаблоны jobs/ (какие есть при записи), прогоны, зависимости, эталоны, файлы ответов."""
    jobs = sorted(os.path.relpath(p, root) for p in glob.glob(os.path.join(root, E, 'jobs', '*.sh')))
    ans = sorted(os.path.relpath(p, root) for pat in ANSWER_GLOBS for p in glob.glob(os.path.join(root, pat)))
    return OWN + jobs + RUNS + DEPS + REFS + ans


def sha(p, root=ROOT):
    with open(os.path.join(root, p), 'rb') as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def calib_rows(root=ROOT):
    p = os.path.join(root, CALIB)
    if not os.path.exists(p):
        return []
    s = open(p, encoding='utf-8').read()
    return [ln.strip() for ln in s.splitlines() if ln.strip().startswith("('OCFEAT-01'")]


def write(root=ROOT, dst=DST):
    lst = files(root)
    miss = [p for p in lst if not os.path.exists(os.path.join(root, p))]
    counts = {pat: len(glob.glob(os.path.join(root, pat))) for pat in ANSWER_GLOBS}
    short = {pat: (c, n) for pat, n in ANSWER_GLOBS.items() for c in [counts[pat]] if c != n}
    if miss or short:
        print('СТОП: нет файлов списка', miss, '| файлов ответов не столько, сколько нужно', short)
        return 1
    with open(dst, 'w', encoding='utf-8') as fh:
        json.dump(dict(files={p: sha(p, root) for p in lst if os.path.basename(p) != os.path.basename(dst)}, calib=calib_rows(root)),
                  fh, ensure_ascii=False, indent=1)
    print(f'записано: {len(lst)} файлов, строк калибровки {len(calib_rows(root))}')
    return 0


def verify(root=ROOT, dst=DST):
    if not os.path.exists(dst):
        print('сверка хешей: нет', os.path.relpath(dst, root), '— регистрации нет, СТОП')
        return 1
    ref = json.load(open(dst, encoding='utf-8'))
    bad = [p for p, h in ref['files'].items() if not os.path.exists(os.path.join(root, p)) or sha(p, root) != h]
    cal = calib_rows(root)
    pending = [c for c in ref['calib'] if re.search(r",\s*[0-9.]+,\s*None,", c)]
    if cal != ref['calib'] and len(pending) == len(ref['calib']):
        bad.append('строки калибровки OCFEAT-01 изменились до исхода')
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
