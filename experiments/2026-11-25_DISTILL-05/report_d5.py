#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05: отчёт из вывода анализа теста (gha_out/distill05_sum_test/) — все числа подставляются из json (ERRORS № 200, 226).
Чтения, тексты утверждений, ожидания и веса — по PREREG §5, §6, §11 (регистрация a81322f6). Описательные срезы PREREG §4 (попарные
разности s1(OLMo) − s1(h), Р2 без каждой головы контраста, доли масштабов по головам) — из долей test.json; код анализа не меняется.
Пишет REPORT-DISTILL-05.md и report_view_d5.json (выборка для ledger.py audit).
  python3 report_d5.py [--out DIR] [--dest DIR] [--council docs/council/….json]
--out — папка вывода анализа (по умолчанию gha_out/distill05_sum_test); --dest — куда писать отчёт (по умолчанию папка опыта;
для проверки на выводе сухого прогона — временная папка)."""
import glob
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SHORT = {'Falcon3-1B-Instruct': 'Falcon 1B', 'OLMo-2-0425-1B-Instruct': 'OLMo 1B', 'Qwen2.5-0.5B-Instruct': 'Qwen 0,5B',
         'Qwen2.5-1.5B-Instruct': 'Qwen 1,5B', 'SmolLM2-1.7B-Instruct': 'SmolLM 1,7B', 'SmolLM2-360M-Instruct': 'SmolLM 360M',
         'TinyLlama-1.1B-Chat-v1.0': 'TinyLlama 1,1B'}
OLMO = 'OLMo-2-0425-1B-Instruct'
CLAIM_R1, CLAIM_R2 = 'C-111', 'C-112'      # правило общей нумерации: наибольший номер по всем веткам на 30.11.2026 — C-110
DECIDED = ('больше', 'меньше')


def r(x, n=4, sign=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return '—'
    s = f'{x:+.{n}f}' if sign else f'{x:.{n}f}'
    return s.replace('-', '−').replace('.', ',')


def fin(x):
    return isinstance(x, (int, float)) and np.isfinite(x)


def tstat(x):
    x = np.asarray(x, float)
    if len(x) < 2 or x.std(ddof=1) == 0:
        return None
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def desc(xs):
    """Описательная сводка ряда по средам: число сред, среднее, наименьшее, наибольшее, сред с плюсом, t по средам."""
    xs = [float(x) for x in xs if fin(x)]
    if not xs:
        return dict(m=0)
    return dict(m=len(xs), mean=float(np.mean(xs)), lo=min(xs), hi=max(xs), n_pos=sum(x > 0 for x in xs), t=tstat(xs))


def main(a):
    out = a[a.index('--out') + 1] if '--out' in a else os.path.join(ROOT, 'gha_out', 'distill05_sum_test')
    dest = a[a.index('--dest') + 1] if '--dest' in a else HERE
    T = json.load(open(os.path.join(out, 'test.json'), encoding='utf-8'))
    E = json.load(open(os.path.join(HERE, 'expect_d5.json'), encoding='utf-8'))
    rep = json.load(open(os.path.join(out, 'rep.json'), encoding='utf-8'))
    det = open(os.path.join(out, 'det.txt'), encoding='utf-8').read().strip()
    hashes = open(os.path.join(out, 'hashes.log'), encoding='utf-8').read().strip().splitlines()
    tests = [x for x in open(os.path.join(out, 'tests.log'), encoding='utf-8').read().strip().splitlines() if x.startswith('провалов')]
    tm = open(os.path.join(out, 'time.log'), encoding='utf-8').read().strip()
    R, envs, D = T['rules'], T['envs'], T['decisive']
    names = sorted(envs)
    ER = E['variants'][D]['rules']
    sesoi = E['sesoi']
    keyO = f'Р1:{OLMO}'
    heads = [h for h in SHORT if f'Р1:{h}' in R[D]]
    six = [h for h in heads if h != OLMO]
    cset = list(T['contrast_set'])
    p1, p2 = R[D][keyO], R[D]['Р2']
    v1, v2 = p1['verdict'], p2['verdict']
    assert p1['active'] and p2['active'], 'решающие правила не помечены активными: константы PREREG не совпали'
    n_jobs = (len(glob.glob(os.path.join(ROOT, 'gha_out', 'distill05_test_*'))), len(glob.glob(os.path.join(ROOT, 'gha_out', 'distill05_rep_*'))))
    raw_last = open(os.path.join(HERE, 'raw_status_d5.txt'), encoding='utf-8').read().strip().splitlines()[-1]   # итог tools/raw_status.py
    hnum = [int(re.search(r'\((\d+) файлов\)', x).group(1)) for x in hashes if 'совпало' in x]
    fails = [int(re.search(r'провалов: (\d+)', x).group(1)) for x in tests]
    # вес Р2 при меньшем числе сред (PREREG §11, ограничения): вес при m по архиву из лога разбора пилота 3 — нижняя граница
    p3log = open(os.path.join(ROOT, 'gha_out', 'distill05_p3sum3', 'prereg_numbers.log'), encoding='utf-8').read()
    m_arch = re.search(r'Р2 \(контраст\): ожидаемых сред теста по архиву (\d+)\n\s+при m = \d+: решающая при SESOI ([\d,]+) и ([\d,]+); вес ([\d,]+) бит', p3log)
    arch = dict(m=int(m_arch.group(1)), power=float(m_arch.group(3).replace(',', '.')), bits=float(m_arch.group(4).replace(',', '.')))
    L = []
    w = L.append

    w('# DISTILL-05 «ТОКЕН-ОПЕРАТОРЫ» — отчёт')
    w('')
    w(f'PREREG — регистрация a81322f6 (`PREREG-DISTILL-05.md`). Тест — коммит запуска af3d2714: {sum(n_jobs)} заданий извлечения на GitHub Actions '
      f'({n_jobs[0]} — 7 голов × 24 среды, {n_jobs[1]} — повторы). Анализ — коммит запуска 591d09c0, вывод `gha_out/distill05_sum_test/`. '
      'Числа ниже подставляет `report_d5.py` из `test.json`, `rep.json` и `expect_d5.json`; сверка чисел — `ledger.py audit` (лог `ledger_audit_d5.log`).')
    w('')
    w(f'- Ход прогона (30.11.2026, UTC): тест — с 04:48 до 07:33 (уведомление GitHub о завершении); анализ — 18:28. Между ними сессия стояла на '
      f'пятичасовом лимите использования (ходы 06:42 и 07:33 остановились на лимите). До анализа сырой вывод смотрелся только через '
      f'`tools/raw_status.py` (`raw_status_d5.txt`): {raw_last}; одна ревизия на модель, один набор версий. Повторов заданий не было.')
    w('')

    # ---------- 1. итог ----------
    w('## 1. Итог')
    w('')
    w('| правило | мера | статус | сред | среднее | интервал M4 | t по средам (порог) | вердикт |')
    w('|---|---|---|---|---|---|---|---|')
    for key, lab, meas in ((keyO, 'Р1 OLMo 1B', 'Δ1\\* = s1 − s10'), ('Р2', 'Р2 (контраст)', 'C1\\*')):
        e = R[D][key]
        w(f"| {lab} | {meas} | решающее, уровень {r(e['level'], 4)} на сторону | {e['m']} | {r(e['mean'], 4, True)} | "
          f"[{r(e['ci'][0], 4, True)}; {r(e['ci'][1], 4, True)}] | {r(e['t'], 2, True)} ({r(e['crit'], 2)}) | **{e['verdict']}** |")
    w('')
    w(f"Слой — задачи без переноса в разряды десятков и сотен; s1 и s10 — доли смещений масштаба 1 и 10 среди «прочих» ответов головы. "
      f"C1\\* = s1(OLMo) − среднее s1 трёх голов контраста ({', '.join(SHORT[h] for h in cset)}). "
      f"Ложный решающий вердикт в серии — не больше {r(2 * 2 * T['level'], 4)} (2 правила × 2 стороны × {r(T['level'], 4)}; PREREG §7).")
    w('')
    big1 = fin(p1.get('mean')) and abs(p1['mean']) >= sesoi['Р1']
    big2 = fin(p2.get('mean')) and abs(p2['mean']) >= sesoi['Р2']
    read1 = {'меньше': 'смещения масштаба 10 (единицы верны, десятки нет) встречаются чаще смещений масштаба 1. Предсказание механизма для второго '
                      'куска (±k, то есть масштаб 1) не подтвердилось.',
             'больше': 'на слое, где первый кусок копируется, у OLMo смещения масштаба 1 встречаются чаще смещений масштаба 10. Согласно с механизмом '
                       '«соседний кусок по значению» для второго куска это только вместе с Р2 «больше»; иначе специфичность для OLMo не показана.'}
    w(f"**Чтение Р1 OLMo (PREREG §5):** {read1.get(v1, 'только по части А — в среднем этих сред, на новые среды не переносится; 0 бит.' if v1.startswith('в среднем') else '«не решено» — 0 бит.')}")
    if v1 in DECIDED:
        w(f"- Величина: |Δ1\\*| = {r(abs(p1['mean']), 4)} {'≥' if big1 else '<'} SESOI {r(sesoi['Р1'], 2)} → "
          f"{'«преобладают»' if big1 else '«чаще …, разница меньше SESOI»'} (PREREG §5).")
    read2 = {'больше': 'доля масштаба 1 у OLMo выше средней доли трёх голов контраста.',
             'меньше': 'доля масштаба 1 у OLMo ниже средней доли трёх голов контраста, то есть в сторону, обратную механизму.'}
    w(f"**Чтение Р2 (PREREG §5):** {read2.get(v2, 'только по части А — в среднем этих сред, на новые среды не переносится; 0 бит.' if v2.startswith('в среднем') else '«не решено» — 0 бит.')} "
      'О нарезке чисел Р2 ничего не говорит (повтор 3 критика, Н2; попарные разности с двумя другими головами с цифрами по одной — §4). '
      'Объяснение не проверялось.')
    if v2 in DECIDED:
        w(f"- Величина: |C1\\*| = {r(abs(p2['mean']), 4)} {'≥' if big2 else '<'} SESOI {r(sesoi['Р2'], 2)}"
          f"{'' if big2 else ' → оговорка «разница меньше SESOI»'}.")
    w('')

    # ---------- 2. контроли ----------
    w('## 2. Шесть голов с цифрами по одной (описательно; уровень 0,0025 / 6 на сторону; PREREG §5)')
    w('')
    w('| голова | сред | среднее Δ1\\* | интервал M4 | t по средам (порог) | вердикт |')
    w('|---|---|---|---|---|---|')
    ctl = {}
    for h in six:
        e = R[D][f'Р1:{h}']
        ctl[h] = e
        ci = e.get('ci') or [None, None]
        w(f"| {SHORT[h]} | {e.get('m')} | {r(e.get('mean'), 4, True)} | [{r(ci[0], 4, True)}; {r(ci[1], 4, True)}] | "
          f"{r(e.get('t'), 2, True)} ({r(e.get('crit'), 2)}) | {e['verdict']} |")
    w('')
    w('Чтение контроля: «больше» — у головы смещения масштаба 1 чаще смещений масштаба 10; «меньше» — реже. Объяснение не проверялось.')
    w('')

    # ---------- 3. точки сред ----------
    w('## 3. Точки сред решающей меры (Δ1\\* на слое; «—» — меньше 30 «прочих»)')
    w('')
    w('| среда | задач слоя | ' + ' | '.join(SHORT[h] for h in heads) + ' | Р2 |')
    w('|---|---|' + '---|' * (len(heads) + 1))
    for n in names:
        q = envs[n][D]
        w(f"| {n} | {q['n']} | " + ' | '.join(r(q['delta'].get(h), 3, True) for h in heads) + f" | {r(q['contrast'], 3, True)} |")
    w('')

    # ---------- 4. описательно ----------
    w('## 4. Описательно (вердиктов не меняет; 0 бит)')
    w('')
    w('**Вторые чтения на тех же 24 средах** (PREREG §4: `star` — Δ\\* = s100 − s10 на слое; `old1`, `old` — Δ1 и Δ по всем пятизначным суммам, '
      'направление их смещения не определено; `all` — по всем неверным числовым ответам):')
    w('')
    w('| мера | Р1 OLMo: вердикт (среднее) | Р2: вердикт (среднее) | шесть голов: «больше» / «меньше» / прочие |')
    w('|---|---|---|---|')
    second = {}
    for var in ('star', 'old1', 'old', 'all'):
        o, c = R[var][keyO], R[var]['Р2']
        vs = [R[var][f'Р1:{h}']['verdict'] for h in six]
        cnt = (sum(v == 'больше' for v in vs), sum(v == 'меньше' for v in vs), sum(v not in DECIDED for v in vs))
        second[var] = dict(olmo=dict(verdict=o['verdict'], mean=o.get('mean')), r2=dict(verdict=c['verdict'], mean=c.get('mean')), six=cnt)
        w(f"| `{var}` | {o['verdict']} ({r(o.get('mean'), 4, True)}) | {c['verdict']} ({r(c.get('mean'), 4, True)}) | {cnt[0]} / {cnt[1]} / {cnt[2]} |")
    w('')
    P8 = T['rules_plan8']
    p8 = {var: {k: P8[var][k] for k in (keyO, 'Р2')} for var in P8}
    same8 = p8[D][keyO]['verdict'] == v1 and p8[D]['Р2']['verdict'] == v2
    w(f"**План из 8 сред** (X = 119 … 209; `rules_plan8`; изменило ли отступление вывод — PREREG §8 п. 8): Δ1\\* OLMo — «{p8[D][keyO]['verdict']}» "
      f"(среднее {r(p8[D][keyO].get('mean'), 4, True)}, сред {p8[D][keyO].get('m')}), Р2 — «{p8[D]['Р2']['verdict']}» (среднее {r(p8[D]['Р2'].get('mean'), 4, True)}, "
      f"сред {p8[D]['Р2'].get('m')}). Вердикты на 8 средах {'те же, что на 24' if same8 else 'не те же, что на 24'}. Но по пилоту 3 при плане из 8 сред "
      'оба правила были бы описательными (мощность ниже 0,2; PREREG §8 п. 8): решающий статус теста — следствие отступления от совета 80.')
    w('')
    # попарные разности s1(OLMo) − s1(h) и Р2 без каждой головы контраста — из долей test.json (PREREG §4)
    def s1(n, h):
        sh = envs[n][D]['shares'].get(h) or {}
        return sh.get('0') if (sh.get('n_other') or 0) >= T['min_other'] else None
    pair = {}
    for h in six:
        pair[h] = desc([s1(n, OLMO) - s1(n, h) for n in names if s1(n, OLMO) is not None and s1(n, h) is not None])
    w('**Попарные разности s1(OLMo) − s1(h)** на слое (среды, где обе головы определены; интервалов нет — повторы бутстрепа по головам в json не сохраняются):')
    w('')
    w('| голова h | сред | среднее | от … до | сред с плюсом | t по средам |')
    w('|---|---|---|---|---|---|')
    for h in six:
        x = pair[h]
        w(f"| {SHORT[h]}{' (контраст)' if h in cset else ''} | {x['m']} | {r(x.get('mean'), 4, True)} | {r(x.get('lo'), 3, True)} … {r(x.get('hi'), 3, True)} | "
          f"{x.get('n_pos', '—')} | {r(x.get('t'), 2, True)} |")
    w('')
    drop = {}
    for h in cset:
        rest = [g for g in cset if g != h]
        xs = [s1(n, OLMO) - float(np.mean([s1(n, g) for g in rest])) for n in names
              if s1(n, OLMO) is not None and all(s1(n, g) is not None for g in rest)]
        drop[h] = desc(xs)
    w('**Р2 без каждой головы контраста** (C1\\* с двумя оставшимися головами): ' + '; '.join(
        f"без {SHORT[h]} — среднее {r(x.get('mean'), 4, True)} по {x['m']} средам, t {r(x.get('t'), 2, True)}" for h, x in drop.items()) + '.')
    w('')
    # чтение попарных разностей — только числа, без причины (PREREG §5: «О нарезке чисел Р2 ничего не говорит»)
    near = [h for h in six if h not in cset and pair[h]['m'] >= 2 and abs(pair[h]['mean']) < sesoi['Р2']]
    neg_c = [h for h in cset if pair[h]['m'] >= 2 and pair[h]['mean'] < 0]
    w('- Описательно: у голов с цифрами по одной вне контраста s1 близка к s1 OLMo — ' + (', '.join(
        f"{SHORT[h]} {r(pair[h]['mean'], 4, True)} по {pair[h]['m']} средам" for h in near) if near else 'таких нет') +
      ' (|разность| меньше 0,10); ниже s1 у OLMo, чем у ' + (', '.join(f"{SHORT[h]} ({r(pair[h]['mean'], 4, True)})" for h in neg_c) if neg_c else '—') +
      '. Р2 «ниже» держится на составе контраста, а не отличает OLMo от всех голов с цифрами по одной. Объяснение не проверялось.'
      if v2 == 'меньше' else '- Описательно: см. таблицу попарных разностей. Объяснение не проверялось.')
    w('')
    # доли масштабов по головам
    def share_rows(var):
        res = {}
        for h in heads:
            ok = [envs[n][var]['shares'][h] for n in names if (envs[n][var]['shares'].get(h) or {}).get('n_other', 0) >= T['min_other']]
            res[h] = dict(m=len(ok), n_other=int(sum(envs[n][var]['shares'][h]['n_other'] for n in names)),
                          **{k: (float(np.mean([s[k] for s in ok])) if ok else None) for k in ('0', '1', '2', 'ge3')})
        return res
    sh_str, sh_all = share_rows(D), share_rows('old1')
    w('**Доли масштабов среди «прочих»** (среднее по средам, где у головы не меньше 30 «прочих»):')
    w('')
    w('| голова | слой: сред | «прочих» всего | s1 | s10 | s100 | ≥ 1000 | все пятизначные: s1 | s10 | s100 | ≥ 1000 |')
    w('|---|---|---|---|---|---|---|---|---|---|---|')
    for h in heads:
        a_, b_ = sh_str[h], sh_all[h]
        w(f"| {SHORT[h]} | {a_['m']} | {a_['n_other']} | {r(a_['0'], 3)} | {r(a_['1'], 3)} | {r(a_['2'], 3)} | {r(a_['ge3'], 3)} | "
          f"{r(b_['0'], 3)} | {r(b_['1'], 3)} | {r(b_['2'], 3)} | {r(b_['ge3'], 3)} |")
    w('')
    # сверка с пилотом 3 и пределы веса (PREREG §11)
    chk = {}
    for key, lab in ((keyO, 'Р1 OLMo'), ('Р2', 'Р2')):
        e, x = R[D][key], ER[key]
        pts = np.array([v for v in e['by_env'].values()], float)
        sdx = float(pts.std(ddof=1))
        tau2 = sdx ** 2 - e['m'] * e['boot_sd'] ** 2
        chk[key] = dict(mean=e['mean'], mu_pilot=x['mu'], sd_points=sdx, tau_test=float(np.sqrt(max(tau2, 0.0))), tau_pilot=x['tau'],
                        tau_hi=x['tau_hi'], m=e['m'], m_eff=x['m_eff'])
    w('**Сверка с пилотом 3 и пределы веса** (PREREG §11; τ теста — √(разброс точек сред − m · ст. откл.² повторов среднего), описательно):')
    w('')
    w('| правило | среднее теста | μ пилота 3 | ст. откл. точек сред | τ теста | τ пилота (верхняя) | сред теста / ожидалось |')
    w('|---|---|---|---|---|---|---|')
    for key, lab in ((keyO, 'Р1 OLMo'), ('Р2', 'Р2')):
        c = chk[key]
        w(f"| {lab} | {r(c['mean'], 4, True)} | {r(c['mu_pilot'], 4, True)} | {r(c['sd_points'], 4)} | {r(c['tau_test'], 4)} | "
          f"{r(c['tau_pilot'], 4)} ({r(c['tau_hi'], 4)}) | {c['m']} / {c['m_eff']} |")
    w('')
    for key, lab in ((keyO, 'Р1 OLMo'), ('Р2', 'Р2')):
        c = chk[key]
        w(f"- {lab}: τ теста {'не больше' if c['tau_test'] <= c['tau_hi'] else 'больше'} верхней границы пилота 3"
          f"{'' if c['tau_test'] <= c['tau_hi'] else ' — вес завышен (ограничение §11)'}; сред теста {'не меньше' if c['m'] >= c['m_eff'] else 'меньше'} ожидаемых"
          f"{'' if c['m'] >= c['m_eff'] else ' — вес меньше записанного (ограничение §11)'}.")
    w('')
    # повторы извлечения, детерминизм, хеши, тесты
    repv = {job: {env: {col: v['equal_share'] for col, v in cols.items() if v['equal_share'] is not None} for env, cols in x.items()} for job, x in rep.items()}
    for job, x in repv.items():
        for env, cols in x.items():
            w(f"- Повтор извлечения {job.replace('distill05_rep_', '')} на другом раннере (доля совпавших значений по столбцам): " +
              ', '.join(f"{c} {r(v, 4)}" for c, v in cols.items()) + '.')
    w(f"- Повтор анализа на детерминизм — «{det.split(': ', 1)[-1]}». Сверка хешей в задании анализа — совпало: {hnum[0]} файлов регистрации DISTILL-05 "
      f"и {hnum[1]} файлов цепочки DISTILL-04. Тесты кода в задании — провалов {sum(fails)} (файлов тестов: {len(fails)}); тест замка № 180 — 0 провалов. "
      f"Время анализа — {tm.replace('всего: ', '')}.")
    w('')

    # ---------- 5. ожидания и вес ----------
    w('## 5. Ожидания (PREREG §6) и вес опоры (§11)')
    w('')
    w('| № | событие | ожидание | исход | балл Брайера |')
    w('|---|---|---|---|---|')
    cal = {}
    for no, key, lab in (('E1', keyO, 'Р1 OLMo'), ('E2', 'Р2', 'Р2')):
        x = ER[key]
        o = 1 if R[D][key]['verdict'] == x['expect_outcome'] else 0
        cal[no] = dict(event=f"{lab} «{x['expect_outcome']}»", p=x['expect'], outcome=o, brier=(x['expect'] - o) ** 2)
        w(f"| {no} | {lab} «{x['expect_outcome']}» | {r(x['expect'], 4)} | {'да' if o else 'нет'} | {r(cal[no]['brier'], 4)} |")
    w('')
    # вес: число PREREG §11 (меньший из двух τ, при ожидаемом m); если сред в тесте меньше ожидаемых — нижняя граница по логу пилота 3 (m по архиву)
    bits, bits_note, power_used = {}, {}, {}
    for key, v in ((keyO, v1), ('Р2', v2)):
        x, c = ER[key], chk[key]
        if v not in DECIDED:
            bits[key], bits_note[key], power_used[key] = 0.0, 'не решено или только часть А — 0 бит', None
        elif c['m'] >= c['m_eff']:
            bits[key], bits_note[key], power_used[key] = x['bits'], f"число PREREG §11; сред в тесте {c['m']} из ожидаемых {c['m_eff']}", x['decisive_sesoi_tau_hi']
        elif key == 'Р2' and c['m'] >= arch['m']:
            bits[key], power_used[key] = arch['bits'], arch['power']
            bits_note[key] = (f"нижняя граница: сред в тесте {c['m']} из ожидаемых {c['m_eff']}. PREREG §11 даёт {r(x['bits'], 2)} бита при m = {c['m_eff']} "
                              f"и {r(arch['bits'], 2)} бита при m = {arch['m']} (лог `distill05_p3sum3`); вес при m = {c['m']} лежит между ними, точно не пересчитан")
        else:
            bits[key], bits_note[key], power_used[key] = None, 'сред меньше нижней границы лога пилота 3 — нужен пересчёт мощности на раннере', None
    w('Вес опоры:')
    w(f"- {CLAIM_R1} — {r(bits[keyO], 2)} бита: {bits_note[keyO]};")
    w(f"- {CLAIM_R2} — {r(bits['Р2'], 2)} бита: {bits_note['Р2']}.")
    w('')
    w('Вес — меньший из двух τ, модельный: перенос M4 на уровень 0,0025 для среднего сред не проверен.' +
      (' Исход «меньше» у Р1 — плюс к C-111 в отрицательной формулировке, то есть минус механизму «соседний кусок по значению» для второго куска.'
       if v1 == 'меньше' else '') +
      (' Решающий вердикт при |среднее| меньше SESOI получает вес, посчитанный при SESOI (PREREG §11).' if (v1 in DECIDED and not big1) or (v2 in DECIDED and not big2) else ''))
    w('')

    # ---------- 6. реестр ----------
    fam_t = ('на свежих задачах „a + b“ с a от 100·X до 100·X + 99 при X из test7 (119, 129, 149, …, 369 — PREREG §2; цифра сотен a — 9), b от 10 до 99 '
             'и подсказкой только из ID (p = 3), на слое без переноса в разряды десятков и сотен (там первые три цифры суммы совпадают с первыми '
             'тремя цифрами a)')
    n1 = f"Δ1\\* = {r(p1.get('mean'), 4, True)}, интервал [{r((p1.get('ci') or [None])[0], 4, True)}; {r((p1.get('ci') or [None, None])[1], 4, True)}], t по {p1.get('m')} средам {r(p1.get('t'), 2, True)}"
    n2 = f"C1\\* = {r(p2.get('mean'), 4, True)}, интервал [{r((p2.get('ci') or [None])[0], 4, True)}; {r((p2.get('ci') or [None, None])[1], 4, True)}], t по {p2.get('m')} средам {r(p2.get('t'), 2, True)}"
    if v1 == 'меньше':
        c111 = ('у OLMo-2-0425-1B (нарезка чисел по три цифры слева направо) ' + fam_t + ', среди неверных ответов смещения масштаба 10 (единицы верны, '
                'десятки нет) ' + ('преобладают над смещениями масштаба 1' if big1 else 'встречаются чаще смещений масштаба 1, разница меньше SESOI') +
                f' ({n1}). Предсказание механизма „соседний кусок по значению“ для второго куска не подтвердилось')
    elif v1 == 'больше':
        c111 = ('у OLMo-2-0425-1B (нарезка чисел по три цифры слева направо) ' + fam_t + ', среди неверных ответов смещения масштаба 1 ' +
                ('преобладают над смещениями масштаба 10' if big1 else 'встречаются чаще смещений масштаба 10, разница меньше SESOI') + f' ({n1}); ' +
                ('согласно с механизмом „соседний кусок по значению“ для второго куска' if v2 == 'больше' else 'так же, как у голов контраста; специфичность не показана') +
                '. Первый кусок не проверялся')
    else:
        c111 = None
    if v2 in DECIDED:
        c112 = (fam_t[0].upper() + fam_t[1:] + ', среди неверных ответов доля смещений масштаба 1 у OLMo-2-0425-1B ' + ('выше' if v2 == 'больше' else 'ниже') +
                ' средней доли трёх голов контраста (Falcon 1B, SmolLM 360M, TinyLlama 1,1B)' + ('' if big2 else ', разница меньше SESOI') +
                f' ({n2}). О нарезке чисел C-112 не говорит; объяснение не проверялось')
    else:
        c112 = None
    w('## 6. Реестр (по PREREG §5, через `ledger.py`)')
    w('')
    w(f"- **{CLAIM_R1}** " + (f"(«подтверждено»; вес {r(bits[keyO], 2)} бита): «{c111}»." if c111 else '— не создаётся: Р1 OLMo не решён (только часть А или «не решено»).'))
    w(f"- **{CLAIM_R2}** " + (f"(«подтверждено»; вес {r(bits['Р2'], 2)} бита): «{c112}»." if c112 else '— не создаётся: Р2 не решён (только часть А или «не решено»).'))
    w('- Описательные правила и вторые чтения идут только в отчёт и тексты утверждений не меняют. Причину не пишу без проверки.')
    w('')

    # ---------- 7. ограничения ----------
    w('## 7. Ограничения (PREREG §11)')
    w('')
    w('- Проверяется только второй кусок суммы, только у OLMo и только в этой семье задач; первый кусок (предсказание ±100k) не проверялся.')
    w('- Опыт — повтор: знак «меньше» у OLMo был виден в разведке, пилотах 1–2 и пилоте 3 до регистрации (PREREG §8 пп. 7, 13).')
    w('- Решающая мера сменилась после пилотов 1–2 (Δ\\* → Δ1\\*; повтор 1 цикла критики); число сред — 24 по слову автора, против позиции трёх голов совета 80 (§8 п. 8).')
    w('- Вес модельный: перенос M4 на уровень 0,0025 для среднего сред не проверен.')
    w('- `neu-par.yml` при сбое пуша может оставить зелёный шаг и потерять вывод задания; сбой головы ловит СТОП анализа (замок сработал бы — анализ дошёл до конца).')
    w('')
    council_s = None
    if '--council' in a:
        C = json.load(open(a[a.index('--council') + 1], encoding='utf-8'))
        council_s = C['timer']['end'] - C['timer']['start']
        w('## 8. Совет по отчёту')
        w('')
        w(f"- Совет {C.get('session', '')} (один раунд): {C['status']}; заседание {council_s} с. Стенограмма — `{C.get('transcript', 'docs/council/')}`.")
        w('')
    os.makedirs(dest, exist_ok=True)
    open(os.path.join(dest, 'REPORT-DISTILL-05.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    view = dict(n_jobs=list(n_jobs), n_jobs_total=sum(n_jobs), decisive={k: {kk: R[D][k].get(kk) for kk in ('verdict', 'mean', 'ci', 't', 'crit', 'm', 'level', 'boot_sd')}
                                                                        for k in (keyO, 'Р2')},
                controls={h: {kk: e.get(kk) for kk in ('verdict', 'mean', 'ci', 't', 'crit', 'm')} for h, e in ctl.items()},
                fwer=2 * 2 * T['level'], sesoi=sesoi, abs_mean={'Р1': abs(p1['mean']) if fin(p1.get('mean')) else None, 'Р2': abs(p2['mean']) if fin(p2.get('mean')) else None},
                second=second, plan8=p8, same8=same8, pair=pair, drop=drop, shares_stratum=sh_str, shares_all=sh_all, check=chk, rep=repv,
                calibration=cal, bits=bits, bits_note=bits_note, power_used=power_used, arch=arch, hashes_n=hnum, test_fails=fails, raw_last=raw_last, claims={CLAIM_R1: c111, CLAIM_R2: c112}, council_seconds=council_s, xs=[119, 129, 149, 209, 369], scale_labels=[1, 10, 100, 1000], errors_refs=[180, 200, 226])
    json.dump(view, open(os.path.join(dest, 'report_view_d5.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    print('\n'.join(L[:16]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
