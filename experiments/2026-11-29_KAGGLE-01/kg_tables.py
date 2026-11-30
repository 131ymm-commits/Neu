"""KAGGLE-01: таблицы отчёта из файлов вердиктов — чтобы числа не набирались руками. Написан до выгрузки тестовой части.
  python3 kg_tables.py <вердикты .json> <пилотные вердикты .json> <выход .md>"""
import json, sys
V = json.load(open(sys.argv[1])); P = json.load(open(sys.argv[2]))
def n(x, d=3):
    if x is None: return '—'
    if isinstance(x, bool): return 'да' if x else 'нет'
    if isinstance(x, int): return str(x)
    s = f'{x:.{d}f}'.rstrip('0').rstrip('.') if abs(x) >= 10 ** -d else ('0' if x == 0 else f'{x:.2g}')
    return s.replace('.', ',').replace('-', '−')
def pv(x): return '—' if x is None else ('меньше 0,00001' if x < 1e-5 else f'{x:.5f}'.rstrip('0').rstrip('.').replace('.', ','))
KS = (('K1', 'K1_inflation_of_chosen', 'завышение выбранной подачи, в единицах шума'), ('K2', 'K2_dose_submissions', 'связь завышения с числом подач команды'),
      ('K3', 'K3_leaders_vs_formula', 'превышение спада лидеров над формулой'), ('K4', 'K4_fit_beyond_noise', 'завышение сверх выбора по шуму'))
out = []; W = out.append
for blk, title in (('main', 'А. Основной блок: проверки с вердиктом'), ('community', 'Б. Дополнительный блок Community (описательно)')):
    W(f"### {title} — соревнований {V[blk]['competitions']}\n")
    W('| № | Мера | В пилоте: среднее | Среднее | Медиана | Интервал 95 % | p вверх (оценка Монте-Карло) | p вниз | Доля соревнований выше нуля | Исход |'); W('|---|---|---|---|---|---|---|---|---|---|')
    for num, key, name in KS:
        b = V[blk][key]; pm = P[blk][key].get('mean')
        W(f"| {num} | {name} | {n(pm)} | {n(b.get('mean'))} | {n(b.get('median'))} | {'—' if 'ci95' not in b else 'от ' + n(b['ci95'][0]) + ' до ' + n(b['ci95'][1])} | {pv(b.get('p_up'))} | {pv(b.get('p_down'))} | {n(b.get('share_positive'))} | {b.get('verdict')} |")
    W('\nПо разделам (среднее; в скобках число соревнований):\n')
    segs = sorted({s for _, key, _ in KS for s in V[blk][key].get('by_segment', {})})
    W('| Мера | ' + ' | '.join(segs) + ' |'); W('|---|' + '---|' * len(segs))
    for num, key, _ in KS:
        W(f'| {num} | ' + ' | '.join((f"{n(V[blk][key]['by_segment'][s]['mean'])} ({V[blk][key]['by_segment'][s]['n']})" if s in V[blk][key].get('by_segment', {}) else '—') for s in segs) + ' |')
    W('\nКонтроли и описания (по соревнованиям):\n')
    W('| Величина | Среднее | Медиана | Интервал 95 % | Доля выше нуля | Соревнований |'); W('|---|---|---|---|---|---|')
    names = dict(z_priv_median='подача, лучшая по закрытому счёту (контроль)', z_last_median='последняя подача команды', z_rand_median='случайная подача', best_minus_last='лучшая по показателю минус последняя',
                 K2p_spearman_zpriv_n='связь контроля по закрытому счёту с числом подач', K2last_spearman_zlast_n='связь завышения последней подачи с числом подач',
                 rho='связь открытой и закрытой таблиц (ранговые метки)', gap_top='спад верхней десятой части команд', gap_formula='спад по формуле (1 − связь)·сила отбора',
                 neff_of_median_z='число независимых выборов', median_n='подач на команду (медиана)', z_ceiling_at_median_n='потолок чистого шума при таком числе подач',
                 K1_share_positive='доля команд с завышением выше нуля', z_median_n_5_9='завышение при 5–9 подачах', z_median_n_10_19='при 10–19', z_median_n_20_49='при 20–49', z_median_n_50_plus='при 50 и больше')
    for k, nm in names.items():
        d = V[blk]['descriptive'].get(k)
        if d: W(f"| {nm} | {n(d['mean'])} | {n(d['median'])} | от {n(d['ci95'][0])} до {n(d['ci95'][1])} | {n(d['share_positive'])} | {d['n']} |")
    for name, title2 in (('by_era', 'По сроку окончания'), ('by_public_share', 'По доле открытой части теста')):
        W(f'\n{title2} (средние):\n'); W('| Группа | Соревнований | K1 | K2 | K3 | K4 |'); W('|---|---|---|---|---|---|')
        for g, d in V[blk][name].items(): W(f"| {g} | {d['n']} | {n(d['K1'])} | {n(d['K2'])} | {n(d['K3'])} | {n(d['K4'])} |")
    W('')
c = V['counts']; W(f"Соревнований с годными подачами: {c['total']}; пригодных: {c['usable']}; отброшено за одинаковые счета: {c['same_scores']}; с мерами внутри команд: {c['with_team_measures']}.")
open(sys.argv[3], 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print(sys.argv[3], len(out), 'строк')
