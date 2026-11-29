#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05: sha256 файлов на момент регистрации → prereg_hashes_d5.json; --verify [--jobs] — сверка в задании анализа (при
расхождении задание останавливается). В списке: код и тексты опыта; все шаблоны jobs/; вывод разведки, проверок кода и пилота и их задания
в gha_par/; код, на который опирается опыт (DISTILL-04: сборка, классификация, сверка повторов; DISTILL-02; OCDIV-01/02/04), и
prereg_hashes_d4.json (через него — цепочка регистраций DISTILL-04 → … → OCDIV-01, замок сырого вывода, neu-par.yml); стенограмма и
задание совета 80; пилот 2, проверка кода на 24 средах (check3), три разбора пилота 3 (p3sum, p3sum2, p3sum3; ожидания — из p3sum3), сухой прогон анализа (dry_sum) и записи повторов цикла критики ( копии 70 заданий pilot7 сверяет --jobs). С --jobs копия шаблона в gha_par/ (если она там есть) должна побайтно совпасть с шаблоном.
  python3 prereg_hashes_d5.py [--verify [--jobs]]"""
import glob
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CODE = ['explore_d5.py', 'test_explore_d5.py', 'distill05_extract.py', 'scales_d5.py', 'test_scales_d5.py', 'make_jobs_d5.py',
        'prereg_numbers_d5.py', 'prereg_hashes_d5.py', 'calib_rows_d5.py', 'dry_answers_d5.py']
TEXT = ['HYPOTHESIS.md', 'NOTE-explore.md', 'PREREG-DISTILL-05.md', 'expect_d5.json']   # числа — из лога разбора пилота 3 на раннере (OUTS)
OUTS = ['../../gha_out/distill05_explore/explore.json', '../../gha_out/distill05_pilot/pilot.json', '../../gha_out/distill05_check/tests.log',
        '../../gha_out/distill05_check2/tests.log', '../../gha_out/distill05_pilot2/pilot.json', '../../gha_out/distill05_pilot2/tests.log',
        '../../gha_out/distill05_check3/tests.log', '../../gha_out/distill05_check3/prereg_numbers.log',
        '../../gha_out/distill05_p3sum/pilot.json', '../../gha_out/distill05_p3sum/prereg_numbers.log', '../../gha_out/distill05_p3sum/tests.log',
        '../../gha_out/distill05_p3sum/expect_d5.json', '../../gha_out/distill05_p3sum2/pilot.json',
        '../../gha_out/distill05_p3sum2/prereg_numbers.log', '../../gha_out/distill05_p3sum2/tests.log',
        '../../gha_out/distill05_p3sum2/expect_d5.json', '../../gha_out/distill05_p3sum3/pilot.json',
        '../../gha_out/distill05_p3sum3/prereg_numbers.log', '../../gha_out/distill05_p3sum3/tests.log',
        '../../gha_out/distill05_p3sum3/expect_d5.json', '../../gha_out/distill05_dry_sum/result.txt',
        '../../gha_out/distill05_dry_sum/full.log', '../../gha_out/distill05_dry_sum/fail.log'] + \
    [f'../../gha_par/distill05_{j}.sh' for j in ('check', 'check2', 'check3', 'explore', 'pilot', 'pilot2', 'p3sum', 'p3sum2', 'p3sum3', 'dry_sum', 'dry_sum2')]
DEPS = ['../2026-11-19_DISTILL-04/distill04_extract.py', '../2026-11-19_DISTILL-04/explore_d4.py', '../2026-11-19_DISTILL-04/rep_check_d4.py',
        '../2026-11-19_DISTILL-04/prereg_hashes_d4.json', '../2026-11-18_DISTILL-02/distill02.py', '../2026-11-17_OCDIV-02/ocdiv2_extract.py',
        '../2026-11-17_OCDIV-02/ocdiv2.py', '../2026-11-18_OCDIV-04/ocdiv4.py', '../2026-11-16_OCDIV-01/ocdiv.py', '../../tools/raw_status.py',
        '../../tools/test_raw_status.py', '../../.github/workflows/neu-par.yml']
COUNCIL = ['../../docs/council/2026-11-26_DISTILL-05-lenses_session80_task.md', '../../docs/council/2026-11-26_DISTILL-05-lenses_session80.json',
           '../../docs/council/2026-11-26_DISTILL-05-lenses_session80.md', '../../docs/council/2026-11-29_DISTILL-05-change-review.md',
           '../../docs/council/2026-11-29_DISTILL-05-critique-2.md',
           '../../docs/council/2026-11-29_DISTILL-05-critique-3.md', '../../docs/council/2026-11-29_DISTILL-05-critique-4.md']
sys.path.insert(0, HERE)
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()   # noqa: E731


def templates():
    return sorted(os.path.relpath(p, HERE) for p in glob.glob(os.path.join(HERE, 'jobs', '*.sh')))


def expect_same():
    """Ожидания в папке опыта — побайтная копия вывода разбора пилота 3 на раннере (проверка агента 29.11, находка 6)."""
    a, b = os.path.join(HERE, 'expect_d5.json'), os.path.join(ROOT, 'gha_out/distill05_p3sum3/expect_d5.json')
    return os.path.isfile(a) and os.path.isfile(b) and sha(a) == sha(b)


def consts_bad():
    """Повтор 2 критика, Н2: константы PREREG равны ожиданиям разбора пилота 3 (сам замок; тест вызывает его с мутантами)."""
    import scales_d5 as S
    ex = json.load(open(os.path.join(HERE, 'expect_d5.json'), encoding='utf-8'))
    ok = S.DECISIVE == ex.get('decisive') and S.RULES_ACTIVE == ex.get('active') and list(S.CONTRAST_SET or []) == ex.get('contrast_set')
    return [] if ok else ['константы scales_d5 не равны expect_d5.json']


def code_bad():
    """Повтор 2 критика, Н3: разбор пилота 3 шёл на нынешнем коде (scales_d5 — без значений констант)."""
    import prereg_numbers_d5 as PN
    ex = json.load(open(os.path.join(HERE, 'expect_d5.json'), encoding='utf-8'))
    return [] if ex.get('code') == PN.code_hashes() else ['разбор пилота 3 шёл на другом коде — повторить разбор']


def consts_and_code():
    return consts_bad() + code_bad()


def main():
    files = sorted(set(CODE + TEXT + OUTS + DEPS + COUNCIL + templates()))
    path = os.path.join(HERE, 'prereg_hashes_d5.json')
    if '--verify' in sys.argv:
        reg = json.load(open(path))['files']
        cur = {f: sha(os.path.join(HERE, f)) for f in set(reg) | set(files) if os.path.isfile(os.path.join(HERE, f))}
        bad = [f for f in reg if cur.get(f) != reg[f]] + [f for f in cur if f not in reg]
        if '--jobs' in sys.argv:
            for t in [f for f in reg if f.startswith('jobs/')]:
                copy = os.path.join(ROOT, 'gha_par', os.path.basename(t))
                if os.path.isfile(copy) and sha(copy) != reg[t]:
                    bad.append(f'{os.path.relpath(copy, ROOT)} не совпадает с шаблоном {t}')
        if not expect_same():
            bad.append('expect_d5.json не совпадает с gha_out/distill05_p3sum3/expect_d5.json')
        import calib_rows_d5 as CR
        if CR.current() != CR.rows():
            bad.append('строки калибровки DISTILL-05 не совпадают с expect_d5.json (calib_rows_d5.py)')
        bad += consts_and_code()
        print('сверка хешей:', 'расхождения ' + str(bad) if bad else f'совпало ({len(reg)} файлов)')
        sys.exit(1 if bad else 0)
    miss = [f for f in files if not os.path.isfile(os.path.join(HERE, f))]
    if miss:
        raise SystemExit(f'СТОП: нет файлов регистрации: {miss}')
    if not expect_same():
        raise SystemExit('СТОП: expect_d5.json — не копия вывода разбора пилота 3 (gha_out/distill05_p3sum3/expect_d5.json)')
    import calib_rows_d5 as CR
    if CR.current() != CR.rows():
        raise SystemExit('СТОП: строки калибровки DISTILL-05 не из expect_d5.json — python3 calib_rows_d5.py --write')
    cc = consts_and_code()
    if cc:
        raise SystemExit('СТОП: ' + '; '.join(cc))
    json.dump({'files': {f: sha(os.path.join(HERE, f)) for f in files}, 'n_templates': len(templates())}, open(path, 'w'), ensure_ascii=False, indent=1)
    print('записано', len(files), '| шаблонов заданий:', len(templates()))


if __name__ == '__main__':
    main()
