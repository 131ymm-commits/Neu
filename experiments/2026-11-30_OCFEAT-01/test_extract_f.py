#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCFEAT-01, часть 2: проверки на заглушках — извлечение, задания, хеши, сухой прогон (до регистрации; моделей не запускает).
  1. Замок свежести: X теста — 479, 489, … (24 и 40), ни одного X прежних фаз и X из одних девяток; мутанты замка пойманы (занятый X,
     девятки, старый диапазон a, повтор); константы старых диапазонов a сверены по тексту их кодов; ни одной пары (a, b) свежих сред нет
     в средах прежних фаз — прямая сверка по всем таблицам фаз (OCDIV-02/04, DISTILL-02/04/05).
  2. Среды testF: 1100 задач, p = 3, подсказка только из ID, места с 0, max_new = 6; среды m = 24 — первые 24 из m = 40, те же задачи.
  3. Коды выхода ocfeat_extract.main (ERRORS № 233): m вне {24, 40}, пустая сборка, чужая среда — код ≠ 0, модель не грузится.
  4. Генератор заданий: 7·m + 3 + 1 шаблонов; извлечение — прибор test7 DISTILL-05 (строки pip те же); стандарт PREPROMPT §1; повторы
     воспроизводимы (зерно SEED_REP); замок № 205 «шаблоны jobs/ ↔ генератор» и его мутанты; синтаксис bash; коды выхода шагов на заглушках
     (сверка хешей, тесты, сборка, анализ, извлечение — провал даёт код задания ≠ 0, ERRORS № 285).
  5. Хеши регистрации: запись и сверка на заглушке; правка файла и строк калибровки до исхода — код 1; нет файла при записи — код 1;
     список зависимостей полон (модули, загружаемые кодом опыта).
  6. Сухой прогон: синтетические ответы проходят сборку и вторую сверку правды; СТОП-случаи (пустой вход, потеря головы, повтор среды)
     дают код ≠ 0; режим test на них идёт (заглушка «длины»).
  7. Совет 85: сверка повторов детерминизма — совпали и сдвиг logp на 1e-5 — код 0; другой ответ, сдвиг logp на 1e-2, повторов 2 из 3,
     повтор без пары — СТОП; в задании анализа она идёт до сборки и бутстрепа; число потоков torch закрепляется (заглушка torch);
     второй сухой прогон — ocfeat_dry2 под замком № 205, первый (ocfeat_dry) прогнан и вне замка.
  python3 test_extract_f.py      печатает ✓/✗ и «провалов: N»."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ocfeat_extract as XF  # noqa: E402
import make_jobs_f as MJ  # noqa: E402
import prereg_hashes_f as PH  # noqa: E402
import dry_ocfeat as DR  # noqa: E402

ROOT = XF.ROOT
FAILS = []


def check(name, ok, info=''):
    print(('✓ ' if ok else '✗ ') + name + (f' — {info}' if info else ''), flush=True)
    if not ok:
        FAILS.append(name)


def quiet(fn, *a):
    """Вызов с подавленной печатью (сборка печатает много); возвращает результат."""
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a)


def prior_envs():
    """Все среды прежних фаз из таблиц кодов извлечения (вид a ∈ [100·X, 100·X + 99])."""
    out = []
    for ph in XF.X2.PHASES:
        out += XF.X2.envs_ocdiv2(ph)
    for ph in XF.XO4.PHASES4:
        out += XF.XO4.envs_ocdiv4(ph)
    for ph in XF.XD.PHASES5:
        out += XF.XD.envs_d2(ph)
    for ph in XF.X4.PHASES6:
        if ph != XF.PHASE:
            out += XF.X4.envs_d4(ph)
    return out


def main():
    # 1. замок свежести
    x24, x40 = XF.test_x(24), XF.test_x(40)
    check('X теста: m = 24 — 479…709, m = 40 — 479…869, шаг 10', x24 == tuple(range(479, 710, 10)) and x40 == tuple(range(479, 870, 10)))
    bad = False
    try:
        XF.test_x(30)
    except ValueError:
        bad = True
    check('m вне {24, 40} — ошибка', bad)
    check('замок свежести: у 40 X нарушений нет', XF.check_fresh(x40) == [], str(XF.check_fresh(x40))[:200])
    used = XF.used_x()
    known = {19: 'ocdiv2', 89: 'ocdiv4', 109: 'distill02', 14: 'distill04', 119: 'test7', 369: 'test7', 379: 'pilot7', 469: 'pilot7', 9: 'length', 99999: 'length'}
    check('used_x видит прежние фазы обоих семейств', all(x in used for x in known), str({x: x in used for x in known}))
    muts = {'занятый X (469, пилот 3)': (469,), 'X из одних девяток (999)': (999,), 'старый диапазон a (X = 5)': (5,), 'повтор X': (479, 479)}
    caught = {k: bool(XF.check_fresh(v)) for k, v in muts.items()}
    check('мутанты замка свежести пойманы', all(caught.values()), str(caught))
    src = {'2026-11-14_OCCOR-01/occor_extract.py': r'A_RANGE, B_RANGE, BOUND = \(100, 199\)', '2026-11-14_OCMIX-01/ocmix_extract.py': r'A_RANGE, B_RANGE, BOUND = \(200, 299\)',
           '2026-11-15_OCREP-01/ocrep_extract.py': r'A_RANGE, B_RANGE, BOUND = \(300, 399\)', '2026-11-15_OCSHIFT-01/ocshift_extract.py': r'RANGES = \(4, 5, 6, 7, 8\)',
           '2026-11-15_OCPOST-01/ocpost_extract.py': r'RANGES = \(4, 5, 6, 7, 8\)', '2026-11-16_OCDIV-01/ocdiv_extract.py': r'MINI_X, MINI_P = 3, 2',
           '2026-11-14_OCGEO-01/ocgeo_extract_test.py': r'for a in range\(10, 100\)'}
    found = {k: bool(re.search(v, open(os.path.join(ROOT, 'experiments', k), encoding='utf-8').read())) for k, v in src.items()}
    found['блок сверки 300…399 (ocshift, ocpost)'] = all('a_range, bound = (300, 399), 400' in open(os.path.join(ROOT, 'experiments', k), encoding='utf-8').read()
                                                         for k in ('2026-11-15_OCSHIFT-01/ocshift_extract.py', '2026-11-15_OCPOST-01/ocpost_extract.py'))
    covered = all(lo <= a0 and a1 <= hi for (a0, a1), (lo, hi) in [((10, 99), (10, 99)), ((100, 199), (100, 199)), ((200, 299), (200, 299)),
                                                                    ((300, 399), (300, 399)), ((400, 899), (300, 899)), ((300, 399), (300, 899))])
    check('диапазоны a старых опытов сверены по тексту их кодов', all(found.values()) and covered, str({k: v for k, v in found.items() if not v}))
    pe = prior_envs()
    fresh = XF.envs_f(40)
    fp = {(q['a'], q['b']) for e in fresh for q in e['problems']}
    pp = {(q['a'], q['b']) for e in pe for q in e['problems']}
    names_prior = {e['name'] for e in pe}
    check('ни одной пары (a, b) свежих сред в средах прежних фаз (прямая сверка)', not (fp & pp) and not ({e['name'] for e in fresh} & names_prior),
          f'сред прежних фаз {len(pe)}, пар {len(pp)}; свежих пар {len(fp)}; общих {len(fp & pp)}')
    a_min, a_max = min(q['a'] for e in pe for q in e['problems']), max(q['a'] for e in pe for q in e['problems'])
    check('диапазоны a прежних фаз не задевают свежие (пары совпасть не могут)', all(not (100 * x <= a <= 100 * x + 99) for x in x40 for a in
                                                                                     {q['a'] for e in pe for q in e['problems']}),
          f'a прежних фаз от {a_min} до {a_max}')

    # 2. среды testF
    e24 = XF.envs_f(24)
    ok = all(len(e['problems']) == 1100 and e['p'] == 3 and e['prompt'] == 'id' and e['place'][0] == 0 and e['max_new'] == 6
             and e['bound'] == 100 * (e['X'] + 1) and all(100 * e['X'] <= q['a'] <= 100 * e['X'] + 99 and 10 <= q['b'] <= 99 for q in e['problems'])
             for e in e24)
    share = [np.mean([q['range'] == 'OOD' for q in e['problems']]) for e in e24]
    check('среды testF: 1100 задач, p = 3, подсказка из ID, места с 0, max_new 6, a и b в диапазонах', ok and [e['name'] for e in e24] == [f'T_X{x}_p3' for x in x24],
          f'доля вне диапазона {min(share):.3f}…{max(share):.3f}')
    same = all(a['idx'] == b['idx'] and a['prompt_head'] == b['prompt_head'] for a, b in zip(e24, XF.envs_f(40)[:24]))
    check('среды m = 24 — первые 24 из m = 40, те же задачи и подсказки', same)
    XF.set_m(24)
    check('set_m меняет таблицу фазы', XF.X4.FAMILIES6[XF.PHASE]['thousands'] == x24)

    # 3. коды выхода ocfeat_extract.main
    with tempfile.TemporaryDirectory() as td:
        c1 = quiet(XF.main, ['fresh', '30'])
        c2 = quiet(XF.main, ['merge', os.path.join(td, 'm'), '24', os.path.join(td, 'нет_*')])
        c3 = quiet(XF.main, ['--model', 'нет/модели', '--envs', 'T_X19_p3', '--out', td])
        c4 = quiet(XF.main, ['fresh', '40'])
    check('ocfeat_extract.main: m = 30, пустая сборка, чужая среда — код ≠ 0; свежо — 0', c1 != 0 and c2 != 0 and c3 != 0 and c4 == 0, f'{c1}, {c2}, {c3}, {c4}')

    # 4. генератор заданий
    with tempfile.TemporaryDirectory() as td:
        f24, f40 = MJ.gen_test(os.path.join(td, 'a'), 24), MJ.gen_test(os.path.join(td, 'b'), 40)
        check('генератор: 7·m + 3 повтора + анализ', len(f24) == 7 * 24 + 4 and len(f40) == 7 * 40 + 4, f'{len(f24)}, {len(f40)}')
        t_files = sorted(p for p in f24 if os.path.basename(p).startswith('ocfeat_test_'))
        txt = open(t_files[0], encoding='utf-8').read()
        d5 = open(sorted(glob.glob(os.path.join(ROOT, 'experiments/2026-11-25_DISTILL-05/jobs/distill05_test_*.sh')))[0], encoding='utf-8').read()
        pip5 = [ln for ln in d5.splitlines() if 'pip install' in ln]
        pipf = [ln for ln in txt.splitlines() if 'pip install' in ln]
        check('извлечение: строки pip — как в test7 DISTILL-05', pip5 == pipf and len(pipf) == 2, str(pipf))
        lines = txt.splitlines()
        i_step = next(i for i, ln in enumerate(lines) if ln.startswith('step() {'))
        std = (lines[0] == '#!/bin/bash' and 'set -euo pipefail' in txt and 'OUT="$(realpath "$1")"' in txt and lines[i_step + 1].startswith('step "копия задания = шаблон" cmp')
               and 'grep -c ^processor /proc/cpuinfo' in txt and 'machine.txt' in txt and 'steps.txt' in txt and "lscpu | grep 'Model name'" in txt
               and txt.index('prereg_hashes_f.py --verify') < txt.index('pip install'))
        check('извлечение: стандарт PREPROMPT §1 (cmp первым, хеши до pip, machine.txt, steps.txt, ядра)', std)
        dry_t = MJ.gen_dry(os.path.join(td, 'c'))[0]
        all_t = [open(p, encoding='utf-8').read() for p in f24 + f40 + [os.path.join(HERE, 'jobs', 'ocfeat_dry.sh'), dry_t]]
        pipe_ok = all('bash -o pipefail -c' in ln for t in all_t for ln in t.splitlines() if ln.startswith('step ') and '|' in ln)
        check('шаги с каналом — bash -o pipefail (ERRORS № 285)', pipe_ok and os.path.basename(dry_t) == 'ocfeat_dry2.sh')
        reps = sorted(os.path.basename(p) for p in f24 if os.path.basename(p).startswith('ocfeat_rep_'))
        exp = sorted(f'ocfeat_rep_{MJ.KEY[nm]}_{env}.sh' for nm, env in MJ.rep_jobs(24))
        tests = {os.path.basename(p).replace('ocfeat_test_', 'ocfeat_rep_') for p in t_files}
        check('повторы: 3, из заданий теста, воспроизводимы (зерно SEED_REP)', reps == exp and len(reps) == 3 and set(reps) <= tests, str(reps))
        sumt = open(os.path.join(td, 'a', 'ocfeat_sum_test.sh'), encoding='utf-8').read()
        order = [sumt.index(s) for s in ('prereg_hashes_f.py --verify', 'tools/test_raw_status.py', 'test_ocfeat.py', 'repcheck',
                                         "merge '$WORK/test' 24 ", 'ocfeat.py test')]
        check('анализ: хеши → замок № 180 → тесты → повторы детерминизма (СТОП до бутстрепа) → сборка m = 24 → анализ B = 10000',
              order == sorted(order) and '--boot 10000' in sumt and 'mktemp -d' in sumt and 'OMP_NUM_THREADS=1' in sumt)
        syn = [subprocess.run(['bash', '-n', p]).returncode for p in (t_files[0], os.path.join(td, 'a', 'ocfeat_sum_test.sh'))]
        syn.append(subprocess.run(['bash', '-n', dry_t]).returncode)
        check('синтаксис bash шаблонов', syn == [0, 0, 0])
        # замок № 205
        ok_real, info_real = MJ.check(os.path.join(HERE, 'jobs'))
        check('замок № 205: шаблоны jobs/ совпадают с генератором', ok_real, str(info_real))
        n_t = len(glob.glob(os.path.join(HERE, 'jobs', 'ocfeat_test_*.sh')))
        n_r = len(glob.glob(os.path.join(HERE, 'jobs', 'ocfeat_rep_*.sh')))
        import ocfeat as FO
        check('jobs/: при m теста — 7·m заданий извлечения, 3 повтора, задание анализа', info_real['m'] == FO.M_TEST and n_t == 7 * info_real['m']
              and n_r == 3 and os.path.exists(os.path.join(HERE, 'jobs', 'ocfeat_sum_test.sh')), f"m {info_real['m']}: извлечения {n_t}, повторов {n_r}")
        jd = os.path.join(td, 'jobs')                      # чистый каталог: прогнанные (вне замка), второй сухой прогон, затем m = 24
        os.makedirs(jd)
        for nm_ in MJ.HAND_MADE:
            shutil.copy(os.path.join(HERE, 'jobs', nm_), jd)
        MJ.gen_dry(jd)
        MJ.gen_test(jd, 24)
        ok24, info24 = MJ.check(jd)
        p = os.path.join(jd, 'ocfeat_dry2.sh')
        with open(p, 'a', encoding='utf-8') as fh:
            fh.write('# правка\n')
        ok_mut, _ = MJ.check(jd)
        os.remove(os.path.join(jd, 'ocfeat_sum_test.sh'))
        ok_stray, info_stray = MJ.check(jd)
        check('замок № 205: m берётся из шаблона анализа; правка шаблона и шаблоны теста без анализа — расхождение', ok24 and info24['m'] == 24
              and not ok_mut and not ok_stray and set(MJ.HAND_MADE) == {'ocfeat_pilot_arch.sh', 'ocfeat_dry.sh'},
              f"m {info24['m']}, лишних без анализа {len(info_stray['extra_in_dir'])}")
        # коды выхода шагов на заглушках
        codes = harness(td, open(os.path.join(td, 'a', 'ocfeat_sum_test.sh'), encoding='utf-8').read(), txt,
                        open(os.path.join(HERE, 'jobs', 'ocfeat_dry2.sh'), encoding='utf-8').read())
        check('коды выхода: провал любого шага анализа, извлечения и сухого прогона — код задания ≠ 0, шаг записан', codes['ok'], str(codes['cases']))

    # 5. хеши регистрации
    with tempfile.TemporaryDirectory() as td:
        lst = [p for p in PH.OWN + PH.RUNS + PH.DEPS + PH.REFS] + [f'{PH.E}/jobs/ocfeat_dry.sh']
        for p in lst:
            os.makedirs(os.path.dirname(os.path.join(td, p)), exist_ok=True)
            open(os.path.join(td, p), 'w').write(p)
        for pat, n in PH.ANSWER_GLOBS.items():
            for i in range(n):
                q = pat.replace('*', f'h{i}', 1).replace('*', '1', 1).replace('answers_*', 'answers_x')
                os.makedirs(os.path.dirname(os.path.join(td, q)), exist_ok=True)
                open(os.path.join(td, q), 'w').write(str(i))
        os.makedirs(os.path.join(td, 'tools'), exist_ok=True)
        row = "    ('OCFEAT-01', 'E1 П1', 'PREREG-OCFEAT-01 §6', 'вероятность', 0.5, None, 'заглушка'),\n"
        open(os.path.join(td, PH.CALIB), 'w', encoding='utf-8').write('ROWS = [\n' + row + ']\n')
        dst = os.path.join(td, 'h.json')
        w = quiet(PH.write, td, dst)
        v0 = quiet(PH.verify, td, dst)
        n_files = len(json.load(open(dst, encoding='utf-8'))['files'])
        open(os.path.join(td, PH.DEPS[0]), 'a').write('правка')
        v1 = quiet(PH.verify, td, dst)
        open(os.path.join(td, PH.DEPS[0]), 'w').write(PH.DEPS[0])
        open(os.path.join(td, PH.CALIB), 'w', encoding='utf-8').write('ROWS = [\n' + row.replace('0.5', '0.6') + ']\n')
        v2 = quiet(PH.verify, td, dst)
        open(os.path.join(td, PH.CALIB), 'w', encoding='utf-8').write('ROWS = [\n' + row + ']\n')
        os.remove(os.path.join(td, PH.OWN[-1]))
        w2 = quiet(PH.write, td, os.path.join(td, 'h2.json'))
        check('хеши: запись и сверка; правка файла, строки калибровки до исхода, нет файла при записи — код 1', w == 0 and v0 == 0 and v1 == 1 and v2 == 1
              and w2 == 1 and n_files == len(lst) + sum(PH.ANSWER_GLOBS.values()), f'файлов {n_files}')
    mods = subprocess.run([sys.executable, '-c', 'import sys, os; sys.path.insert(0, %r); import ocfeat, ocfeat_extract, make_jobs_f, dry_ocfeat; '
                           'print("\\n".join(sorted({os.path.relpath(m.__file__, %r) for m in list(sys.modules.values()) if getattr(m, "__file__", None) '
                           'and os.path.abspath(m.__file__).startswith(%r)})))' % (HERE, ROOT, ROOT)], capture_output=True, text=True, cwd=HERE,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1')).stdout.split()
    extra = [m for m in mods if not m.startswith(PH.E + '/') and m not in PH.DEPS]
    check('хеши: зависимости полны (все загружаемые модули других опытов — в DEPS)', mods and not extra, str(extra))
    real = PH.files()
    check('хеши: в списке реального репозитория 273 файла ответов (35 + 168 + 70)', sum(1 for p in real if '/answers_' in p) == 273)

    # 6. сухой прогон
    with tempfile.TemporaryDirectory() as td:
        root = os.path.join(td, 'g')
        n = len(DR.gen(root, 24))
        m_ok = quiet(XF.main, ['merge', os.path.join(td, 'm'), '24', DR.pattern(root)])
        S = sys.modules['analyze_ocshift']
        d, envs = S.load_new(os.path.join(td, 'm'))
        V = sys.modules['ocdiv']
        names_c, dropped = V.effective_crowd({h['model']: h for h in d['heads']})
        check('сухой прогон: 168 файлов проходят сборку, вторую сверку правды и состав толпы', n == 168 and m_ok == 0 and len(envs) == 24
              and len(names_c) == 7 and not dropped, f'файлов {n}, сред {len(envs)}, толпа {len(names_c)}')
        cases = {}
        for name, prep in (('пустой вход', None), ('нет файла', 'rm'), ('ошибка загрузки', 'err'), ('лишний файл', 'dup'), ('голова дважды на среде', 'dupenv')):
            r2 = os.path.join(td, 'v_' + prep if prep else 'v_empty')
            if prep:
                shutil.copytree(root, r2)
                fs = sorted(glob.glob(os.path.join(DR.pattern(r2), 'answers_*.json')))
                if prep == 'rm':
                    os.remove(fs[0])
                elif prep == 'err':
                    h = json.load(open(fs[0], encoding='utf-8'))
                    json.dump(dict(phase=h['phase'], model=h['model'], envs=h['envs'], error='сбой'), open(fs[0], 'w', encoding='utf-8'))
                elif prep == 'dup':
                    os.makedirs(os.path.join(r2, 'gha_out', 'ocfeat_test_dup_T_X479_p3'))
                    shutil.copy(fs[0], os.path.join(r2, 'gha_out', 'ocfeat_test_dup_T_X479_p3'))
                else:
                    nm = list(MJ.CROWD)[0]
                    a_dir, b_dir = DR.job_dir(r2, nm, e24[0]['name']), DR.job_dir(r2, nm, e24[1]['name'])
                    fa = glob.glob(os.path.join(a_dir, 'answers_*.json'))[0]
                    shutil.rmtree(b_dir)
                    os.makedirs(b_dir)
                    shutil.copy(fa, b_dir)
            else:
                os.makedirs(os.path.join(r2, 'gha_out'))
            cases[name] = quiet(XF.main, ['merge', os.path.join(td, 'm_' + name), '24', DR.pattern(r2)])
        check('сухой прогон: пустой вход, потеря головы, повтор среды — код ≠ 0', all(c != 0 for c in cases.values()), str(cases))
        code = quiet(DR.run_test, os.path.join(td, 't.json'), os.path.join(td, 'm'), os.path.join(td, 'w'), 24, 3, 1, True)
        jt = json.load(open(os.path.join(td, 't.json'), encoding='utf-8'))
        check('сухой прогон: режим test на синтетике идёт (заглушка «длины»), все среды годны', code == 0 and jt['method']['n_valid'] == 24
              and set(jt['verdicts']) == {'П1', 'П2', 'П4'}, str(jt['verdicts']))

    # 7. совет 85: повторы детерминизма — СТОП до бутстрепа; потоки torch
    with tempfile.TemporaryDirectory() as td:
        root40 = os.path.join(td, 'g40')
        DR.gen(root40, 40)
        logs = os.path.join(td, 'logs')
        os.makedirs(logs)
        rc = DR.rep_cases(root40, td, logs, os.path.join(HERE, 'ocfeat_extract.py'))
        check('повторы детерминизма: совпали и сдвиг logp на 1e-5 — код 0; другой ответ, сдвиг logp на 1e-2, 2 из 3, без пары — СТОП',
              all(v['ok'] for v in rc.values()) and len(rc) == 6, str({k: v['code'] for k, v in rc.items()}))
    check('повторы: правило — 3 повтора, ответы (answer, correct, n_tok) 100 %, |Δ logp| ≤ 1e-3; один источник числа повторов',
          XF.REP_N == MJ.REP_N == 3 and XF.REP_COLS == ('answer', 'correct', 'n_tok') and XF.REP_LOGP_TOL == 1e-3 and len(MJ.rep_jobs(40)) == 3)

    class FakeTorch:
        def __init__(self):
            self.n = 16

        def set_num_threads(self, k):
            self.n = int(k)

        def get_num_threads(self):
            return self.n
    ft = FakeTorch()
    n0 = XF.fix_torch_threads(ft)
    ft.set_num_threads(os.cpu_count() or 64)                 # так зовёт ocdiv2_extract.run (стр. 107)
    n1 = ft.get_num_threads()
    n2 = XF.fix_torch_threads(ft)                            # повторный вызов не оборачивает обёртку
    ft.set_num_threads(2)
    src = open(os.path.join(HERE, 'ocfeat_extract.py'), encoding='utf-8').read()
    check('потоки torch: закреплено 4 (вызов из ocdiv2_extract.run не меняет), запись в machine.txt задания', XF.TORCH_THREADS == 4
          and n0 == n1 == n2 == ft.get_num_threads() == 4 and "'machine.txt'" in src and 'torch потоков' in src, f'{n0}, {n1}, {n2}')
    print(f'провалов: {len(FAILS)} {FAILS}')
    return 1 if FAILS else 0


def harness(td, sum_text, ext_text, dry_text):
    """Шаблоны анализа и извлечения в заглушке репозитория: pip — пустой шаг; скрипты — заглушки с заданным кодом. Провал любого шага —
    код задания ≠ 0 и запись в steps.txt; всё в порядке — код 0."""
    base = os.path.join(td, 'harness')
    E = 'experiments/2026-11-30_OCFEAT-01'

    def setup(name, text, codes):
        r = os.path.join(base, name)
        os.makedirs(os.path.join(r, E, 'jobs'), exist_ok=True)
        os.makedirs(os.path.join(r, 'tools'), exist_ok=True)
        os.makedirs(os.path.join(r, 'gha_par'), exist_ok=True)
        os.makedirs(os.path.join(r, 'gha_out', 'run'), exist_ok=True)
        t = re.sub(r'(?m)^python3 -m pip install.*$', 'true  # pip — заглушка', text)
        t = re.sub(r'(?m)^python3 -c "import (torch|numpy).*$', 'echo "версии: заглушка" | tee "$OUT/versions.txt"', t)
        open(os.path.join(r, E, 'jobs', 'job.sh'), 'w', encoding='utf-8').write(t)
        open(os.path.join(r, 'gha_par', 'job.sh'), 'w', encoding='utf-8').write(t)
        stubs = {f'{E}/prereg_hashes_f.py': codes.get('hash', 0), f'{E}/ocfeat_extract.py': codes.get('extract', 0), f'{E}/ocfeat.py': codes.get('test', 0),
                 f'{E}/dry_ocfeat.py': codes.get('dry', 0), 'tools/test_raw_status.py': 0}
        for p, c in stubs.items():
            open(os.path.join(r, p), 'w').write(f'import sys\nprint("заглушка")\nsys.exit({c})\n')
        for p in (f'{E}/test_ocfeat.py', f'{E}/test_extract_f.py'):
            open(os.path.join(r, p), 'w').write(f'print("провалов: {codes.get("tests", 0)} []")\n')
        return r

    def run(name, text, codes):
        r = setup(name, text, codes)
        rc = subprocess.run(['bash', 'gha_par/job.sh', 'gha_out/run'], cwd=r, capture_output=True, text=True,
                            env=dict(os.environ, PATH=os.environ.get('PATH', ''))).returncode
        steps = open(os.path.join(r, 'gha_out', 'run', 'steps.txt'), encoding='utf-8').read() if os.path.exists(os.path.join(r, 'gha_out', 'run', 'steps.txt')) else ''
        return rc, steps
    cases = {}
    for nm, text, codes, want in (('анализ: всё в порядке', sum_text, {}, 0), ('анализ: хеши', sum_text, {'hash': 1}, 1),
                                  ('анализ: тесты', sum_text, {'tests': 1}, 1), ('анализ: сборка или повторы', sum_text, {'extract': 1}, 1),
                                  ('анализ: счёт', sum_text, {'test': 1}, 1), ('извлечение: всё в порядке', ext_text, {}, 0),
                                  ('извлечение: хеши', ext_text, {'hash': 1}, 1), ('извлечение: прогон', ext_text, {'extract': 1}, 1),
                                  ('сухой прогон: всё в порядке', dry_text, {}, 0), ('сухой прогон: тесты', dry_text, {'tests': 1}, 1),
                                  ('сухой прогон: счёт', dry_text, {'dry': 1}, 1)):
        rc, steps = run(nm.replace(':', '').replace(' ', '_'), text, codes)
        cases[nm] = (rc, rc == want if want == 0 else (rc != 0 and 'код 1' in steps))
    return dict(ok=all(v[1] for v in cases.values()), cases={k: v[0] for k, v in cases.items()})


if __name__ == '__main__':
    sys.exit(main())
