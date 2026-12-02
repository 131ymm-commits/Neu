#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCFEAT-01: свежие среды теста (фаза testF) и ответы семи голов на процессоре раннера GitHub Actions; одно задание — одна голова ×
одна среда. DESIGN.md §1.3, §10 (Р3): m сред «тысяч», m = 24 или 40 (выбирает разбор архива); X = 479, 489, … с шагом 10, без X из одних
девяток (первые m); a от 100·X до 100·X + 99, b от 10 до 99, граница 100·(X + 1); подсказка только из ID (p = 3), места с 0, 1100 задач —
как test7 DISTILL-05 (distill05_extract.py, стр. 26).
Среды строит код OCDIV-02 (ocdiv2_extract.env_of), прогон — ocdiv2_extract.run (прибор DISTILL-05: те же версии пакетов, жадный вывод,
answer_logp без изменений), сборка — distill04_extract.merge_d4. Фаза testF вносится в таблицы distill04_extract при импорте, как в
distill05_extract.py (стр. 25–31); зарегистрированный код не меняется. При импорте в таблице фазы — все 40 X: задачи среды задаёт её X,
и задание извлечения от m не зависит. Сборка задаёт m (set_m): в ней ровно m сред и 7·m файлов ответов — иначе СТОП.
Замок свежести (check_fresh): X нет ни в одной прежней фазе (used_x — таблицы кодов извлечения OCDIV-02/03/04, DISTILL-02/04/05 и их
списки занятых X); X не из одних девяток (это «длина»); ни одно a свежих сред не лежит в прежних диапазонах a — ни в диапазонах
прежних X, ни в диапазонах старых опытов (OLD_A_RANGES: их коды при импорте запускают прогон, константы сверяет тест по тексту).
Диапазоны a разных X не пересекаются, поэтому пара (a, b) свежей среды не может совпасть ни с одной прежней (тест проверяет и прямо).
  python3 ocfeat_extract.py --model REPO [--revision REV] --envs NAME,... --out DIR [--bs 16] [--limit N]
  python3 ocfeat_extract.py merge ВЫХОД 24|40 ШАБЛОН_ПАПОК...      — сборка (сверка задач, ключей, подсказки, ревизий; СТОП)
  python3 ocfeat_extract.py repcheck ВЫХОД.json [КОРЕНЬ_gha_out]  — повторы против основных заданий (детерминизм; несовпадение — СТОП)
  python3 ocfeat_extract.py fresh 24|40                           — замок свежести и список сред
В лог задания точность и счёт ответов не пишутся (замок ERRORS № 180): только время по средам. main всегда возвращает код выхода
(ERRORS № 233)."""
import argparse
import glob
import json
import os
import sys
import time

X_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(X_DIR))
EXP = os.path.join(ROOT, 'experiments')
for _d in ('2026-11-18_OCDIV-04', '2026-11-18_DISTILL-02', '2026-11-25_DISTILL-05'):
    sys.path.insert(0, os.path.join(EXP, _d))
import distill05_extract as X5  # noqa: E402   DISTILL-05: test7, pilot7; через него distill04_extract (X4) и ocdiv2_extract (X2)
import distill02_extract as XD  # noqa: E402   DISTILL-02: test5, new5
import ocdiv4_extract as XO4  # noqa: E402   OCDIV-04: pilot3, test3

X4 = X5.X4
X2 = X4.X2
PHASE = 'testF'
M_CHOICES = (24, 40)
X_START, X_STEP = 479, 10
N_TASKS = 1100
N_HEADS = 7
# совет 85, п. 10: число потоков torch закреплено и пишется в machine.txt задания. ocdiv2_extract.run (стр. 107) ставит
# os.cpu_count() — у раннеров GitHub это 4 (machine.txt разбора архива и сухого прогона), то есть прибор DISTILL-05 тот же.
TORCH_THREADS = 4
# совет 85, п. 10: повторы детерминизма — СТОП до бутстрепа. Ответы (answer, correct, n_tok) — совпадение 100 %; logp побайтно между
# разными процессорами не совпадает (DISTILL-05: доля равных logp 0 и 0,0009; OCDIV-02…04: наибольшая |Δ logp| 1,49·10⁻⁴ при ответах
# 100 %, 7 сравнений) — поэтому для logp допуск REP_LOGP_TOL, около 7 таких расхождений.
REP_N = 3
REP_COLS = ('answer', 'correct', 'n_tok')
REP_LOGP_TOL = 1e-3
# диапазоны a старых опытов (до сред вида a ∈ [100·X, 100·X + 99] с таблицами фаз); источник — файл и строки, тест сверяет по тексту
OLD_A_RANGES = {'OCGEO-01 ocgeo_extract_test.py:64 (a от 10 до 99)': (10, 99),
                'OCCOR-01 occor_extract.py:56 (A_RANGE)': (100, 199),
                'OCMIX-01 ocmix_extract.py:55 (A_RANGE)': (200, 299),
                'OCREP-01 ocrep_extract.py:55 (A_RANGE)': (300, 399),
                'OCSHIFT-01 ocshift_extract.py:55, 85 (X = 4…8 и блок сверки 300…399)': (300, 899),
                'OCPOST-01 ocpost_extract.py:53, 85 (X = 4…8 и блок сверки 300…399)': (300, 899),
                'OCDIV-01 ocdiv_extract.py:57 (мини-пилот X = 3)': (300, 399)}


def test_x(m):
    """X свежих сред: 479, 489, … с шагом 10, без X из одних девяток; первые m (24 или 40)."""
    if int(m) not in M_CHOICES:
        raise ValueError(f'm = {m}: допустимо только {M_CHOICES}')
    return tuple(x for x in range(X_START, 10 ** 4, X_STEP) if set(str(x)) != {'9'})[:int(m)]


X_ALL = test_x(max(M_CHOICES))
X4.PHASES6[PHASE] = dict(p=3, n=N_TASKS, start=0, prompt='id')        # как test7 DISTILL-05 (distill05_extract.py, стр. 26)
X4.FAMILIES6[PHASE] = {'thousands': X_ALL}


def set_m(m):
    """Таблица фазы — первые m X (для сборки и анализа)."""
    X4.FAMILIES6[PHASE] = {'thousands': test_x(m)}
    return X4.FAMILIES6[PHASE]['thousands']


def envs_f(m=None):
    """Среды фазы testF (ocdiv2_extract.env_of через distill04_extract.envs_d4); m — первые m, None — текущая таблица."""
    if m is not None:
        set_m(m)
    return X4.envs_d4(PHASE)


def used_x():
    """X всех прежних фаз сред вида a ∈ [100·X, 100·X + 99] (у «тысяч» и «длины» одна формула диапазона a) → источники.
    OCDIV-03 и KAGGLE-01 брали фазы OCDIV-02 (их X — в ocdiv2_extract.FAMILIES)."""
    xs = {}

    def add(src, vals):
        for x in vals:
            xs.setdefault(int(x), set()).add(src)
    for fam, f in X2.FAMILIES.items():
        add(f'ocdiv2_extract.FAMILIES[{fam}]', f['X'])
    for fam, v in XO4.FAMILIES4.items():
        add(f'ocdiv4_extract.FAMILIES4[{fam}]', v)
    for ph, fams in XD.FAMILIES5.items():
        for fam, v in fams.items():
            add(f'distill02_extract.FAMILIES5[{ph}][{fam}]', v)
    for ph, fams in X4.FAMILIES6.items():
        if ph != PHASE:
            for fam, v in fams.items():
                add(f'distill04_extract.FAMILIES6[{ph}][{fam}]', v)
    add('distill04_extract.USED_THOUSANDS_X', X4.USED_THOUSANDS_X)
    add('distill05_extract.USED_X', X5.USED_X)
    add('distill05_extract.TEST7_X', X5.TEST7_X)
    add('distill05_extract.PILOT7_X', X5.PILOT7_X)
    return xs


def check_fresh(xs):
    """Замок свежести: список нарушений (пустой — свежо)."""
    bad, used = [], used_x()
    if len(set(xs)) != len(xs):
        bad.append('X повторяются')
    for x in xs:
        if x in used:
            bad.append(f'X = {x} уже был: {sorted(used[x])}')
        if set(str(x)) == {'9'}:
            bad.append(f'X = {x} из одних девяток — это среда «длины»')
        lo, hi = 100 * x, 100 * x + 99
        for ux in used:
            if not (hi < 100 * ux or lo > 100 * ux + 99):
                bad.append(f'a свежей X = {x} пересекает a прежней X = {ux}')
        for src, (a0, a1) in OLD_A_RANGES.items():
            if not (hi < a0 or lo > a1):
                bad.append(f'a свежей X = {x} пересекает a старого опыта: {src}')
    return bad


# ───────────── извлечение (прибор DISTILL-05)
def fix_torch_threads(torch, n=TORCH_THREADS):
    """Закрепить число потоков torch (совет 85, п. 10): ocdiv2_extract.run зовёт torch.set_num_threads(os.cpu_count() or 4) —
    зарегистрированный код не меняется, вызов в этом процессе ставит n. Возвращает число потоков после закрепления."""
    orig = getattr(torch.set_num_threads, '_ocfeat_orig', torch.set_num_threads)

    def fixed(_k):
        orig(n)
    fixed._ocfeat_orig = orig
    torch.set_num_threads = fixed
    orig(n)
    return torch.get_num_threads()


def extract(argv):
    ap = argparse.ArgumentParser(description='OCFEAT-01: ответы одной головы на средах фазы testF')
    ap.add_argument('--model', required=True)
    ap.add_argument('--revision', default='main')
    ap.add_argument('--envs', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--bs', type=int, default=16)
    ap.add_argument('--limit', type=int, default=0, help='только для сухого прогона: первые N задач каждой среды')
    a = ap.parse_args(argv)
    bad = check_fresh(X_ALL)
    if bad:
        print('СТОП: замок свежести —', bad, flush=True)
        return 1
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()

    def log(*x):
        print(f'[{time.time() - t0:7.1f} с]', *x, flush=True)
    envs = X4.env_by_name(PHASE, a.envs.split(','))
    if a.limit:
        envs = [dict(e, problems=e['problems'][:a.limit], idx=e['idx'][:a.limit]) for e in envs]
    log('фаза', PHASE, '| сред', len(envs), '| задач', sum(len(e['problems']) for e in envs))
    dst = os.path.join(a.out, f"answers_{a.model.split('/')[-1]}.json")
    res = dict(experiment='OCFEAT-01', phase=PHASE, model=a.model, limit=a.limit,
               envs=[dict(name=e['name'], family=e['family'], X=e['X'], p=e['p'], max_new=e['max_new'], n=len(e['problems']), idx=e['idx'],
                          keys=[[q['a'], q['b']] for q in e['problems']], prompt_sha256=X2.DX.prompt_sha(e['prompt_head'])) for e in envs])
    mach = os.path.join(a.out, 'machine.txt')
    try:
        import torch                             # только в задании извлечения: сборка, сверка повторов и тесты идут без torch
        nt = fix_torch_threads(torch)
        with open(mach, 'a', encoding='utf-8') as fh:
            fh.write(f'torch потоков: {nt} (закреплено {TORCH_THREADS}; os.cpu_count() = {os.cpu_count()})\n')
        res.update(X2.run(a.model, a.revision, envs, a.bs, log))
        with open(mach, 'a', encoding='utf-8') as fh:
            fh.write(f'torch потоков после прогона: {torch.get_num_threads()}\n')
    except Exception as e:                       # не загрузилась или упала — записываем, задание не валим (как в DISTILL-02/04/05)
        res['error'] = f'{type(e).__name__}: {str(e)[:500]}'
        log('ОШИБКА', res['error'])
    with open(dst, 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False)
    log('записано', dst)
    return 0


# ───────────── сборка и повторы (в задании анализа)
def merge(out_dir, m, patterns):
    """Сборка m сред фазы testF: файлов ответов ровно 7·m (иначе СТОП: потеря головы или лишний файл); замок свежести; затем
    distill04_extract.merge_d4 (ocdiv2.merge: номера задач, ключи (a, b), sha256 подсказки, ревизии, повтор среды — СТОП); ошибки
    загрузки голов — СТОП."""
    xs = set_m(m)
    bad = check_fresh(xs)
    if bad:
        print('СТОП: замок свежести —', bad, flush=True)
        return 1
    dirs = sorted(set(d for pat in patterns for d in glob.glob(pat) if os.path.isdir(d)))
    files = [f for d in dirs for f in sorted(glob.glob(os.path.join(d, 'answers_*.json')))]
    if len(files) != N_HEADS * len(xs):
        print(f'СТОП: файлов ответов {len(files)}, нужно {N_HEADS * len(xs)} (7 голов × {len(xs)} сред)', flush=True)
        return 1
    d = X4.merge_d4(out_dir, PHASE, 'thousands', dirs)
    if d['head_errors'] or len(d['heads']) != N_HEADS:
        print(f"СТОП: голов в сборке {len(d['heads'])} из {N_HEADS}, ошибок {d['head_errors']}", flush=True)
        return 1
    return 0


def repcheck(dst, root=None):
    """Повторы ocfeat_rep_* против ocfeat_test_* той же головы и среды (rep_check_d4.compare) — в задании анализа до сборки и бутстрепа.
    СТОП (код 1; совет 85, п. 10), если повторов не REP_N, у повтора нет пары или общей среды, среды пары расходятся, доля совпавших
    ответов (REP_COLS) меньше 1 или наибольшая |Δ logp| больше REP_LOGP_TOL. Перезапуск анализа — только по решению, записанному в RUNS."""
    sys.path.insert(0, os.path.join(EXP, '2026-11-19_DISTILL-04'))
    import rep_check_d4 as R
    root = root or os.path.join(ROOT, 'gha_out')
    out, stop = {}, []
    reps = sorted(glob.glob(os.path.join(root, 'ocfeat_rep_*')))
    if len(reps) != REP_N:
        stop.append(f'повторов {len(reps)}, нужно {REP_N}')
    for rd in reps:
        name = os.path.basename(rd)
        td = os.path.join(root, name.replace('ocfeat_rep_', 'ocfeat_test_', 1))
        rc, tc = R.cols_of(rd), (R.cols_of(td) if os.path.isdir(td) else {})
        envs = sorted(set(rc) & set(tc))
        dl, cols = {}, {}
        for e in envs:
            pairs = [(x, y) for x, y in zip(rc[e].get('logp') or [], tc[e].get('logp') or []) if x is not None and y is not None]
            dl[e] = max((abs(x - y) for x, y in pairs), default=None)
            cols[e] = R.compare(rc[e], tc[e])
            bad = [k for k in REP_COLS if (cols[e].get(k) or {}).get('equal_share') != 1.0]
            if bad:
                stop.append(f'{name} {e}: ответы не совпали ({bad})')
            if dl[e] is not None and dl[e] > REP_LOGP_TOL:
                stop.append(f'{name} {e}: |Δ logp| {dl[e]:.3g} > {REP_LOGP_TOL}')
        missing = sorted(set(rc) ^ set(tc))
        if not envs or missing:
            stop.append(f'{name}: общих сред {len(envs)}, расходятся {missing} (пара {os.path.basename(td)})')
        out[name] = dict(test_job=os.path.basename(td), envs=envs, columns=cols, max_abs_dlogp=dl, missing=missing)
        print(name, '|', {e: {k: v['equal_share'] for k, v in cols[e].items()} for e in envs}, '| |Δ logp| ≤', dl, flush=True)
    with open(dst, 'w', encoding='utf-8') as fh:
        json.dump(dict(jobs=out, n_jobs=len(out), stop=stop, ok=not stop, rule=dict(n=REP_N, cols=REP_COLS, logp_tol=REP_LOGP_TOL)), fh,
                  ensure_ascii=False, indent=1)
    if stop:
        print('СТОП: повторы детерминизма не совпали —', stop, flush=True)
        return 1
    print(f'повторы: совпали ({len(out)} из {REP_N}; ответы — 100 %, |Δ logp| ≤ {REP_LOGP_TOL})', flush=True)
    return 0


def main(argv=None):
    a = sys.argv[1:] if argv is None else list(argv)
    try:
        if a and a[0] == 'merge':
            if len(a) < 4:
                print(__doc__)
                return 2
            return merge(a[1], int(a[2]), a[3:])
        if a and a[0] == 'repcheck':
            return repcheck(a[1], a[2] if len(a) > 2 else None)
        if a and a[0] == 'fresh':
            xs = test_x(int(a[1]))
            bad = check_fresh(xs)
            print(f'фаза {PHASE}: m = {len(xs)}, X = {xs[0]}…{xs[-1]}; нарушений замка: {len(bad)}', bad or '')
            return 1 if bad else 0
        return extract(a)
    except SystemExit as e:                      # СТОП зарегистрированного кода (ocdiv2.merge, env_by_name) и argparse — код ≠ 0
        if e.code not in (None, 0):
            print(e.code if isinstance(e.code, str) else f'код {e.code}', flush=True)
            return e.code if isinstance(e.code, int) else 1
        return 0
    except ValueError as e:
        print('СТОП:', e, flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
