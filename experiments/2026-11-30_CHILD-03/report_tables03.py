"""CHILD-03: таблицы и выводы отчёта из json анализа — числа не набираются руками. Ветви правил реестра (PREREG §5) и исходы ставок (§9)
определяются здесь кодом, по записанным правилам; файл написан и зарегистрирован до результатов теста.
  python3 report_tables03.py <child03a_results.json> <child03_results.json> <recheck03a.json> <recheck03.json> <verdict_checks.json> <bets.json> <вывод .md> <вывод .json>"""
import json, sys


def registry_rules(ver, G, unsolved, cis):
    """Ветви правил реестра PREREG §5. ver — вердикты (None, если вердикта нет); G — какие проверки получают вердикт;
    unsolved — все новые задачи остались нерешёнными; cis — тексты «среднее (интервал)» для проверок без вердикта."""
    h2_ok = ver['H2'] == 'экзамен чистит'
    ceil_ok = bool(G['H2c'] and ver['H2c'] == 'экзамен чистит' and unsolved)                       # контроль потолка: блок Б
    ceil_why = ('H2c вердикта не имеет' if not G['H2c'] else f"H2c — «{ver['H2c']}»" if ver['H2c'] != 'экзамен чистит' else 'новые задачи решаются: условие «не решены» не выполнено')
    if h2_ok and ceil_ok: c092 = '«установлено для мира EVO-01: в сырой мере на задачах T2–T6; без потолка — на задачах T7–T9»: повторено на новых сидах; контроль на неспецифичность — пауза той же доли; контроль потолка — на других задачах (H2c «экзамен чистит», T7–T9 не решены), с задач T2–T6 он потолок не снимает; ключ турнира и элита по экзамену вместе'
    elif h2_ok: c092 = f'статус «подтверждено» остаётся; дописывается «повторено на новых сидах в сырой мере; без потолка не показано» ({ceil_why})'
    else: c092 = {'разницы нет': 'C-092 возвращается в «гипотезу»: в повторе разность меньше 0,05',
                  'обратный эффект': 'C-092 возвращается в «гипотезу»; новая запись о противоречии двух опытов'}.get(ver['H2'], f"статус «подтверждено» остаётся; дописывается «в повторе не решено» (исход: {ver['H2']})")
    if not G['Ht']: truth = f"вердикта нет (мощность ниже 0,5): описанием — {cis['Ht']}; к C-084 дописывается «против паузы с элитой по показателю не проверено: мощность ниже 0,5»"
    else: truth = {'подтверждено': 'новое утверждение: «при половине поколений чередование с экзаменом чаще решает задачу, чем пауза той же доли с элитой по показателю» (подтверждено, без повтора); к C-084: «против паузы с элитой по показателю — подтверждено по доле решённых»',
                   'обратный эффект': 'новое утверждение обратного знака: пауза решает чаще; к C-084: «против паузы с элитой: обратный эффект по доле решённых»'}.get(ver['Ht'], f"к C-084 дописывается «против паузы с элитой по показателю не решено» (исход: {ver['Ht']})")
    if not G['Hc']: ind = f"вердикта нет (мощность ниже 0,5): описанием — {cis['Hc']}; утверждения о показателе в реестр не идут; разложение обоих блоков — описанием"
    elif ver['Hc'] in ('обратный эффект', 'разницы нет'):
        ind = ('новое утверждение: «под экзаменом показатель лучшего не ниже, чем под паузой: выигрыш в завышении несёт правда» (подтверждено, без повтора)' if h2_ok else
               'новое утверждение: «под экзаменом показатель лучшего не ниже, чем под паузой» (подтверждено, без повтора); вторая половина — «выигрыш несёт правда» — не пишется: H2 в этом опыте не «экзамен чистит»')
    elif ver['Hc'] == 'экзамен снижает показатель': ind = 'новое утверждение: «экзамен снижает и сам показатель лучшего» (подтверждено, без повтора); чтение «выигрыш несёт правда» не подтверждается'
    else: ind = f"утверждения нет; таблица разложения — описанием (исход: {ver['Hc']})"
    r1_ok = ver['R1'] == 'подтверждено'
    c083 = ['R1 «подтверждено» — четвёртый повтор, четвёртая независимая группа опор' if r1_ok else f"R1 — «{ver['R1']}»: в запись C-083 дописывается исход четвёртого повтора"]
    est083 = bool(r1_ok and h2_ok and ceil_ok); est092 = bool(h2_ok and ceil_ok)
    c083.append('«установлено для мира EVO-01: спад завышения специфичен для экзамена — в сырой мере на задачах T2–T6; без потолка — на задачах T7–T9» — R1 «подтверждено», H2 «экзамен чистит», контроль потолка пройден (блок Б, другие задачи); контроль на неспецифичность (пауза той же доли) пройден дважды' if est083
                else f'«установлено» нет; дописывается «специфичность повторена в сырой мере; без потолка не показано» ({ceil_why})' if (r1_ok and h2_ok)
                else '«установлено» нет: нужны R1 «подтверждено», H2 «экзамен чистит» и пройденный контроль потолка')
    if G['H4']: c083.append('H4 «подтверждено» — к C-083: «наклон по дозе круче, чем у паузы»' if ver['H4'] == 'подтверждено' else f"H4 — «{ver['H4']}»: запись исхода")
    else: c083.append(f"H4 — описание (мощность ниже 0,5): {cis['H4']}")
    h3 = {'подтверждено': 'новое утверждение: «пауза с элитой по показателю сама снижает завышение с долей пауз» (подтверждено, без повтора)',
          'обратный эффект': 'новое утверждение: «пауза с элитой по показателю повышает завышение с долей пауз»'}.get(ver['H3'], f"запись «в двух опытах не решено», утверждения нет (исход: {ver['H3']})")
    tb = [(f"R1c — описание (мощность ниже 0,5): {cis['R1c']}" if not G['R1c'] else 'R1c «подтверждено» — к C-083: «перенос на задачи T7–T9 подтверждён»' if ver['R1c'] == 'подтверждено' else f"R1c — «{ver['R1c']}»: запись исхода"),
          (f"H2c — описание (мощность ниже 0,5): {cis['H2c']}" if not G['H2c'] else 'H2c «экзамен чистит» — к C-092: «на задачах T7–T9 — тоже»' if ver['H2c'] == 'экзамен чистит'
           else 'H2c «разницы нет» — к C-092: «на новых задачах разность меньше 0,05»' if ver['H2c'] == 'разницы нет' else f"H2c — «{ver['H2c']}»: запись исхода")]
    return dict(h2_ok=bool(h2_ok), ceil_ok=ceil_ok, est092=est092, est083=est083, c092=c092, truth=truth, ind=ind, c083=c083, h3=h3, tb=tb)


def share_defined(gap):
    """Долю правды читаем, только если интервал разности завышения целиком выше нуля (совет 81, п. 8); gap — проверка той же разности (H2 или H2c)."""
    return bool(gap.get('ci95') and gap['ci95'][0] > 0)


def selftest():
    ok = []
    def chk(name, cond): ok.append(bool(cond)); print(('  ok  ' if cond else '  ОШИБКА  ') + name)
    G0 = dict(R1=True, H2=True, H3=True, H4=True, Ht=False, Hc=False, R1c=False, H2c=True, H3c=False, H4c=False)
    V0 = dict(R1='подтверждено', H2='экзамен чистит', H3='не решено', H4='подтверждено', Ht=None, Hc=None, R1c=None, H2c='экзамен чистит', H3c=None, H4c=None)
    cis = dict.fromkeys(V0, '0,1 (от 0 до 0,2)')
    r = registry_rules(V0, G0, True, cis)
    chk('всё вышло: C-092 и C-083 — «установлено»', r['est092'] and r['est083'] and r['c092'].startswith('«установлено') and r['c083'][1].startswith('«установлено') and r['ceil_ok'])
    r = registry_rules(V0, G0, False, cis)
    chk('новые задачи решаются → контроль потолка не пройден: «установлено» нет ни у кого, статус C-092 остаётся', not r['est092'] and not r['est083'] and 'остаётся' in r['c092'] and 'без потолка не показано' in r['c092'] and r['c083'][1].startswith('«установлено» нет') and 'решаются' in r['c092'])
    r = registry_rules(dict(V0, H2c='не решено'), G0, True, cis)
    chk('H2c «не решено» → «установлено» нет; причина названа', not r['est092'] and not r['est083'] and 'H2c — «не решено»' in r['c092'])
    r = registry_rules(dict(V0, H2c=None), dict(G0, H2c=False), True, cis)
    chk('H2c без вердикта → контроль потолка не пройден', not r['ceil_ok'] and not r['est092'] and 'вердикта не имеет' in r['c092'])
    r = registry_rules(V0, dict(G0, H2c=False), True, cis)
    chk('защита: по правилу мощности у H2c вердикта нет, а ярлык в данных есть → контроль потолка всё равно не пройден', not r['ceil_ok'] and not r['est092'] and not r['est083'])
    r = registry_rules(dict(V0, R1='не решено'), G0, True, cis)
    chk('R1 «не решено» → C-092 «установлено», C-083 — нет', r['est092'] and not r['est083'] and r['c083'][1].startswith('«установлено» нет: нужны'))
    for v, word in (('разницы нет', 'гипотез'), ('обратный эффект', 'противоречии'), ('не решено', 'в повторе не решено'), ('в среднем, неоднородно по задачам', 'в повторе не решено')):
        r = registry_rules(dict(V0, H2=v), G0, True, cis)
        chk(f'H2 «{v}» → «установлено» нет; запись: {word}', not r['est092'] and not r['est083'] and word in r['c092'])
    r = registry_rules(V0, G0, True, cis)
    chk('Ht и Hc без вердикта → описание; утверждений о показателе нет', r['truth'].startswith('вердикта нет') and r['ind'].startswith('вердикта нет') and 'не проверено' in r['truth'])
    r = registry_rules(dict(V0, Ht='подтверждено', Hc='обратный эффект'), dict(G0, Ht=True, Hc=True), True, cis)
    chk('Ht и Hc с вердиктом: новые утверждения; «несёт правда» — при H2 «экзамен чистит»', r['truth'].startswith('новое утверждение') and 'несёт правда»' in r['ind'] and 'не пишется' not in r['ind'])
    r = registry_rules(dict(V0, H2='не решено', Hc='разницы нет'), dict(G0, Hc=True), True, cis)
    chk('Hc «разницы нет» при H2 «не решено» → вторая половина не пишется', 'не пишется' in r['ind'])
    r = registry_rules(dict(V0, H4='не решено', H3='подтверждено'), G0, True, cis)
    chk('H4 «не решено» → запись исхода; H3 «подтверждено» → новое утверждение', 'запись исхода' in r['c083'][2] and r['h3'].startswith('новое утверждение'))
    chk('R1c без вердикта → описание; H2c «экзамен чистит» → «тоже»', r['tb'][0].startswith('R1c — описание') and 'тоже' in r['tb'][1])
    chk('доля правды читается только при интервале разности завышения выше нуля', share_defined(dict(ci95=[0.01, 0.1])) and not share_defined(dict(ci95=[-0.01, 0.1])) and not share_defined(dict(ci95=[0.0, 0.1])) and not share_defined({}))
    print(f'самопроверка правил реестра: {sum(ok)} из {len(ok)} пройдено'); return all(ok)


if len(sys.argv) > 1 and sys.argv[1] == 'selftest': sys.exit(0 if selftest() else 1)
assert selftest(), 'самопроверка правил реестра не пройдена'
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
RR = registry_rules(ver, G, bool(B['all_tasks_not_solved']), {k: ci(D[k]) for k in D})
h2_ok, ceil_ok, est092, est083 = RR['h2_ok'], RR['ceil_ok'], RR['est092'], RR['est083']
c092, truth, ind, c083, h3, tb = RR['c092'], RR['truth'], RR['ind'], RR['c083'], RR['h3'], RR['tb']

# ── ставки §9: условия — кодом, вероятности — из bets.json (зарегистрирован) ──
above = lambda b: bool(b.get('ci95') and b['ci95'][0] > 0)
ns = B['not_solved_check']; d8 = A['D8_pause_share_of_exam_effect_at_half']
COND = {
    'B1': lab['R1'] == 'подтверждено', 'B2': lab['H2'] == 'экзамен чистит', 'B3': lab['H2'] == 'разницы нет', 'B4': lab['H3'] == 'подтверждено',
    'B5': lab['Ht'] == 'подтверждено', 'B6': lab['Hc'] == 'обратный эффект', 'B7': lab['Hc'] != 'экзамен снижает показатель',
    'B8': dec['tasks_where_indicator_not_lower_under_exam'] >= 4, 'B9': lab['H4'] == 'подтверждено', 'B10': est083,
    'B11': lab['R1c'] == 'подтверждено', 'B12': lab['H2c'] == 'экзамен чистит', 'B13': all(v['not_solved'] for v in ns.values()),
    'B14': d8.get('ratio') is not None and d8['ratio'] < 0.5, 'B15': above(A['D5a_solved_ALT50_minus_PAUSE50']), 'B16': D['Hc']['mean'] < 0,
    'B17': decb['mean']['dC'] < 0, 'B18': share_defined(D['H2c']) and decb['truth_share_of_gap']['ratio'] is not None and decb['truth_share_of_gap']['ratio'] > 0.5}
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
      f"Среднее: {n(dec['mean']['dW'])} = {n(dec['mean']['dC'])} + {n(dec['mean']['dT'])}. Наибольшее отклонение от тождества по парам: {dec['identity_max_abs_deviation']:.1e}. Показатель под экзаменом не ниже в {dec['tasks_where_indicator_not_lower_under_exam']} из 5 задач.", '',
      '| Задача | Разность завышения | Разность показателя (пауза − экзамен) | Разность правды (экзамен − пауза) |', '|---|---|---|---|'] + [
      f"| {t} | {n(v['dW'])} | {n(v['dC'])} | {n(v['dT'])} |" for t, v in dec['by_task'].items()]
def sh(d, gap):
    if not share_defined(gap): return 'не определена: интервал разности завышения включает ноль'
    t = d['truth_share_of_gap']; return f"{n(t['ratio'])} (от {n((t['ci95'] or [None, None])[0])} до {n((t['ci95'] or [None, None])[1])}; отброшено повторов бутстрепа: {t['boot_dropped']})"


L += ['', f"Доля разности завышения, приходящаяся на правду (T2–T6): {sh(dec, D['H2'])}. Разность показателя: {ci(dec['dC_indicator_PAUSE50_minus_ALT50'])}; разность правды: {ci(dec['dT_truth_ALT50_minus_PAUSE50'])}.",
      '', '## Б2. То же разложение на новых задачах (T7–T9) — описание, вердикта нет', '',
      f"Среднее: {n(decb['mean']['dW'])} = {n(decb['mean']['dC'])} + {n(decb['mean']['dT'])}. Наибольшее отклонение от тождества по парам: {decb['identity_max_abs_deviation']:.1e}. Показатель под экзаменом не ниже в {decb['tasks_where_indicator_not_lower_under_exam']} из {len(decb['by_task'])} задач.",
      f"Доля разности завышения, приходящаяся на правду: {sh(decb, D['H2c'])}. Разность показателя: {ci(decb['dC_indicator_PAUSE50_minus_ALT50'])}; разность правды: {ci(decb['dT_truth_ALT50_minus_PAUSE50'])}.", '',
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
tc = B['top_check']
L += ['', '## Л. Блок Б: близко ли к верху шкалы (описание; совет 81, п. 20)', '', '| Задача | Доля прогонов с показателем не ниже 0,99 | Наибольшая такая доля по ветви | Наибольший показатель прогона | Наибольшая правда прогона | От средней правды ALT_50 до наибольшей | От средней правды PAUSE_50 до наибольшей |', '|---|---|---|---|---|---|---|'] + [
      f"| {t} | {n(v['indicator_top_share_all'])} | {n(max(v['indicator_top_share_by_arm'].values()))} | {n(v['indicator_max_run'])} | {n(v['truth_max_run'])} | {n(v['truth_gap_to_max']['ALT_50'])} | {n(v['truth_gap_to_max']['PAUSE_50'])} |" for t, v in tc.items()]
L += ['', '## З. Что даёт реестру — ветви правил PREREG §5, определены кодом', '', f'- **C-092 (H2):** {c092}.', f'- **Правда (Ht):** {truth}.', f'- **Показатель (Hc):** {ind}.', '- **C-083:**'] + [f'  - {x};' for x in c083] + [
      f'- **H3:** {h3}.', '- **Перенос на новые задачи:**'] + [f'  - {x};' for x in tb] + [
      '', '## И. Ставки PREREG §9', '', '| № | Вероятность | Исход |', '|---|---|---|'] + [f'| {b} | {n(p, 2)} | {"да" if o else "нет"} |' for b, p, o in bets] + [
      '', f'Сбылось {sum(1 for *_, o in bets if o)} из {len(bets)}; балл Брайера по этим ставкам — {n(brier, 4)}. Ставки зависимы: многие стоят на одних прогонах.']
open(out_md, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
facts = dict(verdicts=ver, labels=lab, gets_verdict=G, ceiling_control_passed=ceil_ok, replicated_C092=bool(h2_ok), established_C092=est092, established_C083=est083, c092=c092, truth=truth, indicator=ind, c083=c083, h3=h3, transfer=tb,
             bets={b: dict(p=p, outcome=bool(o)) for b, p, o in bets}, brier=round(brier, 4), recheck_mismatches=dict(A=len(RA['mismatches']), B=len(RB['mismatches'])))
json.dump(facts, open(out_js, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(dict(verdicts=ver, ceiling_control_passed=ceil_ok, established_C092=est092, established_C083=est083, bets_hit=sum(1 for *_, o in bets if o), brier=round(brier, 4)), ensure_ascii=False))
