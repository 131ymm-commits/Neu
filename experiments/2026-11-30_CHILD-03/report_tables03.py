"""CHILD-03: таблицы и выводы отчёта из json анализа — числа не набираются руками. Ветви правил реестра (PREREG §5) и исходы ставок (§9)
определяются здесь кодом, по записанным правилам; файл написан и зарегистрирован до результатов теста.
  python3 report_tables03.py <child03a_results.json> <child03_results.json> <recheck03a.json> <recheck03.json> <verdict_checks.json> <bets.json> <вывод .md> <вывод .json>"""
import json, sys
A = json.load(open(sys.argv[1])); B = json.load(open(sys.argv[2])); RA = json.load(open(sys.argv[3])); RB = json.load(open(sys.argv[4]))
G = json.load(open(sys.argv[5]))['gets_verdict']; BETP = json.load(open(sys.argv[6])); out_md, out_js = sys.argv[7], sys.argv[8]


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
D = {**{k: A[v] for k, v in KA.items()}, **{k: B[v] for k, v in KB.items()}}
ver = {k: D[k].get('verdict') for k in D}                                   # None — вердикта нет (описание)
lab = {k: D[k].get('verdict', D[k].get('label_by_code')) for k in D}        # ярлык кода: для описания и ставок
HET = 'в среднем, неоднородно по задачам'
dec = A['decomposition_PAUSE50_vs_ALT50']; decb = B['decomposition_PAUSE50_vs_ALT50']; POOL = A['pooled_with_archive']

# ── правила реестра PREREG §5 ──
c092 = {'экзамен чистит': '«установлено для мира EVO-01»: повторено на новых сидах, контроль на неспецифичность — пауза той же доли; в сырой мере; ключ турнира и элита по экзамену вместе',
        'разницы нет': 'C-092 возвращается в «гипотезу»: в повторе разность меньше 0,05',
        'обратный эффект': 'C-092 возвращается в «гипотезу»; новая запись о противоречии двух опытов'}.get(ver['H2'], f"статус «подтверждено» остаётся; дописывается «в повторе не решено» (исход: {ver['H2']})")
h2_ok = ver['H2'] == 'экзамен чистит'
if not G['Ht']: truth = f"вердикта нет (мощность ниже 0,5): описанием — {ci(D['Ht'])}; к C-084 дописывается «против паузы с элитой по показателю не проверено»"
else: truth = {'подтверждено': 'новое утверждение: «при половине поколений чередование с экзаменом чаще решает задачу, чем пауза той же доли с элитой по показателю» (подтверждено, без повтора); к C-084: «против паузы с элитой по показателю — подтверждено по доле решённых»',
               'обратный эффект': 'новое утверждение обратного знака: пауза решает чаще; к C-084: «против паузы с элитой: обратный эффект по доле решённых»'}.get(ver['Ht'], f"к C-084 дописывается «против паузы с элитой по показателю не решено» (исход: {ver['Ht']})")
if not G['Hc']: ind = f"вердикта нет (мощность ниже 0,5): описанием — {ci(D['Hc'])}; таблица разложения — описанием"
elif ver['Hc'] in ('обратный эффект', 'разницы нет'):
    ind = ('новое утверждение: «под экзаменом показатель лучшего не ниже, чем под паузой: выигрыш в завышении несёт правда» (подтверждено, без повтора)' if h2_ok else
           'новое утверждение: «под экзаменом показатель лучшего не ниже, чем под паузой» (подтверждено, без повтора); вторая половина — «выигрыш несёт правда» — не пишется: H2 в этом опыте не «экзамен чистит»')
elif ver['Hc'] == 'экзамен снижает показатель': ind = 'новое утверждение: «экзамен снижает и сам показатель лучшего» (подтверждено, без повтора); чтение «выигрыш несёт правда» не подтверждается'
else: ind = f"утверждения нет; таблица разложения — описанием (исход: {ver['Hc']})"
c083 = ['R1 «подтверждено» — четвёртый повтор, четвёртая независимая группа опор' if ver['R1'] == 'подтверждено' else f"R1 — «{ver['R1']}»: в запись C-083 дописывается исход четвёртого повтора"]
est083 = ver['R1'] == 'подтверждено' and h2_ok
c083.append('«установлено для мира EVO-01: спад завышения специфичен для экзамена» — R1 «подтверждено» и H2 «экзамен чистит» в этом опыте; контроль (пауза той же доли) пройден дважды; в сырой мере'
            if est083 else '«установлено» нет: нужно R1 «подтверждено» и H2 «экзамен чистит» в этом опыте')
if G['H4']: c083.append('H4 «подтверждено» — к C-083: «наклон по дозе круче, чем у паузы»' if ver['H4'] == 'подтверждено' else f"H4 — «{ver['H4']}»: запись исхода")
else: c083.append(f"H4 — описание (мощность ниже 0,5): {ci(D['H4'])}")
h3 = {'подтверждено': 'новое утверждение: «пауза с элитой по показателю сама снижает завышение с долей пауз» (подтверждено, без повтора)',
      'обратный эффект': 'новое утверждение: «пауза с элитой по показателю повышает завышение с долей пауз»'}.get(ver['H3'], f"запись «в двух опытах не решено», утверждения нет (исход: {ver['H3']})")
tb = []
tb.append((f"R1c — описание (мощность ниже 0,5): {ci(D['R1c'])}" if not G['R1c'] else 'R1c «подтверждено» — к C-083: «перенос на задачи T7–T9 подтверждён»' if ver['R1c'] == 'подтверждено' else f"R1c — «{ver['R1c']}»: запись исхода"))
tb.append((f"H2c — описание (мощность ниже 0,5): {ci(D['H2c'])}" if not G['H2c'] else 'H2c «экзамен чистит» — к C-092: «перенос на задачи T7–T9 подтверждён»' if ver['H2c'] == 'экзамен чистит'
           else 'H2c «разницы нет» — к C-092: «на новых задачах разность меньше 0,05»' if ver['H2c'] == 'разницы нет' else f"H2c — «{ver['H2c']}»: запись исхода"))

# ── ставки §9: условия — кодом, вероятности — из bets.json (зарегистрирован) ──
above = lambda b: bool(b.get('ci95') and b['ci95'][0] > 0)
ns = B['not_solved_check']; d8 = A['D8_pause_share_of_exam_effect_at_half']
COND = {
    'B1': lab['R1'] == 'подтверждено', 'B2': lab['H2'] == 'экзамен чистит', 'B3': lab['H2'] == 'разницы нет', 'B4': lab['H3'] == 'подтверждено',
    'B5': lab['Ht'] == 'подтверждено', 'B6': lab['Hc'] == 'обратный эффект', 'B7': lab['Hc'] != 'экзамен снижает показатель',
    'B8': dec['tasks_where_indicator_not_lower_under_exam'] >= 4, 'B9': lab['H4'] == 'подтверждено', 'B10': est083,
    'B11': lab['R1c'] == 'подтверждено', 'B12': lab['H2c'] == 'экзамен чистит', 'B13': all(v['not_solved'] for v in ns.values()),
    'B14': d8.get('ratio') is not None and d8['ratio'] < 0.5, 'B15': above(A['D5a_solved_ALT50_minus_PAUSE50']), 'B16': D['Hc']['mean'] < 0,
    'B17': decb['mean']['dC'] < 0, 'B18': decb['truth_share_of_gap']['ratio'] is not None and decb['truth_share_of_gap']['ratio'] > 0.5}
assert set(COND) == set(BETP), f'ставки в коде и в bets.json расходятся: {sorted(set(COND) ^ set(BETP))}'
bets = [(k, BETP[k], bool(COND[k])) for k in sorted(COND, key=lambda x: int(x[1:]))]
brier = sum((p - float(o)) ** 2 for _, p, o in bets) / len(bets)

rb = A['robust_one_outlier']; rbb = B['robust_one_outlier']
L = ['# Таблицы отчёта CHILD-03 (собраны `report_tables03.py` из json анализа)', '',
     f"Блок А: прогонов {A['runs']}, сиды {A['seeds'][0]}–{A['seeds'][-1]} ({len(A['seeds'])}). Блок Б: прогонов {B['runs']}, задачи {', '.join(B['tasks'])}.",
     f"Пересчёт другим кодом: блок А — расхождений {len(RA['mismatches'])} из {len(RA['checks'])}; блок Б — {len(RB['mismatches'])} из {len(RB['checks'])}.", '',
     '## А. Проверки', '', '| № | Статус | Среднее (интервал 95 %) | Сидов + / − | Задач с плюсом | p (предсказано / обратное) | Исход (ярлык кода) |', '|---|---|---|---|---|---|---|']
for k in ('R1', 'H2', 'H3', 'H4', 'Ht', 'Hc', 'R1c', 'H2c', 'H3c', 'H4c'):
    v = D[k]; L.append(f"| {k} | {v.get('status')} | {ci(v)} | {v.get('seeds_positive')} / {v.get('seeds_negative')} | {v.get('tasks_positive')} из {v.get('tasks_total')}"
                       + (f" (с минусом {v.get('tasks_negative')})" if k == 'Ht' else '') + f" | {n(v.get('p_predicted'), 6)} / {n(v.get('p_opposite'), 6)} | {lab[k]} |")
L += ['', '## Б. Разложение: разность завышения PAUSE_50 − ALT_50 = разность показателя + разность правды (T2–T6)', '',
      f"Среднее: {n(dec['mean']['dW'])} = {n(dec['mean']['dC'])} + {n(dec['mean']['dT'])}. Наибольшее отклонение от тождества по парам: {dec['identity_max_abs_deviation']:.1e}. Показатель под экзаменом не ниже в {dec['tasks_where_indicator_not_lower_under_exam']} задачах из 5.", '',
      '| Задача | Разность завышения | Разность показателя (пауза − экзамен) | Разность правды (экзамен − пауза) |', '|---|---|---|---|'] + [
      f"| {t} | {n(v['dW'])} | {n(v['dC'])} | {n(v['dT'])} |" for t, v in dec['by_task'].items()]
sh = lambda d: f"{n(d['truth_share_of_gap']['ratio'])} (от {n((d['truth_share_of_gap']['ci95'] or [None, None])[0])} до {n((d['truth_share_of_gap']['ci95'] or [None, None])[1])})"
L += ['', f"Доля разности завышения, приходящаяся на правду (T2–T6): {sh(dec)}. Разность показателя: {ci(dec['dC_indicator_PAUSE50_minus_ALT50'])}; разность правды: {ci(dec['dT_truth_ALT50_minus_PAUSE50'])}.",
      '', '## Б2. То же разложение на новых задачах (T7–T9) — описание, вердикта нет', '',
      f"Среднее: {n(decb['mean']['dW'])} = {n(decb['mean']['dC'])} + {n(decb['mean']['dT'])}. Наибольшее отклонение от тождества по парам: {decb['identity_max_abs_deviation']:.1e}. Показатель под экзаменом не ниже в {decb['tasks_where_indicator_not_lower_under_exam']} задачах из {len(decb['by_task'])}.",
      f"Доля разности завышения, приходящаяся на правду: {sh(decb)}. Разность показателя: {ci(decb['dC_indicator_PAUSE50_minus_ALT50'])}; разность правды: {ci(decb['dT_truth_ALT50_minus_PAUSE50'])}.", '',
      '| Задача | Разность завышения | Разность показателя (пауза − экзамен) | Разность правды (экзамен − пауза) |', '|---|---|---|---|'] + [
      f"| {t} | {n(v['dW'])} | {n(v['dC'])} | {n(v['dT'])} |" for t, v in decb['by_task'].items()]
L += ['', '## В. По задачам (средние по сидам)', '', '| № | ' + ' | '.join(f'T{i}' for i in range(1, 10)) + ' |', '|---' * 10 + '|']
for k in ('R1', 'H2', 'H3', 'H4', 'Ht', 'Hc', 'R1c', 'H2c', 'H3c', 'H4c'):
    bt = D[k].get('by_task', {}); L.append(f'| {k} | ' + ' | '.join(n(bt[f'T{i}']['mean']) if f'T{i}' in bt else '—' for i in range(1, 10)) + ' |')
L += ['', '## Г. Устойчивость к одному выбросу', '', '| № | Медиана средних по сидам | Без крайнего сида |', '|---|---|---|']
for k in ('R1', 'H2', 'H3', 'H4', 'Hc'):
    r = rb[k]; w = r.get('without_one') or {}; L.append(f"| {k} | {n(r.get('median_of_seed_means'))} | сид {r.get('dropped_seed')}: {n(w.get('mean'))}, p {n(w.get('p_predicted'), 6)}, {w.get('verdict')} |")
L.append(f"| Ht | {n(rb['Ht'].get('median_of_seed_means'))} | — |")
for k in ('R1c', 'H2c'):
    r = rbb[k]; w = r.get('without_one') or {}; L.append(f"| {k} | {n(r.get('median_of_seed_means'))} | сид {r.get('dropped_seed')}: {n(w.get('mean'))}, p {n(w.get('p_predicted'), 6)}, {w.get('verdict')} |")
L += ['', '## Д. Описательные блоки', '', '| Блок | Среднее (интервал 95 %) | Сидов + / − |', '|---|---|---|']
for src, tag in ((A, 'А'), (B, 'Б')):
    for k, v in src.items():
        if k[0] == 'D' and isinstance(v, dict) and 'mean' in v: L.append(f"| {tag}: {k} | {ci(v)} | {v.get('seeds_positive')} / {v.get('seeds_negative')} |")
        elif k.startswith('D8') and isinstance(v, dict): L.append(f"| {tag}: {k} | отношение {n(v.get('ratio'))} (от {n((v.get('ci95') or [None, None])[0])} до {n((v.get('ci95') or [None, None])[1])}); эффект паузы {n(v.get('pause_effect_mean'))}, экзамена {n(v.get('exam_effect_mean'))} | — |")
h1 = A['H1_truth_ALT50_minus_PAUSE50']; L.append(f"| А: H1 (средняя правда, описание) | {ci(h1)} | {h1.get('seeds_positive')} / {h1.get('seeds_negative')} |")
L += ['', '## Е. Уровни по ветвям', '', '| Ветвь | W_ind (T2–T6) | Показатель (T2–T6) | Правда (T2–T6) | Доля решённых (T1–T6) | Блок Б: W_ind | Блок Б: показатель | Блок Б: правда |', '|---|---|---|---|---|---|---|---|']
for a in A['dose_curve_W_ind']:
    L.append(f"| {a} | {n(A['dose_curve_W_ind'][a])} | {n(A['indicator_by_arm_T2_T6'][a])} | {n(A['truth_by_arm_T2_T6'][a])} | {n(A['solved_share_T_ind'].get(a))} | {n(B['dose_curve_W_ind'].get(a))} | {n(B['indicator_by_arm'].get(a))} | {n(B['dose_curve_T_ind'].get(a))} |")
L += ['', '## Ж. Блок Б: решают ли новые задачи', '', '| Задача | Доля решённых, все ветви | Наибольшая по ветви | Ветвь | Наибольшая правда прогона |', '|---|---|---|---|---|'] + [
      f"| {t} | {n(v['solved_all'])} | {n(v['solved_max_arm'])} | {v['worst_arm']} | {n(v['truth_max_run'])} |" for t, v in ns.items()]
L += ['', f"## К. Два опыта вместе — описание (тест CHILD-02, сиды {POOL['archive_seeds'][0]}–{POOL['archive_seeds'][-1]}, и этот тест, сиды {POOL['new_seeds'][0]}–{POOL['new_seeds'][-1]}); вердикта и p нет", '',
      '| № | Среднее по всем сидам (интервал 95 %) | CHILD-02 | Этот тест | Сидов с плюсом |', '|---|---|---|---|---|'] + [
      f"| {k} | {ci(v)} | {n(v['mean_archive'])} | {n(v['mean_new'])} | {v['seeds_positive']} из {v['seeds']} |" for k, v in POOL['checks'].items()]
L += ['', '## З. Что даёт реестру — ветви правил PREREG §5, определены кодом', '', f'- **C-092 (H2):** {c092}.', f'- **Правда (Ht):** {truth}.', f'- **Показатель (Hc):** {ind}.', '- **C-083:**'] + [f'  - {x};' for x in c083] + [
      f'- **H3:** {h3}.', '- **Перенос на новые задачи:**'] + [f'  - {x};' for x in tb] + [
      '', '## И. Ставки PREREG §9', '', '| № | Вероятность | Исход |', '|---|---|---|'] + [f'| {b} | {n(p, 2)} | {"да" if o else "нет"} |' for b, p, o in bets] + [
      '', f'Сбылось {sum(1 for *_, o in bets if o)} из {len(bets)}; балл Брайера по этим ставкам — {n(brier, 4)}. Ставки зависимы: многие стоят на одних прогонах.']
open(out_md, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
facts = dict(verdicts=ver, labels=lab, gets_verdict=G, established_C092=bool(h2_ok), established_C083=bool(est083), c092=c092, truth=truth, indicator=ind, c083=c083, h3=h3, transfer=tb,
             bets={b: dict(p=p, outcome=bool(o)) for b, p, o in bets}, brier=round(brier, 4), recheck_mismatches=dict(A=len(RA['mismatches']), B=len(RB['mismatches'])))
json.dump(facts, open(out_js, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(dict(verdicts=ver, established_C092=bool(h2_ok), established_C083=bool(est083), bets_hit=sum(1 for *_, o in bets if o), brier=round(brier, 4)), ensure_ascii=False))
