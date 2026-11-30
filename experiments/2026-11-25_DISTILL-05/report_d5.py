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
# вердикты по «нужно» совета 83 (правило «Критика и похвала»; решение автора 29.11.2026: «нужно» совета — тоже критика)
COUNCIL_VERDICTS = [
    ('1', 'вердикты Р1 и Р2 и тексты C-111, C-112 оставить; «преобладают» — по SESOI', 'верно',
     'правила PREREG §5; тексты сверены с шаблонами (PREREG, стр. 158 и 160) сценарием: расхождения только в заполненных местах', 'без изменений'),
    ('2', 'вес C-112: слов «нижняя граница» не писать, пересчитать при m = 19 на раннере', 'верно',
     'по коду (`prereg_numbers_d5.py`, стр. 163–164 и 249–250) веса при m = 17 и m = 22 считает одна функция при τ из верхней границы и одном '
     'зерне; но монотонность в черновике не была проверена', 'пересчёт `distill05_w19`: 6,83 бита при m = 19'),
    ('3', 'тем же пересчётом проверить направленное слово PREREG §11', 'верно',
     'правило ворот 2 (линза направленных слов): строка вывода по коду или тест; в PREREG были две точки лога без строки вывода',
     'сетка m = 16 … 24: вес с m не убывает; ERRORS № 264'),
    ('4', '§4: строку о контрасте переписать — с Qwen 0,5B и правилом отбора, без «держится»', 'верно',
     'в черновике пропущен Qwen 0,5B (+0,161 по 5 средам), а «держится» читается как причина', 'строка переписана по числам `test.json`; ERRORS № 263'),
    ('5', '«замок сработал бы» заменить на «срабатывание замка не проверялось (сбоя не было)»', 'частично',
     'моя фраза неверна: из того, что анализ дошёл до конца, работа замка не следует; но замок проверен на заглушке в сухом прогоне '
     '`distill05_dry_sum2` (PREREG §12 п. 0)', '«сбоя не было, СТОП не срабатывал; замок проверен на заглушке»'),
    ('6', 'ограничение: «меньше» у 4 из 6 голов с цифрами по одной — направление не специфично', 'частично',
     'по таблице §2 «меньше» (части А и Б) — у 3 из 6; у Qwen 1,5B — только часть А', 'строка в ограничениях и приписка C-111 со счётом 3 из 6'),
    ('7', 'logp: решающие меры его не используют — сверить по коду', 'верно',
     '`scales_d5.measure_sets` вызывает `D2.env_table(env)` без `with_logp`; смещения — по полю answer', 'строка в ограничениях'),
    ('8', '`star`: знак контраста обратный (+0,0704) — в ограничения', 'частично',
     'число верно, но контраст `star` — доли масштаба 100, другая величина, чем s1', 'строка в ограничениях с этой оговоркой'),
    ('9', 'другие факторы (например, точность головы) не проверялись; сопоставление s1 с точностью — в опись', 'верно', 'не проверялось',
     'строка в ограничениях; опись'),
    ('10', 'уровень серии 0,0100 — номинальный', 'верно', 'перенос M4 не проверен (PREREG §11)', 'дописано в §1 и §7'),
    ('11', 'приписки реестра: повтор знака, модельный вес; C-111 — неспецифично; C-112 — только контраст, у Qwen 0,5B s1 OLMo выше',
     'верно (счёт — по п. 6)', 'PREREG §8 пп. 7, 13; §2 и §4 отчёта', 'приписки в §6 и в реестре'),
    ('12', 'ERRORS: промах прогноза числа сред Р2 (ждали 22, вышло 19) — в калибровку', 'частично',
     'промах верен (по архиву ждали 17); но вероятности для числа сред до прогона не записано, строка калибровки задним числом нарушит правило таблицы',
     'ERRORS № 265; в калибровку — нет'),
    ('13', 'ERRORS: ошибки чтения лога головами совета', 'верно',
     'интуит отнёс пару m = 24 к Р2, инженер — строку 96 к другому τ; оба исправились по коду при голосовании', 'ERRORS № 266'),
    ('14', 'опись: сохранять повторы бутстрепа по головам (интервалы попарных разностей)', 'верно', 'в `test.json` их нет', 'опись'),
]
REFS = [158, 160, 163, 164, 249, 250, 263, 264, 265, 266]     # строки PREREG и кода, номера ERRORS в таблице совета (для ledger.py audit)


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


def sred(n):
    """«1 среда», «2 среды», «5 сред»."""
    return 'среда' if n % 10 == 1 and n % 100 != 11 else ('среды' if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else 'сред')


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
      f"Ложный решающий вердикт в серии — не больше {r(2 * 2 * T['level'], 4)} (2 правила × 2 стороны × {r(T['level'], 4)}; PREREG §7). "
      'Уровень номинальный: перенос M4 на уровень 0,0025 для среднего сред не проверен (совет 83).')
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
    # чтение попарных разностей — только числа, без причины (PREREG §5: «О нарезке чисел Р2 ничего не говорит»); редакция совета 83
    outside = [h for h in six if h not in cset and pair[h]['m'] >= 1]
    near = [h for h in outside if abs(pair[h]['mean']) < sesoi['Р2']]
    above = [h for h in outside if pair[h]['mean'] >= sesoi['Р2']]
    below = [h for h in outside if pair[h]['mean'] <= -sesoi['Р2']]
    side_c = 'ниже' if all(pair[h]['mean'] < 0 for h in cset) else ('выше' if all(pair[h]['mean'] > 0 for h in cset) else 'то выше, то ниже')
    w(f"- Описательно (редакция совета 83): s1 OLMo {side_c}, чем у каждой головы контраста (" +
      ', '.join(f"{SHORT[h]} {r(pair[h]['mean'], 4, True)}" for h in cset) + '). У голов вне контраста: ' + '; '.join(
          ([f"с {', '.join(f'{SHORT[h]} ({pair[h][chr(109)]} {sred(pair[h][chr(109)])})' for h in near)} |разность| меньше 0,10"] if near else []) +
          ([f"у {', '.join(f'{SHORT[h]} ({pair[h][chr(109)]} {sred(pair[h][chr(109)])})' for h in above)} s1 OLMo выше ({', '.join(r(pair[h]['mean'], 4, True) for h in above)})"] if above else []) +
          ([f"у {', '.join(f'{SHORT[h]} ({pair[h][chr(109)]} {sred(pair[h][chr(109)])})' for h in below)} s1 OLMo ниже ({', '.join(r(pair[h]['mean'], 4, True) for h in below)})"] if below else [])) +
      '. Контраст отобран по определённости меры в пилоте 3: у его голов не меньше 30 «прочих» в каждой из 10 сред (PREREG §4, `MIN_OTHER`). '
      'C-112 сравнивает OLMo только с этими тремя головами, а не со всеми головами с цифрами по одной. Объяснение не проверялось.')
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
    # вес: меньший из двух τ (PREREG §11) при фактическом числе сред теста — пересчёт на раннере (gha_out/distill05_w19; совет 83)
    w19p = os.path.join(ROOT, 'gha_out', 'distill05_w19', 'weight_m_d5.json')
    W19 = json.load(open(w19p, encoding='utf-8')) if os.path.exists(w19p) else None
    bits, bits_note, power_used = {}, {}, {}
    for key, v in ((keyO, v1), ('Р2', v2)):
        x, c = ER[key], chk[key]
        row = ((W19 or {}).get(key) or {}).get('rows', {}).get(str(c['m']))
        if v not in DECIDED:
            bits[key], bits_note[key], power_used[key] = 0.0, 'не решено или только часть А — 0 бит', None
        elif row is not None and c['m'] >= c['m_eff']:
            bits[key], power_used[key] = row['bits'], row['side_hi']
            bits_note[key] = f"сред в тесте {c['m']} из ожидаемых {c['m_eff']}; число PREREG §11, пересчёт на раннере дал то же"
        elif row is not None:
            bits[key], power_used[key] = row['bits'], row['side_hi']
            rr = W19[key]['rows']
            bits_note[key] = (f"при фактическом числе сред теста m = {c['m']} (ожидалось {c['m_eff']}; PREREG §11 — {r(x['bits'], 2)} бита). Пересчёт на раннере "
                              f"(`distill05_w19`) той же функцией мощности и с тем же зерном, что в разборе пилота 3; сверка: при m = {c['m_eff']} он даёт "
                              f"{r(rr[str(c['m_eff'])]['bits'], 2)} бита, как PREREG, при m = {arch['m']} — {r(rr[str(arch['m'])]['bits'], 2)}, как лог `distill05_p3sum3`")
        else:
            bits[key], bits_note[key], power_used[key] = None, 'нужен пересчёт мощности при фактическом m на раннере', None
    w('Вес опоры:')
    w(f"- {CLAIM_R1} — {r(bits[keyO], 2)} бита: {bits_note[keyO]};")
    w(f"- {CLAIM_R2} — {r(bits['Р2'], 2)} бита: {bits_note['Р2']}.")
    w('')
    mono = all(v_['monotone'] for v_ in W19.values()) if W19 else None
    if W19:
        w(f"Направленное слово PREREG §11 «при меньшем числе сред теста вес меньше» проверено тем же пересчётом (совет 83): на сетке m = 16 … 24 вес "
          f"с m не убывает — {'да' if mono else 'НЕТ'} у обеих решающих мер.")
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
    # приписки реестра (совет 83): повтор знака, модельный вес; неспецифичность C-111; состав контраста C-112 — из чисел §2 и §4
    less3 = [h for h in six if ctl[h]['verdict'] == 'меньше']
    lessA = [h for h in six if ctl[h]['verdict'].startswith('в среднем этих сред: меньше')]
    note_both = 'повтор: знак был виден до регистрации (PREREG §8 пп. 7, 13); вес модельный, перенос M4 на уровень 0,0025 не проверен'
    note111 = (f"не специфично для нарезки по три цифры: «меньше» по той же мере (описательно, §2) — у {len(less3)} из {len(six)} голов с цифрами по одной "
               f"({', '.join(SHORT[h] for h in less3)})" + (f", у {', '.join(SHORT[h] for h in lessA)} — только часть А" if lessA else ''))
    note112 = ('сравнение только с тремя головами контраста, отобранными по определённости меры в пилоте 3; вне контраста ' + '; '.join(
        ([f"у {', '.join(SHORT[h] for h in above)} s1 OLMo выше ({', '.join(r(pair[h]['mean'], 4, True) for h in above)})"] if above else []) +
        ([f"с {', '.join(SHORT[h] for h in near)} |разность| s1 меньше 0,10"] if near else []) +
        ([f"у {', '.join(SHORT[h] for h in below)} s1 OLMo ниже"] if below else [])) + ' (описательно, §4)')
    w('## 6. Реестр (по PREREG §5, через `ledger.py`)')
    w('')
    w(f"- **{CLAIM_R1}** " + (f"(«подтверждено»; вес {r(bits[keyO], 2)} бита): «{c111}». Приписки (совет 83): {note_both}; {note111}." if c111 else
                              '— не создаётся: Р1 OLMo не решён (только часть А или «не решено»).'))
    w(f"- **{CLAIM_R2}** " + (f"(«подтверждено»; вес {r(bits['Р2'], 2)} бита): «{c112}». Приписки (совет 83): {note_both}; {note112}." if c112 else
                              '— не создаётся: Р2 не решён (только часть А или «не решено»).'))
    w('- Описательные правила и вторые чтения идут только в отчёт и тексты утверждений не меняют. Причину не пишу без проверки.')
    w('')

    # ---------- 7. ограничения ----------
    w('## 7. Ограничения (PREREG §11)')
    w('')
    w('- Проверяется только второй кусок суммы, только у OLMo и только в этой семье задач; первый кусок (предсказание ±100k) не проверялся.')
    w('- Опыт — повтор: знак «меньше» у OLMo был виден в разведке, пилотах 1–2 и пилоте 3 до регистрации (PREREG §8 пп. 7, 13).')
    w('- Решающая мера сменилась после пилотов 1–2 (Δ\\* → Δ1\\*; повтор 1 цикла критики); число сред — 24 по слову автора, против позиции трёх голов совета 80 (§8 п. 8).')
    w('- Вес модельный: перенос M4 на уровень 0,0025 для среднего сред не проверен; уровень ложного вердикта серии ' + r(2 * 2 * T['level'], 4) +
      ' — номинальный по той же причине.')
    w(f"- «Меньше» по Δ1\\* — не только у OLMo: описательно его дают {len(less3)} из {len(six)} голов с цифрами по одной ({', '.join(SHORT[h] for h in less3)})" +
      (f", у {', '.join(SHORT[h] for h in lessA)} — только часть А" if lessA else '') + '. Направление s10 > s1 не специфично для нарезки по три цифры '
      '(правила этих голов описательные, без веса; совет 83).')
    rv = [cols for x in repv.values() for cols in x.values()]
    w('- Повторы извлечения на другом раннере совпали по answer, correct и n_tok; по logp — ' + ' и '.join(r(c_.get('logp'), 4) for c_ in rv) +
      ': logp между раннерами побитно не воспроизводится. В Δ1\\* и C1\\* logp не входит: `scales_d5.measure_sets` берёт смещения по полю answer '
      'через `D2.env_table(env)` без `with_logp` (сверено по коду).')
    w(f"- По описательной мере `star` (доли масштаба 100 на слое — ошибки копирования первого куска; другая величина, чем s1) контраст OLMo против "
      f"трёх голов в среднем этих сред положительный ({r(R['star']['Р2'].get('mean'), 4, True)}, только часть А); вердикт Р2 он не меняет.")
    w('- Что ещё, кроме нарезки, связано с долями масштабов (например, точность головы), не проверялось.')
    w(f"- `neu-par.yml` при сбое пуша может оставить зелёный шаг и потерять вывод задания. В тесте выводы всех {n_jobs[0] + n_jobs[1]} заданий на месте "
      '(`raw_status_d5.txt`): сбоя не было, и СТОП анализа не срабатывал. Сам замок проверен на заглушке в сухом прогоне `distill05_dry_sum2` '
      '(сбой одного задания — анализ остановился; PREREG §12 п. 0).')
    w('')
    council_s = None
    if '--council' in a:
        cpath = a[a.index('--council') + 1]
        C = json.load(open(cpath, encoding='utf-8'))
        council_s = C['timer']['end'] - C['timer']['start']
        n_for = sum(1 for v_ in C.get('votes', []) if str(v_.get('vote', '')).startswith('за'))
        w('## 8. Совет 83 по отчёту')
        w('')
        w(f"- Заседание: {', '.join(st_['step'] for st_ in C['timer'].get('steps', []))} (rounds = 1; решение автора 29.11: «…Потом анализ, отчёт, совет по отчёту, реестр»); итог — «{C['status']}» ({n_for} из "
          f"{len(C.get('votes', []))} «за»); заседание {council_s} с. Стенограмма — `{cpath.replace('.json', '.md')}`.")
        w('- Каждое «нужно» совета проверено как критика (решение автора 29.11.2026); вердикт и основание:')
        w('')
        w('| № | «нужно» совета | вердикт | основание | что сделано |')
        w('|---|---|---|---|---|')
        for row_ in COUNCIL_VERDICTS:
            w('| ' + ' | '.join(row_) + ' |')
        w('')
        w('- Несогласия с советом (докладываю автору): п. 5 — замок проверен на заглушке, так что «не проверялось» неверно; п. 6 — «меньше» у 3, а не у 4 '
          'голов из 6; п. 8 — «обратный знак» у `star` вводит в заблуждение: это доли масштаба 100, другая величина; п. 12 — промах числа сред в '
          'калибровку не вносится: вероятности для него до прогона не записано.')
        w('')
    os.makedirs(dest, exist_ok=True)
    open(os.path.join(dest, 'REPORT-DISTILL-05.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    view = dict(n_jobs=list(n_jobs), n_jobs_total=sum(n_jobs), decisive={k: {kk: R[D][k].get(kk) for kk in ('verdict', 'mean', 'ci', 't', 'crit', 'm', 'level', 'boot_sd')}
                                                                        for k in (keyO, 'Р2')},
                controls={h: {kk: e.get(kk) for kk in ('verdict', 'mean', 'ci', 't', 'crit', 'm')} for h, e in ctl.items()},
                fwer=2 * 2 * T['level'], sesoi=sesoi, abs_mean={'Р1': abs(p1['mean']) if fin(p1.get('mean')) else None, 'Р2': abs(p2['mean']) if fin(p2.get('mean')) else None},
                second=second, plan8=p8, same8=same8, pair=pair, drop=drop, shares_stratum=sh_str, shares_all=sh_all, check=chk, rep=repv,
                calibration=cal, bits=bits, bits_note=bits_note, power_used=power_used, arch=arch, hashes_n=hnum, test_fails=fails, raw_last=raw_last, claims={CLAIM_R1: c111, CLAIM_R2: c112}, council_seconds=council_s, xs=[119, 129, 149, 209, 369], scale_labels=[1, 10, 100, 1000], errors_refs=[180, 200, 226], refs=REFS, w19=W19, monotone=mono, notes=dict(both=note_both, c111=note111, c112=note112))
    json.dump(view, open(os.path.join(dest, 'report_view_d5.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    print('\n'.join(L[:16]))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
