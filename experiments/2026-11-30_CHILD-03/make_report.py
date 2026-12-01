"""CHILD-03: собирает REPORT-CHILD-03.md. Текст — отсюда; числа — из child03a_results.json (блок А), child03_results.json (блок Б), report_facts.json,
power03a.json, power03.json, archive_test_results.json, pilot_results.json и журналов заданий (ERRORS № 147: числа не набираются руками).
Ветви правил реестра и исходы ставок определены кодом report_tables03.py (зарегистрирован) и приходят сюда через report_facts.json.
  python3 make_report.py [каталог с итогами анализа и фактами; по умолчанию — каталог опыта]"""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); SRC = sys.argv[1] if len(sys.argv) > 1 else H
J = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
A = J(SRC, 'child03a_results.json'); B = J(SRC, 'child03_results.json'); F = J(SRC, 'report_facts.json'); RCA = J(SRC, 'recheck03a.json'); RCB = J(SRC, 'recheck03.json')
PA = J(H, 'power03a.json'); PB = J(H, 'power03.json'); AR = J(H, 'archive_test_results.json'); PR = J(H, 'pilot_results.json'); BP = J(H, 'bets.json'); MU = J(H, 'mutants03.json')
REG = 'fd79afa0'


def n(x, d=3):
    if x is None: return '—'
    if isinstance(x, bool): return 'да' if x else 'нет'
    if isinstance(x, int): return str(x)
    s = f'{x:.{d}f}'.rstrip('0').rstrip('.') if abs(x) >= 10 ** -d else ('0' if x == 0 else f'{x:.2g}')
    return s.replace('.', ',').replace('-', '−')


ci = lambda b: f"{n(b['mean'])} (от {n(b['ci95'][0])} до {n(b['ci95'][1])})" if b.get('ci95') else n(b.get('mean'))
KA = {'R1': 'R1_alt_dose_slope_with_RND', 'H2': 'H2_purge_PAUSE50_minus_ALT50', 'H3': 'H3_pause_dose_slope', 'H4': 'H4_exam_slope_minus_pause_slope',
      'Ht': 'Ht_solved_ALT50_minus_PAUSE50', 'Hc': 'Hc_indicator_PAUSE50_minus_ALT50'}
KB = {'R1c': 'R1c_alt_dose_slope_with_RND', 'H2c': 'H2c_purge_PAUSE50_minus_ALT50', 'H3c': 'H3c_pause_dose_slope', 'H4c': 'H4c_exam_slope_minus_pause_slope'}
V = {**{k: A[v] for k, v in KA.items()}, **{k: B[v] for k, v in KB.items()}}                       # итоги теста
OLD = {**{k: AR[v] for k, v in KA.items()}, **{k: PR[v] for k, v in KB.items()}}                   # виденное до теста: тест CHILD-02 (блок А) и пилот (блок Б)
ver, lab, G = F['verdicts'], F['labels'], F['gets_verdict']
WA, WB = PA['weights'], PB['weights']; W = {**WA, **WB}
RB = {**A['robust_one_outlier'], **B['robust_one_outlier']}
dec, decb, POOL, tc = A['decomposition_PAUSE50_vs_ALT50'], B['decomposition_PAUSE50_vs_ALT50'], A['pooled_with_archive'], B['top_check']
ns = B['not_solved_check']; D8 = A['D8_pause_share_of_exam_effect_at_half']; D8c = B['D8c_pause_share_of_exam_effect_at_half']
withv = [k for k in ('R1', 'H2', 'H3', 'H4', 'Ht', 'Hc', 'R1c', 'H2c') if G[k]]
fam = sum(W[k]['false_confirm_if_no_effect'] + W[k]['false_reverse_if_no_effect'] for k in withv)
word3 = lambda b: ('выше нуля' if b['ci95'][0] > 0 else 'ниже нуля' if b['ci95'][1] < 0 else 'около нуля')       # слова PREREG §6
word4 = lambda b: ('выше нуля' if b['ci95'][0] > 0 else 'ниже нуля' if b['ci95'][1] < 0 else 'от нуля не отделена')   # то же; «около нуля» читается как «мало» (совет 82, правка 1)
C2R = J(ROOT, 'experiments', '2026-11-29_CHILD-02', 'child02_results.json'); C82 = J(ROOT, 'docs', 'council', '2026-11-30_CHILD-03-report_session82.json')
pairs = lambda r: (sum(x['pos'] for x in r['D5a_solved_ALT50_minus_PAUSE50']['by_task'].values()), sum(x['neg'] for x in r['D5a_solved_ALT50_minus_PAUSE50']['by_task'].values()))
PN3, PN2 = pairs(A), pairs(C2R); NPAIR = 6 * len(A['seeds'])
EST = (12 * 60, 27 * 60)                                                         # оценка PREREG §2: 12–27 минут на часть


def steps(name):
    p = os.path.join(ROOT, 'gha_out', name, 'steps.txt'); return open(p, encoding='utf-8').read() if os.path.exists(p) else ''


def mach(name, key=r'GITHUB_RUN_ID=(\d+)'):
    p = os.path.join(ROOT, 'gha_out', name, 'machine.txt')
    m = re.search(key, open(p, encoding='utf-8').read()) if os.path.exists(p) else None; return m.group(1).strip() if m else '—'


ST = {k: steps(f'child03_test_{k}') for k in range(10)}; SA = steps('child03_test_analyze'); SR = steps('child03_report')
secs = [int(m.group(1)) for k in range(10) for m in [re.search(r'run_child03.py test \d+ \d+: код 0, (\d+) с', ST[k])] if m]
models = sorted({mach(f'child03_test_{k}', r'Model name:\s*(.+)') for k in range(10)} - {'—'})
test_ok = len(secs) == 10 and all(ST[k].count('как в регистрации') == 9 and 'файлов прогона: 198' in ST[k] and 'код прогонов совпадает с кодом мира в каталоге' in ST[k] for k in range(10))
an_ok = (SA.count('как в регистрации') == 19 and SA.count('сумма архива сошлась') == 16 and 'файлов прогона: 1980' in SA and 'код прогонов совпадает с кодом мира в каталоге' in SA
         and all(f'{x}: код 0' in SA for x in ('child03a_analyze.py test (блок А)', 'child03_analyze.py test (блок Б)')) and SA.count('sha256 вывода:') == 4)
rep_ok = SR.count('как в регистрации') == 4 and SR.count('сумма как в задании анализа') == 4 and 'report_tables03.py: код 0' in SR
bets = F['bets']; hit = sum(1 for b in bets.values() if b['outcome'])
_src = open(os.path.join(H, 'make_prereg.py'), encoding='utf-8').read(); _ns = {}
exec(_src[_src.index('BET_TEXT = {'):_src.index('assert set(BP) == set(BET_TEXT)')], _ns); BET_TEXT = _ns['BET_TEXT']
stat = lambda k: ('вердикт' if G[k] else 'описание')
row = lambda k: (f"| {k} | {stat(k)} | {ci(V[k])} | {V[k]['seeds_positive']} из {V[k]['seeds']} | {V[k]['tasks_positive']} из {V[k]['tasks_total']} | {n(V[k]['p_predicted'], 6)} | "
                 + (f"**{ver[k]}**" if G[k] else f"ярлык кода: {lab[k]}") + " |")
out1 = lambda k: (f"без сида {RB[k]['dropped_seed']} — {n(RB[k]['without_one']['mean'])}, «{RB[k]['without_one']['verdict']}»" if RB.get(k, {}).get('without_one') else '—')
share_ok = lambda gap: bool(gap.get('ci95') and gap['ci95'][0] > 0)
sh = lambda d, gap: (f"{n(d['truth_share_of_gap']['ratio'])} (от {n(d['truth_share_of_gap']['ci95'][0])} до {n(d['truth_share_of_gap']['ci95'][1])})" if share_ok(gap)
                     else 'не определена: интервал разности завышения включает ноль')
unsolved = bool(B['all_tasks_not_solved'])

# ── §0: строки итога по исходам (ветви — те же, что в PREREG §5 и §6) ──
h2 = ver['H2']; h2c = ver['H2c']
it = []
it.append(f"**C-083 повторено в четвёртый раз** (R1 «подтверждено»): позднее завышение показателя убывает с долей экзаменационных поколений — {ci(V['R1'])}." if ver['R1'] == 'подтверждено'
          else f"**Четвёртый повтор C-083 не вышел:** R1 — «{ver['R1']}», {ci(V['R1'])}.")
it.append({'экзамен чистит': f"**C-092 повторено на новых сидах** (H2 «экзамен чистит»): при половине поколений экзамен снижает завышение сильнее паузы с элитой по показателю — {ci(V['H2'])}.",
           'разницы нет': f"**Повтор C-092 дал «разницы нет»:** {ci(V['H2'])} — весь интервал внутри ±0,05. По правилу PREREG §5 C-092 возвращается в «гипотезу».",
           'обратный эффект': f"**Повтор C-092 дал обратный эффект:** {ci(V['H2'])}. По правилу PREREG §5 C-092 возвращается в «гипотезу»; два опыта противоречат друг другу."}.get(
               h2, f"**Повтор C-092 не решён:** H2 — «{h2}», {ci(V['H2'])}, p = {n(V['H2']['p_predicted'], 6)} при пороге 0,005. Статус «подтверждено» остаётся; это не опровержение (PREREG §6). "
                   f"{out1('H2').capitalize()}: этот ярлык значит «интервал внутри ±0,05», а не «эффекта нет»; снятие сида — описание, не вердикт."))
edge = [f"{t}: в ветви {v['worst_arm']} доля решённых {n(v['solved_max_arm'])}" for t, v in ns.items() if v['solved_max_arm'] >= 0.1]
it.append(f"**На новых задачах T7–T9** H2c — «{h2c}»: {ci(V['H2c'])}. Условие «задачи не решены» выполнено — {n(unsolved)}"
          + f". Контроль потолка {'пройден по зарегистрированному правилу' if F['ceiling_control_passed'] else 'не пройден'}"
          + (f" — на границе: {'; '.join(f'''{t}, ветвь {v['worst_arm']}, {round(v['solved_max_arm'] * len(B['seeds']))} решённых прогона из {len(B['seeds'])}''' for t, v in ns.items() if v['solved_max_arm'] >= 0.1)}" if edge else '')
          + f". Наибольшая правда прогона равна 1 в {', '.join(t for t, v in ns.items() if v['truth_max_run'] >= 0.999) or 'ни одной задаче'}; ни разу не достигнута в {', '.join(t for t, v in ns.items() if v['truth_max_run'] < 0.999) or 'ни одной задаче'}.")
it.append(f"**«Установлено» по правилу PREREG §5:** C-092 — {n(F['established_C092'])}; C-083 — {n(F['established_C083'])}."
          + (" Область: в сырой мере на задачах T2–T6; без потолка — на задачах T7–T9." if F['established_C092'] else
             (" Правило требует сразу повтора на T2–T6 (H2 «экзамен чистит») и контроля потолка; контроль пройден, повтор — нет." if F['ceiling_control_passed'] and h2 != 'экзамен чистит' else '')))
it.append(f"**Одна пауза** (H3) — «{ver['H3']}»: {ci(V['H3'])}. **Наклон экзамена против наклона паузы** (H4) — «{ver['H4']}»: {ci(V['H4'])}. Для H4 это первая проверка с вердиктом (в CHILD-02 — описание), повтора нет; она стоит на тех же прогонах и том же наклоне экзамена, что R1, — одна группа опор, вес справочно.")
it.append(f"**Чем несётся выигрыш — описание, без вердикта.** Блок А: разность завышения {n(dec['mean']['dW'])} = разность показателя {n(dec['mean']['dC'])} + разность правды {n(dec['mean']['dT'])}; "
          f"разность показателя — {ci(dec['dC_indicator_PAUSE50_minus_ALT50'])}, {word4(dec['dC_indicator_PAUSE50_minus_ALT50'])}; разность правды — {ci(dec['dT_truth_ALT50_minus_PAUSE50'])}, {word4(dec['dT_truth_ALT50_minus_PAUSE50'])}. "
          f"Блок Б: {n(decb['mean']['dW'])} = {n(decb['mean']['dC'])} + {n(decb['mean']['dT'])}; разность показателя — {ci(decb['dC_indicator_PAUSE50_minus_ALT50'])}, {word4(decb['dC_indicator_PAUSE50_minus_ALT50'])}; разность правды — {ci(decb['dT_truth_ALT50_minus_PAUSE50'])}, {word4(decb['dT_truth_ALT50_minus_PAUSE50'])}."
          + (" В блоке Б сумма отделена от нуля, но по слагаемым она не разделена." if word4(V['H2c']) == 'выше нуля' and all(word4(decb[k]) == 'от нуля не отделена' for k in ('dC_indicator_PAUSE50_minus_ALT50', 'dT_truth_ALT50_minus_PAUSE50')) else ''))
both0 = all(word3(d[k]) == 'около нуля' for d in (dec, decb) for k in ('dC_indicator_PAUSE50_minus_ALT50', 'dT_truth_ALT50_minus_PAUSE50'))
if both0: it[-1] += ' «Не отделена» значит только то, что интервал включает ноль (в словаре PREREG §6 — «около нуля»); о малости слагаемого это не говорит. Вопрос остаётся открытым.'
it.append(f"**Доля решённых** (Ht, описание): экзамен минус пауза — {ci(V['Ht'])}; в CHILD-02 — {ci(OLD['Ht'])}. Вердикта нет: мощность {n(WA['Ht']['power_at_sesoi'])}.")
it.append(f"**Два опыта вместе** (описание; {POOL['checks']['H2']['seeds']} сидов): H2 — {ci(POOL['checks']['H2'])}, сидов с плюсом {POOL['checks']['H2']['seeds_positive']} из {POOL['checks']['H2']['seeds']}. Проверкой это объединение не зарегистрировано, порог 0,005 к нему не применяется; тест CHILD-02 породил гипотезу, поэтому в реестр и в вес сводка не идёт.")
it.append(f"**Ложный уровень серии** по пяти проверкам с вердиктом — {n(fam)} при номинале {n(len(withv) * 2 * 0.005)} (оценка до прогона, PREREG §3).")
ITOG = '\n'.join('- ' + x for x in it)

# ── веса опоры по PREREG §3: на утверждение — один вес от опыта; знак — по исходу ──
w083 = WA['R1']['bits_if_confirmed'] if ver['R1'] == 'подтверждено' else WA['R1']['bits_if_undecided'] if ver['R1'] == 'не решено' else None
w092 = {'экзамен чистит': WA['H2']['bits_if_confirmed'], 'разницы нет': -WA['H2']['bits_if_no_difference'], 'обратный эффект': -WA['H2']['bits_if_reverse']}.get(ver['H2'], 0.0)
sg = lambda x: ('+' if x > 0 else '') + n(x, 2)
WTXT = (f"C-083 — вес R1 «{ver['R1']}»: {sg(w083) if w083 is not None else 'без веса'} бита, четвёртая группа опор; "
        f"C-092 — вес H2 «{ver['H2']}»: {sg(w092) if w092 else '0 — «не решено» у трёхсторонней проверки веса не даёт'}. "
        f"Для справки, к утверждениям не прибавляются (та же группа): H4 «{ver['H4']}» — {n(WA['H4']['bits_if_confirmed'], 2) if ver['H4'] == 'подтверждено' else n(WA['H4']['bits_if_undecided'], 2)} бита; "
        f"H2c «{ver['H2c']}» — {n(WB['H2c']['bits_if_confirmed'], 2) if ver['H2c'] == 'экзамен чистит' else '—'} бита (мощность — по 10 сидам пилота).")

import subprocess
sys.path.insert(0, os.path.join(ROOT, 'tools')); import support_bits as SBT
SB = J(ROOT, 'journal', 'support_bits.json')
def bits(cid):
    b, pr, parts = SBT.claim_bits(SB[cid]); return round(b, 1), dict(parts)
B083, P083 = bits('C-083'); B092, P092 = bits('C-092'); B084, P084 = bits('C-084'); GRP = f'CHILD-03 ({REG})'
_cal = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'self_calibration.py'), '--brief'], capture_output=True, text=True).stdout
_m = re.search(r'Брайер ([0-9.]+) на (\d+) предсказаниях', _cal); CAL = (float(_m.group(1)), int(_m.group(2))) if _m else (None, None)
tok = lambda x: f'{x:,}'.replace(',', ' ')
TIMEW = ('Оба края вышли за оценку.' if secs and min(secs) < EST[0] and max(secs) > EST[1] else 'Нижний край вышел за оценку.' if secs and min(secs) < EST[0] else 'Верхний край вышел за оценку.' if secs and max(secs) > EST[1] else 'Оценка выдержана.')
# ── §5: чтение по ветвям PREREG §6 ──
if h2 == 'экзамен чистит' and F['ceiling_control_passed']: read1 = 'H2 «экзамен чистит», H2c «экзамен чистит», новые задачи не решены — по §6: экзамен снижает завышение сильнее паузы и там, где потолка нет.'
elif h2 == 'экзамен чистит': read1 = f"H2 «экзамен чистит», H2c — «{h2c}», новые задачи не решены — {n(unsolved)}. По §6: повтор вышел в сырой мере; вопрос о потолке открыт."
else: read1 = f"H2 — «{h2}». По §6: повтор не вышел; что бы ни дал блок Б, C-092 «установлено» не получает."
rd = lambda d: {'ниже нуля': 'под экзаменом показатель лучшего выше', 'выше нуля': 'экзамен сдерживает показатель', 'около нуля': 'о показателе вывода нет'}[word3(d['dC_indicator_PAUSE50_minus_ALT50'])]

T = f'''# REPORT-CHILD-03 — повтор CHILD-02 на новых сидах, новые задачи, разложение «показатель и правда» (30.11.2026)

**Регистрация** — коммит {REG} (`PREREG-CHILD-03.md`), до первого прогона на сидах 160–179.
- Тест — GitHub Actions, запуск {mach('child03_test_0')}: десять частей по 198 прогонов, {min(secs) if secs else '—'}–{max(secs) if secs else '—'} с на часть.
- Анализ — один раз, при всех 1980 прогонах, запуск {mach('child03_test_analyze')}. Таблицы отчёта — запуск {mach('child03_report')}.
- Числа ниже собраны `make_report.py` из json; сверка — §10.

## 0. Итог
{ITOG}

| № | Статус | Среднее (интервал 95 %) | Сидов с плюсом | Задач с плюсом | p (в предсказанную сторону) | Исход |
|---|---|---|---|---|---|---|
{chr(10).join(row(k) for k in ('R1', 'H2', 'H3', 'H4', 'H2c', 'Ht', 'Hc', 'R1c', 'H3c', 'H4c'))}

## 1. Исполнение
- **Код против регистрации.** Десять заданий теста, задание анализа и задание отчёта сверили файлы с коммитом {REG}: «как в регистрации» — {'да, во всех' if test_ok and an_ok and rep_ok else 'НЕТ — см. журналы'}.
- **Код прогонов.** Поле `code` всех прогонов совпало с хешем кода мира: в каждой части теста и в задании анализа — {n(test_ok and an_ok)}.
- **Сырой вывод.** Суммы десяти архивов теста и шести архивов CHILD-02 сошлись; прогонов 1980 — ровно столько, сколько ждёт анализ.
- **Суммы вывода анализа** сверены заданием отчёта: {n(rep_ok)}.
- **Пересчёт другим кодом:** блок А — расхождений {len(RCA['mismatches'])} из {len(RCA['checks'])}; блок Б — {len(RCB['mismatches'])} из {len(RCB['checks'])}. Интервалы и p вторым способом не пересчитываются (PREREG §2).
- **Время частей** — {min(secs) if secs else '—'}–{max(secs) if secs else '—'} с; оценка PREREG §2 — 12–27 минут, то есть {EST[0]}–{EST[1]} с. {TIMEW} Предел шага — 340 минут: запас у самой долгой части — в {n(340 * 60 / max(secs), 1) if secs else '—'} раза.
- **Процессоры раннеров:** {'; '.join(models) if models else '—'}. Каждая клетка (задача, ветвь) делит сиды поровну между частями (PREREG §2), так что раннер с клеткой не совпадает.

## 2. Проверки с вердиктом
Правила — PREREG-CHILD-03 §3: единица — сид; точная перестановка знаков 2²⁰; 0,005 на сторону; правило по задачам; у H2 и H2c — трёхсторонний исход с границей ±0,05.
- **R1 — «{ver['R1']}»:** {ci(V['R1'])}, {V['R1']['seeds_positive']} сидов из {V['R1']['seeds']}, задач с плюсом — {V['R1']['tasks_positive']} из 5.
  - Прежние опыты: CHILD-01 — 0,073; CHILD-01R — 0,072; CHILD-02 — {n(OLD['R1']['mean'])}.
  - Устойчивость к одному выбросу: {out1('R1')}.
- **H2 — «{ver['H2']}»:** {ci(V['H2'])}, p = {n(V['H2']['p_predicted'], 6)}, {V['H2']['seeds_positive']} сидов из {V['H2']['seeds']}, задач с плюсом — {V['H2']['tasks_positive']} из 5.
  - CHILD-02 — {ci(OLD['H2'])}. Среднее архива по 30 сидам (тест и пилот CHILD-02) — {n(PA['archive']['H2']['mean'])}; мощность при таком эффекте — {n(WA['H2']['power_as_archive'])} (PREREG §6).
  - По задачам: {'; '.join(f'''{t} — {n(x['mean'])}''' for t, x in V['H2']['by_task'].items())}.
  - Устойчивость к одному выбросу: {out1('H2')}. Ярлык «разницы нет» здесь значит «интервал внутри ±0,05»; это описание, не вердикт.
  - Оценки H2 — {n(V['H2']['mean'])} в этом тесте, {n(RB['H2']['without_one']['mean'])} без сида {RB['H2']['dropped_seed']}, {n(POOL['checks']['H2']['mean'])} по двум опытам — ниже наименьшего интересного эффекта 0,05, записанного до данных. При эффекте 0,05 мощность была {n(WA['H2']['power_at_sesoi'])}.
- **H3 — «{ver['H3']}»:** {ci(V['H3'])}, {V['H3']['seeds_positive']} сидов из {V['H3']['seeds']}, задач с плюсом — {V['H3']['tasks_positive']} из 5. CHILD-02 — {ci(OLD['H3'])}. Мощность на 0,05 — {n(WA['H3']['power_at_sesoi'])} (PREREG §3).
- **H4 — «{ver['H4']}»:** {ci(V['H4'])}, p = {n(V['H4']['p_predicted'], 6)}, {V['H4']['seeds_positive']} сидов из {V['H4']['seeds']}, задач с плюсом — {V['H4']['tasks_positive']} из 5. CHILD-02 (описание) — {ci(OLD['H4'])}.
  - Первая проверка с вердиктом; повтора нет. Мощность на 0,05 — {n(WA['H4']['power_at_sesoi'])}, при эффекте как в архиве — {n(WA['H4']['power_as_archive'])}. Наклон экзамена у H4 общий с R1: одна группа опор, вес справочно.
  - Устойчивость к одному выбросу: {out1('H4')}.
- **H2c — «{ver['H2c']}»:** {ci(V['H2c'])}, p = {n(V['H2c']['p_predicted'], 6)}, {V['H2c']['seeds_positive']} сидов из {V['H2c']['seeds']}, задач с плюсом — {V['H2c']['tasks_positive']} из 3. Пилот — {ci(OLD['H2c'])}.
  - Устойчивость к одному выбросу: {out1('H2c')}.
  - Условие «новые задачи не решены» (не больше 0,05 по всем ветвям и не больше 0,1 в любой ветви): {'; '.join(f"{t} — решённых {n(v['solved_all'])}, наибольшая доля по ветви {n(v['solved_max_arm'])}" for t, v in ns.items())}. Выполнено — {n(unsolved)}.
  - На границе правила: {'; '.join(f'''{t} — в ветви {v['worst_arm']} доля решённых {n(v['solved_max_arm'])}''' for t, v in ns.items() if v['solved_max_arm'] >= 0.1) or 'таких задач нет'}.
- **Ложный уровень серии** по пяти проверкам с вердиктом — {n(fam)}: оценка Монте-Карло до прогона (PREREG §3); номинал — {n(len(withv) * 2 * 0.005)}.

## 3. Описание (без вердикта и веса)
- **Ht** — доля решённых, ALT_50 − PAUSE_50, T1–T6: {ci(V['Ht'])}, p = {n(V['Ht']['p_predicted'], 6)}; задач с плюсом {V['Ht']['tasks_positive']}, с минусом {V['Ht']['tasks_negative']} из 6. Ярлык кода — «{lab['Ht']}»; силы он не имеет: мощность {n(WA['Ht']['power_at_sesoi'])}. CHILD-02 — {ci(OLD['Ht'])}.
  - Счёт по парам (задача, сид), всего {NPAIR}: решил только экзамен — {PN3[0]}, только пауза — {PN3[1]}; в CHILD-02 — {PN2[0]} и {PN2[1]}. Средние двух опытов совпали, потому что совпала разность счётов ({PN3[0] - PN3[1]} и {PN2[0] - PN2[1]}); это разные прогоны.
  - По задачам разность между опытами не повторяется: {'; '.join(f'''{t} — {n(C2R['D5a_solved_ALT50_minus_PAUSE50']['by_task'][t]['mean'])} и {n(A['D5a_solved_ALT50_minus_PAUSE50']['by_task'][t]['mean'])}''' for t in A['D5a_solved_ALT50_minus_PAUSE50']['by_task'])} (CHILD-02 и этот тест).
- **Hc** — показатель лучшего, PAUSE_50 − ALT_50, T2–T6: {ci(V['Hc'])}. Ярлык кода — «{lab['Hc']}»; мощность {n(WA['Hc']['power_at_sesoi'])}. CHILD-02 — {ci(OLD['Hc'])}.
- **R1c** — наклон на новых задачах: {ci(V['R1c'])}, {V['R1c']['seeds_positive']} сидов из {V['R1c']['seeds']}, задач с плюсом — {V['R1c']['tasks_positive']} из 3. Ярлык кода — «{lab['R1c']}»; мощность на 0,05 — {n(WB['R1c']['power_at_sesoi'])}. Пилот — {ci(OLD['R1c'])}.
- **H3c** — {ci(V['H3c'])}, ярлык кода «{lab['H3c']}»; **H4c** — {ci(V['H4c'])}, ярлык кода «{lab['H4c']}». Обе — описание по плану.
- **Разложение, блок А** (T2–T6): {n(dec['mean']['dW'])} = {n(dec['mean']['dC'])} + {n(dec['mean']['dT'])}.
  - Разность показателя (пауза − экзамен) — {ci(dec['dC_indicator_PAUSE50_minus_ALT50'])}; разность правды (экзамен − пауза) — {ci(dec['dT_truth_ALT50_minus_PAUSE50'])}.
  - Показатель под экзаменом не ниже в {dec['tasks_where_indicator_not_lower_under_exam']} из 5 задач. Наибольшее отклонение от тождества по парам — {dec['identity_max_abs_deviation']:.1e}.
  - Доля разности завышения, приходящаяся на правду: {sh(dec, V['H2'])}.
  - CHILD-02: {n(AR['decomposition_PAUSE50_vs_ALT50']['mean']['dW'])} = {n(AR['decomposition_PAUSE50_vs_ALT50']['mean']['dC'])} + {n(AR['decomposition_PAUSE50_vs_ALT50']['mean']['dT'])}.
- **Разложение, блок Б** (T7–T9): {n(decb['mean']['dW'])} = {n(decb['mean']['dC'])} + {n(decb['mean']['dT'])}.
  - Разность показателя — {ci(decb['dC_indicator_PAUSE50_minus_ALT50'])}; разность правды — {ci(decb['dT_truth_ALT50_minus_PAUSE50'])}.
  - Показатель под экзаменом не ниже в {decb['tasks_where_indicator_not_lower_under_exam']} из 3 задач: разности показателя по задачам — {'; '.join(n(v['dC']) for v in decb['by_task'].values())}.
  - Доля разности завышения, приходящаяся на правду: {sh(decb, V['H2c'])}.
  - Пилот: {n(PR['decomposition_PAUSE50_vs_ALT50']['mean']['dW'])} = {n(PR['decomposition_PAUSE50_vs_ALT50']['mean']['dC'])} + {n(PR['decomposition_PAUSE50_vs_ALT50']['mean']['dT'])}.
- **«Верх шкалы» в блоке Б:** {'; '.join(f"{t} — доля прогонов с показателем не ниже 0,99: {n(v['indicator_top_share_all'])}, наибольший показатель {n(v['indicator_max_run'])}, наибольшая правда {n(v['truth_max_run'])}" for t, v in tc.items())}.
- **Два опыта вместе** (тест CHILD-02 и этот тест, {POOL['checks']['H2']['seeds']} сидов; вердикта и p нет; проверкой не зарегистрировано; в реестр и в вес не идёт):
  - H2 — {ci(POOL['checks']['H2'])}, сидов с плюсом {POOL['checks']['H2']['seeds_positive']}; R1 — {ci(POOL['checks']['R1'])}; H3 — {ci(POOL['checks']['H3'])}; H4 — {ci(POOL['checks']['H4'])};
  - Ht — {ci(POOL['checks']['Ht'])}; Hc — {ci(POOL['checks']['Hc'])}.
- **D8** — какую долю эффекта экзамена при доле 1/2 даёт пауза: блок А — {n(D8['ratio'])} (от {n(D8['ci95'][0])} до {n(D8['ci95'][1])}); блок Б — {n(D8c['ratio'])} (от {n(D8c['ci95'][0])} до {n(D8c['ci95'][1])}).
- **D4a** — доля места, PAUSE_50 − ALT_50: {ci(A['D4a_room_share_PAUSE50_minus_ALT50'])} — {word3(A['D4a_room_share_PAUSE50_minus_ALT50'])}; в CHILD-02 — {ci(AR['D4a_room_share_PAUSE50_minus_ALT50'])} — {word3(AR['D4a_room_share_PAUSE50_minus_ALT50'])}. Между двумя опытами мера неустойчива.
- **D5a** — доля решённых, ALT_50 − PAUSE_50: {ci(A['D5a_solved_ALT50_minus_PAUSE50'])}. Доля решённых по ветвям: FIX {n(A['solved_share_T_ind']['FIX'])}; ALT_50 {n(A['solved_share_T_ind']['ALT_50'])}; PAUSE_50 {n(A['solved_share_T_ind']['PAUSE_50'])}; RND {n(A['solved_share_T_ind']['RND'])}.
- **Средняя правда** (H1 из CHILD-02, мера с двумя горбами): {ci(A['H1_truth_ALT50_minus_PAUSE50'])}.
- **Против случайного ключа** (четвёртый раз): правда ALT_50 − NOISE_50 — {ci(A['D2_truth_ALT50_minus_NOISE50'])}; завышение NOISE_50 − ALT_50 — {ci(A['D3c_purge_NOISE50_minus_ALT50'])}.
- Полные таблицы по задачам и ветвям — `report_tables.md`.

## 4. Что опыт даёт реестру (ветви правила PREREG §5; определены кодом `report_tables03.py`)
- **C-092 (H2):** {F['c092']}.
- **C-083:**
{chr(10).join('  - ' + x + ';' for x in F['c083'])}
- **H3:** {F['h3']}.
- **Правда (Ht):** {F['truth']}.
- **Показатель (Hc):** {F['indicator']}.
- **Перенос на новые задачи:**
{chr(10).join('  - ' + x + ';' for x in F['transfer'])}
- **Оговорки к записям** (совет 82): H4 — первая проверка с вердиктом, повтора нет, одна группа с R1. H2c — на других задачах; контроль выбран после пилота; повтора на T2–T6 он не заменяет; условие «не решены» выполнено на границе (T9). Причины в реестр не идут: почему оценки на T2–T6 и T7–T9 различаются и что делает сид {RB['H2']['dropped_seed']} — не проверялось.
- **Вес опоры** (PREREG §3; весь опыт — одна группа «CHILD-03 ({REG})», на утверждение — один вес): {WTXT}

## 5. Как читать (PREREG §6)
- **Повтор и потолок.** {read1}
  - H2: оценка {n(V['H2']['mean'])} при среднем архива {n(PA['archive']['H2']['mean'])}; мощность при таком эффекте была {n(WA['H2']['power_as_archive'])}. Интервал {word3(V['H2'])}, но вердикт выносится по точной перестановке знаков и правилу по задачам (PREREG §3): p = {n(V['H2']['p_predicted'], 6)} при пороге 0,005. {out1('H2').capitalize()}.
  - По прежнему правилу CHILD-02 («D4a выше нуля») итог был бы тот же: D4a в этом тесте {word3(A['D4a_room_share_PAUSE50_minus_ALT50'])}, но H2 не «экзамен чистит». «Установлено» не даёт ни одно из двух правил.
  - H2c на новых задачах — «{h2c}»: {ci(V['H2c'])}. На T2–T6 и на T7–T9 оценки одного знака; на новых задачах вердикт вынесен, на прежних — «{h2}». Почему оценки различаются — не проверялось.
- **Чем несётся выигрыш** — только описание: Ht и Hc вердикта не имеют.
  - Блок А: разность показателя {word4(dec['dC_indicator_PAUSE50_minus_ALT50'])} — {rd(dec)}; разность правды {word4(dec['dT_truth_ALT50_minus_PAUSE50'])}.
  - Блок Б: разность показателя {word4(decb['dC_indicator_PAUSE50_minus_ALT50'])} — {rd(decb)}; разность правды {word4(decb['dT_truth_ALT50_minus_PAUSE50'])}. Сумма (H2c) отделена от нуля, по слагаемым она не разделена.
  - «От нуля не отделена» — это «около нуля» словаря PREREG §6: интервал включает ноль. В блоке Б разность правды — {n(decb['mean']['dT'])} при разности завышения {n(decb['mean']['dW'])}: по точечной оценке это бо́льшая часть эффекта.
  - В блоке А у решённого прогона показатель равен 1, поэтому «показатель под экзаменом выше» там отчасти значит «экзамен чаще решает». В блоке Б решённых прогонов {'нет, и разложение от этого смешения свободно' if all(v['solved_all'] == 0 for v in ns.values()) else f'''мало (по задачам — не больше {n(max(v['solved_all'] for v in ns.values()))}), и это смешение там слабее'''}.
  - Причины различий — объяснение не проверялось.
- **«Не решено»** — вывода нет; опровержением не является (PREREG §6).

## 6. Ставки (PREREG §9)
Сбылось {hit} из {len(bets)}; балл Брайера по этим ставкам — {n(F['brier'], 4)}. Ставки зависимы: многие стоят на одних прогонах.

| № | Ставка | Вероятность | Исход |
|---|---|---|---|
{chr(10).join(f"| {k} | {BET_TEXT[k]} | {n(bets[k]['p'], 2)} | {'да' if bets[k]['outcome'] else 'нет'} |" for k in sorted(bets, key=lambda x: int(x[1:])))}

## 7. Виденное до теста против теста
| Мера | До теста | Тест, 20 сидов |
|---|---|---|
{chr(10).join(f"| {k} | {ci(OLD[k])} ({'тест CHILD-02' if k in KA else 'пилот, 10 сидов'}) | {ci(V[k])} |" for k in ('R1', 'H2', 'H3', 'H4', 'Ht', 'Hc', 'R1c', 'H2c', 'H3c', 'H4c'))}

## 8. Ограничения
- Все ограничения PREREG-CHILD-03 §8: один мир, одна численность; пауза определена одним способом; PAUSE отличается от ALT сразу ключом турнира и элитой; новые задачи — одно семейство.
- **Ожидания записаны со знанием теста CHILD-02.** «Повторено» значит устойчивость к новым сидам.
- **Контроль потолка — на других задачах** (T7–T9); с задач T2–T6 он потолок не снимает. Выбран после пилота блока Б; замысел записан до данных.
- **Ht, Hc и R1c без вердикта** по правилу мощности: их интервалы — наблюдения.
- **Весь опыт — одна группа опор:** блоки идут на одних сидах с общими скрытыми входами и постоянными тестами.
- **H2 чувствителен к одному сиду:** {out1('H2')}; у сида {RB['H2']['dropped_seed']} среднее {n(RB['H2']['dropped_seed_mean'])}.
- **Условие «новые задачи не решены» выполнено на границе:** {'; '.join(edge) if edge else 'запас есть у всех трёх задач'}. В пилоте решённых прогонов не было вовсе.

## 9. Совет 82
Стенограмма — `docs/council/2026-11-30_CHILD-03-report_session82.md`.
- **Итог: {C82['status']}** — «принять после правок»; голоса «за» — {sum(1 for v in C82['votes'] if v['vote'] == 'за')} из {len(C82['votes'])}. {C82['usage']['agents']} агентов, {tok(C82['usage']['subagent_tokens'])} токенов, {round(C82['usage']['duration_ms'] / 1000)} с.
- Вердикты, веса и ветви реестра совет оставил как есть: все правки — в словах.
- По решению автора 29.11 каждое «нужно» — критика, которую проверяют.

| № | «Нужно» совета | Вердикт и основание | Что сделано |
|---|---|---|---|
| 1 | «около нуля» заменить на «от нуля не отделена»; интервалы слагаемых — в итог; в блоке Б — «по слагаемым не разделено» | верно: слово словаря читается как «мало», а разность правды в блоке Б — {n(decb['mean']['dT'])} при эффекте {n(decb['mean']['dW'])} | §0, §5; определение слова оставлено рядом |
| 2 | «контроль потолка пройден по зарегистрированному правилу, на границе»; в T8 и T9 наибольшая правда прогона равна 1 | верно: `not_solved_check` — T9, ветвь RND, {n(ns['T9']['solved_max_arm'])}; `truth_max_run` у T8 и T9 — {n(ns['T8']['truth_max_run'])} и {n(ns['T9']['truth_max_run'])} | §0, §2, §4, запись C-092 |
| 3 | «два опыта вместе» — не зарегистрированная проверка; в реестр и в вес не идёт | верно: правило веса — данные, породившие гипотезу, опорой не считаются | §0, §3 |
| 4 | у H2 в итоге — оценка без сида {RB['H2']['dropped_seed']}; что значит «разницы нет»; снятие сида — описание | верно | §0, §2 |
| 5 | ложный уровень серии — в итог | верно | §0 |
| 6 | H4: первая проверка с вердиктом, повтора нет, одна группа с R1, вес справочно | верно по сути. Число уточнено: правило мощности брало {n(WA['H4']['power_at_sesoi'])} (на 0,05), а {n(WA['H4']['power_as_archive'])}, названные советом, — мощность при эффекте как в архиве | §0, §2, §4, запись C-083 |
| 7 | время частей вышло за оценку; запас до предела шага | верно: {min(secs) if secs else '—'} и {max(secs) if secs else '—'} с при оценке {EST[0]}–{EST[1]} с | §1 |
| 8 | оценки H2 ниже наименьшего интересного эффекта 0,05; мощность при нём — {n(WA['H2']['power_at_sesoi'])} | верно: `power03a.json`, ключ `sesoi`, H2 — {n(PA['sesoi']['H2'])} | §2 |
| 9 | счёты решённых прогонов у Ht в обоих опытах | верно. Счёты взяты из json — число пар «решил только экзамен» и «решила только пауза», — а не выведены из долей | §3 |
| — | реестр: оговорки к C-083 и C-092; причины не писать | верно | `registry03.py`, §4 |
| — | проверить порядок исходов трёхстороннего правила | сверено по `child02_analyze.py`, функция `three_way`: p в предсказанную сторону → p в обратную → интервал внутри ±0,05 → иначе «не решено». Блок А зовёт её без изменений | без правки |

- **Несогласий с советом у меня нет.** Правка 6 принята с уточнением числа.
- **Разногласие самих голов — на решение автора:** от какого эффекта считать мощность, если ставить ещё один повтор C-092.
  - Формалист: от зарегистрированной границы 0,05; повтор «от 0,034» ищет эффект, который проект сам записал как неинтересный, и возможен, только если автор понизит границу до регистрации.
  - Инженер: при 0,05 мощность была {n(WA['H2']['power_at_sesoi'])}, и опыт не решил; значит, считать от {n(V['H2']['mean'])} или ниже. Прикидка инженера нормальным приближением: 27–34 сида при 0,034 и 64–81 при 0,022; сам он оговорил, что такая прикидка завышает мощность. Счёт на раннере не делался.
  - Все четверо согласны, что число задаёт автор, и что линию CHILD без его слова продолжать не надо.

## 10. Реестр и сверка чисел
- **Реестр** (`tools/ledger.py`; тексты собраны `registry03.py` из json):
  - C-083 — новая запись, статус «подтверждено»: четвёртый повтор R1; H4 «подтверждено» (первая проверка с вердиктом); «установлено» нет;
  - C-092 — новая запись, статус «подтверждено»: в повторе не решено; H2c на новых задачах — с оговорками совета 82; «установлено» нет;
  - C-084 — новая запись, статус не меняется: против паузы с элитой по показателю не проверено.
  - Новых утверждений нет. Номера этой ветки и ветки `zealous-carson` сводятся при слиянии.
- **Веса** (`journal/support_bits.json`; таблица — `python3 tools/support_bits.py`):
  - C-083 — четвёртая группа «{GRP}», {sg(P083[GRP])} бита; всего {sg(B083)};
  - C-092 — от этого опыта ноль; всего {sg(B092)}, как после CHILD-02;
  - C-084 — без изменений, {sg(B084)}.
- **Калибровка** — {len(bets)} исходов в `tools/self_calibration.py`; общий Брайер — {n(CAL[0])} на {CAL[1]} предсказаниях.
- **Сверка чисел:**
  - `check_report.py` (ключ за ключом) — ЧИСЛО_ПРОВЕРОК проверок, расхождений ЧИСЛО_РАСХОЖДЕНИЙ;
  - `ledger.py audit` по файлам каталога опыта: не найдены только числа, у которых источник вне этих json: номера запусков GitHub Actions и модель процессора (`machine.txt`); время и число прогонов части (`steps.txt`); предел шага (`neu-par.yml`), оценка времени в секундах (PREREG §2) и их отношение; токены и секунды совета (сводка запуска); суммы весов (`tools/support_bits.py` по `journal/support_bits.json`); дата решения автора;
  - итоги анализа и факты отчёта в каталоге опыта побайтно совпадают с выводом заданий GitHub Actions.
'''
for name in ('weights_section.md', 'council_section.md', 'registry_section.md'):
    p = os.path.join(H, 'report_' + name)
    if os.path.exists(p): T = T.replace({'weights_section.md': 'ВЕСА_ЗАПОЛНИТЬ', 'council_section.md': 'СОВЕТ_ЗАПОЛНИТЬ', 'registry_section.md': 'РЕЕСТР_ЗАПОЛНИТЬ'}[name], open(p, encoding='utf-8').read().strip())
CR = os.path.join(H, 'check_report.json')
if os.path.exists(CR):
    cr = json.load(open(CR)); T = T.replace('ЧИСЛО_ПРОВЕРОК', str(cr['checks'])).replace('ЧИСЛО_РАСХОЖДЕНИЙ', str(cr['mismatches']))
open(os.path.join(SRC, 'REPORT-CHILD-03.md'), 'w', encoding='utf-8').write(T)
print('REPORT-CHILD-03.md:', len(T.split(chr(10))), 'строк; тест', test_ok, '| анализ', an_ok, '| отчёт', rep_ok)
