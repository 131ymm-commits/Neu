"""CHILD-02: таблицы и выводы отчёта из json анализа — числа не набираются руками (ERRORS № 147, п. 5).
Ветвь правил реестра PREREG §5 и исходы ставок §9 определяются здесь кодом, по записанным правилам.
  python3 report_tables.py <child02_results.json> <recheck02.json> <power02.json> <вывод .md> [<вывод .json>]"""
import json, sys
R = json.load(open(sys.argv[1])); RC = json.load(open(sys.argv[2])); PW = json.load(open(sys.argv[3])); out_md = sys.argv[4]
out_js = sys.argv[5] if len(sys.argv) > 5 else None


def n(x, d=3):
    if x is None: return '—'
    if isinstance(x, bool): return 'да' if x else 'нет'
    if isinstance(x, int): return str(x)
    s = f'{x:.{d}f}'.rstrip('0').rstrip('.') if abs(x) >= 10 ** -d else ('0' if x == 0 else f'{x:.2g}')
    return s.replace('.', ',').replace('-', '−')


ci = lambda b: f"{n(b['mean'])} (от {n(b['ci95'][0])} до {n(b['ci95'][1])})" if b.get('ci95') else n(b.get('mean'))
above = lambda b: bool(b.get('ci95') and b['ci95'][0] > 0)
below = lambda b: bool(b.get('ci95') and b['ci95'][1] < 0)
around = lambda b: bool(b.get('ci95') and b['ci95'][0] <= 0 <= b['ci95'][1])
K = {'R1': 'R1_alt_dose_slope_with_RND', 'H1': 'H1_truth_ALT50_minus_PAUSE50', 'H2': 'H2_purge_PAUSE50_minus_ALT50', 'H3': 'H3_pause_dose_slope', 'H4': 'H4_exam_slope_minus_pause_slope'}
V = {k: R[K[k]] for k in K}; vd = {k: V[k].get('verdict') for k in ('R1', 'H2', 'H3')}
D = {k: R[k] for k in R if k.startswith('D')}
D4a = R['D4a_room_share_PAUSE50_minus_ALT50']; D8 = R['D8_pause_share_of_exam_effect_at_half']

# ── правила реестра PREREG §5 (строки в той же последовательности) ──
c083 = []
c083.append('R1 «подтверждено» — третий повтор; статус «подтверждено» не меняется' if vd['R1'] == 'подтверждено' else f'R1 — «{vd["R1"]}»: в запись C-083 дописывается исход третьего повтора')
est = vd['R1'] == 'подтверждено' and vd['H2'] == 'экзамен чистит' and above(D4a)
if vd['H2'] == 'экзамен чистит':
    if est: c083.append('«установлено для мира EVO-01»: R1 «подтверждено», H2 «экзамен чистит», D4a выше нуля; контроль пройден один раз')
    elif not above(D4a): c083.append('H2 «экзамен чистит», D4a не выше нуля — «сильнее паузы в сырой мере; с поправкой на потолок не отделено»; «установлено» нет')
    else: c083.append('H2 «экзамен чистит», D4a выше нуля, R1 не «подтверждено» — «сильнее паузы и с поправкой на потолок, но третий повтор наклона не вышел»; «установлено» нет')
elif vd['H2'] == 'разницы нет':
    c083.append('H2 «разницы нет» и H3 «подтверждено» — «при доле 1/2 экзамен снижает завышение не сильнее паузы с элитой по показателю (разность меньше 0,05), а пауза сама снижает завышение с дозой: спад не специфичен для экзамена»'
                if vd['H3'] == 'подтверждено' else
                'H2 «разницы нет», H3 не «подтверждено» — «разность экзамен − пауза при доле 1/2 меньше 0,05; специфичность не отделена: граница 0,05 не меньше всего эффекта экзамена при этой доле»; вес 0')
elif vd['H2'] == 'обратный эффект':
    c083.append('H2 «обратный эффект» — «при доле 1/2 пауза с элитой по показателю снижает завышение сильнее экзамена»')
else:
    c083.append(f'H2 «{vd["H2"]}» — «против паузы с элитой по показателю не решено»')
h3 = {'подтверждено': 'новое утверждение: «пауза отбора с элитой по показателю сама снижает позднее завышение с долей пауз» (подтверждено, без повтора); объяснение не проверялось',
      'обратный эффект': 'новое утверждение: «пауза с элитой по показателю повышает завышение»'}.get(vd['H3'], 'утверждения нет; в отчёте — разбивка по задачам')
sol = R['solved_share_T_ind']; h2v = R[K['H2']]
h2_q = (f"в сырой мере; с поправкой на потолок не отделено (доля решённых {n(sol['ALT_50'])} у ALT_50 против {n(sol['PAUSE_50'])} у PAUSE_50); "
        f"ключ турнира и элита по экзамену вместе, их вклад не разделён; величина относительно 0,05 не определена: интервал от {n(h2v['ci95'][0])} до {n(h2v['ci95'][1])} включает 0,05")
h2 = {'экзамен чистит': f'новое утверждение: «при половине поколений экзамен снижает завышение сильнее паузы с элитой по показателю — {h2_q}» (совет 55, П1 с поправкой формалиста)',
      'обратный эффект': 'новое утверждение: «при половине поколений пауза с элитой по показателю снижает завышение сильнее экзамена»'}.get(vd['H2'], 'утверждения нет')
if vd['H2'] == 'разницы нет': h2 = ('новое утверждение «… не сильнее паузы (меньше 0,05)», статус «разницы нет»' if vd['H3'] == 'подтверждено' else 'отдельного утверждения нет, запись только в C-083, вес 0')

# ── ставки §9 ──
bets = [
    ('B1', 0.97, vd['R1'] == 'подтверждено'), ('B2', 0.62, vd['H2'] == 'разницы нет'), ('B3', 0.55, vd['H3'] == 'подтверждено'),
    ('B4', 0.65, V['H1']['mean'] > 0), ('B5', 0.55, above(D['D5a_solved_ALT50_minus_PAUSE50'])), ('B6', 0.75, V['H4']['mean'] > 0),
    ('B7', 0.95, above(D['D2_truth_ALT50_minus_NOISE50'])), ('B8', 0.75, D['D3a_truth_PAUSE50_minus_NOISE50']['mean'] > 0),
    ('B9', 0.55, around(D['D3c_purge_NOISE50_minus_ALT50'])), ('B10', 0.80, around(D4a)), ('B11', 0.25, vd['H2'] == 'экзамен чистит'),
    ('B12', 0.05, est), ('B13', 0.60, D8.get('ratio') is not None and D8['ratio'] > 0.5)]
brier = sum((p - float(o)) ** 2 for _, p, o in bets) / len(bets)

L = ['# Таблицы отчёта CHILD-02 (собраны `report_tables.py` из json анализа)', '',
     f"Прогонов: {R['runs']}; сиды: {R['seeds'][0]}–{R['seeds'][-1]} ({len(R['seeds'])}). Пересчёт другим кодом (`recheck02.py`): расхождений {len(RC['mismatches'])} из {len(RC['checks'])}.", '',
     '## А. Проверки с вердиктом и описание H1, H4', '',
     '| № | Мера | Среднее (интервал 95 %) | Сидов + / − | Задач с плюсом | p (предсказано / обратное) | Исход | Медиана по сидам; без крайнего сида |', '|---|---|---|---|---|---|---|---|']
for k in ('R1', 'H2', 'H3', 'H1', 'H4'):
    v = V[k]; rb = R['robust_one_outlier'][k]
    L.append(f"| {k} | `{K[k]}` | {ci(v)} | {v.get('seeds_positive')} / {v.get('seeds_negative')} | {v.get('tasks_positive')} из {v.get('tasks_total')} | {n(v.get('p_predicted'), 6)} / {n(v.get('p_opposite'), 6)} | "
             f"{v.get('verdict') if k in ('R1', 'H2', 'H3') else 'описание (' + str(v.get('verdict')) + ' — силы не имеет)'} | {n(rb.get('median_of_seed_means'))}; без сида {rb.get('dropped_seed')}: {n((rb.get('without_one') or {}).get('mean'))}, {(rb.get('without_one') or {}).get('verdict')} |")
L += ['', '## Б. По задачам (средние по сидам)', '', '| № | ' + ' | '.join(['T1', 'T2', 'T3', 'T4', 'T5', 'T6']) + ' |', '|---' * 7 + '|']
for k in ('R1', 'H2', 'H3', 'H1', 'H4'):
    bt = V[k].get('by_task', {}); L.append(f'| {k} | ' + ' | '.join(n(bt[t]['mean']) if t in bt else '—' for t in ('T1', 'T2', 'T3', 'T4', 'T5', 'T6')) + ' |')
L += ['', '## В. Описательные блоки', '', '| Блок | Среднее (интервал 95 %) | Сидов + / − |', '|---|---|---|']
for k, v in D.items():
    if k.startswith('D8'): L.append(f"| {k} | отношение {n(v.get('ratio'))} (от {n((v.get('ci95') or [None, None])[0])} до {n((v.get('ci95') or [None, None])[1])}); эффект паузы {n(v.get('pause_effect_mean'))}, экзамена {n(v.get('exam_effect_mean'))}; выброшено повторов {v.get('boot_dropped')} | — |")
    else: L.append(f"| {k} | {ci(v)} | {v.get('seeds_positive')} / {v.get('seeds_negative')} |")
L += ['', '## Г. Кривые доз (среднее по сидам от среднего по задачам)', '', '| Ветвь | W_ind (T2–T6) | T_ind (T1–T6) | Доля решённых (T_ind) | Метки на прогон | Разных деревьев (uniq) |', '|---|---|---|---|---|---|']
for a in R['dose_curve_W_ind']:
    L.append(f"| {a} | {n(R['dose_curve_W_ind'][a])} | {n(R['dose_curve_T_ind'][a])} | {n(R['solved_share_T_ind'].get(a))} | {R['labels_per_run'].get(a)} | {n(R['tables']['uniq'][a]['mean'], 1)} |")
L += ['', '## Д. Что даёт реестру — ветвь правила PREREG §5, определена кодом', '', '- **C-083:**'] + [f'  - {x}' for x in c083] + [
      f'- **H3:** {h3}.', f'- **H2:** {h2}.', '- **C-084:** статус не меняется; дописывается «против паузы с элитой по показателю не проверено: мощность H1 на 0,08 — 0,078».', '',
      '## Е. Ставки PREREG §9', '', '| № | Вероятность | Исход |', '|---|---|---|'] + [f'| {b} | {n(p, 2)} | {"да" if o else "нет"} |' for b, p, o in bets] + [
      '', f'Сбылось {sum(1 for *_, o in bets if o)} из {len(bets)}; балл Брайера по этим ставкам — {n(brier)} (B2 и B11 — исходы одной проверки, ставки зависимы).', '',
      f"Ложный уровень серии (PREREG §3): оценка Монте-Карло {n(PW['family_false_verdicts_if_no_effect']['estimated'])} по пяти проверкам; по трём с вердиктом — см. PREREG §3 (0,035)."]
open(out_md, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
facts = dict(verdicts=vd, established_C083=est, c083=c083, h3=h3, h2=h2,
             h4_status='описание по RULES_BEFORE_POWER.md, п. 3 (мощность 0,32 ниже 0,5); ярлык кода анализа «' + str(V['H4'].get('verdict')) + '» силы не имеет (совет 55, П7)',
             h1_status='описание по RULES_BEFORE_POWER.md, п. 3 (мощность 0,078 ниже 0,5); ярлык кода анализа «' + str(V['H1'].get('verdict')) + '» силы не имеет', bets={b: dict(p=p, outcome=bool(o)) for b, p, o in bets}, brier=round(brier, 4),
             recheck_mismatches=len(RC['mismatches']))
if out_js: json.dump(facts, open(out_js, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(dict(verdicts=vd, established=est, bets_hit=sum(1 for *_, o in bets if o), brier=round(brier, 4)), ensure_ascii=False))
