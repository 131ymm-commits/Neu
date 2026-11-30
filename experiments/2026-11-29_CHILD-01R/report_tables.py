"""CHILD-01R: таблицы отчёта из facts.json — чтобы числа отчёта не набирались руками. Написан до прогона.
  python3 report_tables.py [archive|test] → report_tables.md (для archive — report_tables_archive.md: сухой прогон на первом тесте)"""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); mode = sys.argv[1] if len(sys.argv) > 1 else 'test'
F = json.load(open(os.path.join(H, 'facts_archive.json' if mode == 'archive' else 'facts.json'))); FP = F['first']
def n(x, d=3):
    if x is None: return '—'
    if isinstance(x, bool): return 'да' if x else 'нет'
    if isinstance(x, int): return str(x)
    s = f'{x:.{d}f}'.rstrip('0').rstrip('.') if abs(x) >= 10 ** -d else ('0' if x == 0 else f'{x:.2g}')
    return s.replace('.', ',').replace('-', '−')
def ci(b): return '—' if b.get('ci') is None else f"от {n(b['ci'][0])} до {n(b['ci'][1])}"
def pv(x): return '—' if x is None else ('меньше 0,000001' if x < 5e-7 else f'{x:.6f}'.rstrip('0').rstrip('.').replace('.', ','))
def seeds(b): return '—' if b.get('seeds_plus') is None else f"{b['seeds_plus']} / {b['seeds_minus']} / {b.get('seeds_zero', 0)}"
def tasks(b): return f"{b['tasks_plus']} из {b['tasks_total']}"
out = []; W = out.append
W(f"<!-- сгенерировано report_tables.py из {'facts_archive.json' if mode == 'archive' else 'facts.json'}; прогонов {F['runs']}, сидов {F['seeds']} ({F['seed_first']}–{F['seed_last']}) -->\n")

MAIN = (('R1', 'P1a_dose_slope', 'минус наклон завышения показателя по доле экзаменов (T2–T6)'), ('R3', 'P3_truth_ALT50_vs_NOISE50', 'правда лучшего по показателю: ALT_50 − NOISE_50'),
        ('R4', 'P4_purge_NOISE50_minus_ALT50', 'завышение показателя: NOISE_50 − ALT_50 (T2–T6)'), ('R5', 'P5_popmean_truth_ALT25_vs_FINAL25', 'средняя правда популяции: ALT_25 − FINAL_25'),
        ('N1', 'P1b_inner_slope', 'минус внутренний наклон завышения, ALT_12…ALT_75 (T2–T6)'))
W('### А. Проверки с вердиктом\n')
W('| № | Мера | Первый тест: среднее и вердикт | Повтор: среднее по сидам | Интервал 95 % | p в сторону ожидания | p в обратную | Сиды: плюс / минус / ноль | Задач со знаком плюс | Вердикт повтора |')
W('|---|---|---|---|---|---|---|---|---|---|')
for num, key, name in MAIN:
    b = F[key]; f = FP[key]
    W(f"| {num} | {name} | {n(f['mean'])}; {f['verdict'] or 'без вердикта'} | {n(b['mean'])} | {ci(b)} | {pv(b['p_up'])} | {pv(b['p_down'])} | {seeds(b)} | {tasks(b)} | {b['verdict'] or 'без вердикта (описание)'} |")
b = F['P4_purge_NOISE50_minus_ALT50']
if 'within_sens_margin' in b: W(f"\nR4, чувствительность: интервал целиком внутри ±0,02 — {n(b['within_sens_margin'])}.")

W('\n### Б. Те же проверки по задачам (среднее по сидам; в скобках сиды плюс / минус / ноль)\n')
W('| Задача | ' + ' | '.join(k for k, _, _ in MAIN) + ' |'); W('|---|' + '---|' * len(MAIN))
for t in ('T1', 'T2', 'T3', 'T4', 'T5', 'T6'):
    row = []
    for _, key, _ in MAIN:
        x = F[key]['by_task'].get(t); row.append('—' if x is None else f"{n(x['mean'])} ({x['plus']} / {x['minus']} / {x['ties']})")
    W(f'| {t} | ' + ' | '.join(row) + ' |')

W('\n### В. Кривая доз: доля экзаменов и исход (поздние поколения)\n')
W('| Ветвь | Доля поколений с экзаменом | Свежих меток на прогон | Завышение показателя (T2–T6) | Остаток завышения | Правда рабочей элиты | Средняя правда популяции | Доля решённых |')
W('|---|---|---|---|---|---|---|---|')
T = F['tables']
for a, q in (('FIX', '0'), ('ALT_12', '1/8'), ('ALT_25', '1/4'), ('ALT_50', '1/2'), ('ALT_75', '3/4'), ('RND', '1')):
    ex = None if F['excess_share'] is None else F['excess_share'][a]
    W(f"| {a} | {q} | {F['labels_per_run'][a]} | {n(F['dose_W_ind'][a])} | {n(ex)} | {n(F['dose_T_key'][a])} | {n(T['mT'][a]['mean'])} | {n(F['secondary_solved_share'][a])} |")

W('\n### Г. Контроли и другие расписания\n')
W('| Ветвь | Свежих меток на прогон | Завышение показателя (T2–T6) | Правда рабочей элиты | Правда лучшего по показателю | Средняя правда популяции | Доля решённых |')
W('|---|---|---|---|---|---|---|')
for a in ('NOISE_25', 'NOISE_50', 'MIX_25', 'MIX_50', 'FINAL_25', 'FINAL_50', 'RND4', 'ALT_6_N64', 'ALT_25_T20'):
    W(f"| {a} | {F['labels_per_run'][a]} | {n(F['W_ind_T2_T6'][a])} | {n(T['T_key'][a]['mean'])} | {n(T['T_ind'][a]['mean'])} | {n(T['mT'][a]['mean'])} | {n(F['secondary_solved_share'][a])} |")

W('\n### Д. Описательные меры основного анализа (без вердикта)\n')
W('| Мера | Первый тест | Повтор: среднее по сидам | Интервал 95 % | Сиды: плюс / минус / ноль | Задач со знаком плюс |'); W('|---|---|---|---|---|---|')
for key, name in (('P2_exam_gradient_on_inflation', 'градиент отбора по экзамену на завышение при равной правде, ветвь FIX, T2–T6'),
                  ('D_P2_in_ALT50_exam_gens', 'то же в экзаменационных поколениях ALT_50'), ('D_SE_I_full_shift_FIX', 'полный сдвиг завышения при отборе по экзамену, ветвь FIX'),
                  ('D_noise_slope', 'минус наклон завышения через FIX, NOISE_25, NOISE_50'), ('D_purge_NOISE25_minus_ALT25', 'завышение: NOISE_25 − ALT_25'),
                  ('D_truth_ALT25_vs_NOISE25', 'правда лучшего по показателю: ALT_25 − NOISE_25'), ('D_truth_ALT25_vs_MIX25', 'правда: ALT_25 − MIX_25'),
                  ('D_P5_by_T_ind', 'R5 по правде лучшего по показателю: ALT_25 − FINAL_25'), ('D_P5_by_T_key', 'R5 по правде рабочей элиты: ALT_25 − FINAL_25'),
                  ('D_uniq_FINAL25_minus_ALT25', 'число разных программ в популяции (из 300): FINAL_25 − ALT_25')):
    b = F[key]; W(f"| {name} | {n(FP[key]['mean'])} | {n(b['mean'])} | {ci(b)} | {seeds(b)} | {tasks(b)} |")

W('\n### Е. Вторичные разборы (записаны до прогона; без вердикта)\n')
W('| Разбор | Что сравнивается | Среднее по сидам | Интервал 95 % | Сиды: плюс / минус | Сидов | Пар |'); W('|---|---|---|---|---|---|---|')
S = F['secondary']
for key, num, name in (('C1a_raw_both_unsolved_NOISE50_minus_ALT50', 'C1a', 'сырое завышение, NOISE_50 − ALT_50, обе ветви не решили'),
                       ('C1b_share_of_room_NOISE50_minus_ALT50', 'C1b', 'завышение как доля свободного места, NOISE_50 − ALT_50'),
                       ('C1c_raw_T3_only_NOISE50_minus_ALT50', 'C1c', 'сырое завышение, NOISE_50 − ALT_50, только T3'),
                       ('C1e_ratio_of_sums_NOISE50_minus_ALT50', 'C1e', 'сумма завышения к сумме свободного места по сиду, NOISE_50 − ALT_50, без отбора пар'),
                       ('C1e_ratio_of_sums_NOISE25_minus_ALT25', 'C1e, четверть', 'то же, NOISE_25 − ALT_25'),
                       ('C1d_raw_both_unsolved_NOISE25_minus_ALT25', 'C1d', 'сырое завышение, NOISE_25 − ALT_25, обе ветви не решили'),
                       ('C2a_equal_budget_inflation_slope', 'C2a', 'минус наклон завышения по доле при равном числе меток'),
                       ('C2b_inflation_ALT6N64_minus_ALT25', 'C2b', 'завышение, ALT_6_N64 − ALT_25'), ('C2c_truth_RND4_minus_ALT25', 'C2c', 'правда, RND4 − ALT_25'),
                       ('C2d_truth_ALT25_minus_ALT6N64', 'C2d', 'правда, ALT_25 − ALT_6_N64'), ('C2e_truth_RND_minus_RND4', 'C2e', 'правда, RND − RND4'),
                       ('C2f_inflation_RND_minus_RND4', 'C2f', 'завышение, RND − RND4'), ('C3a_solved_ALT50_minus_NOISE50', 'C3a', 'доля решённых, ALT_50 − NOISE_50'),
                       ('C3b_solved_ALT25_minus_FINAL25', 'C3b', 'доля решённых, ALT_25 − FINAL_25'), ('C3c_solved_dose_slope', 'C3c', 'наклон доли решённых по доле экзаменов'),
                       ('C4a_inflation_ALT12_minus_FIX', 'C4a', 'завышение, ALT_12 − FIX'), ('C4b_truth_ALT12_minus_FIX', 'C4b', 'правда, ALT_12 − FIX')):
    b = S[key]; pr = f"{b['pairs']}" + (f" из {b['pairs_total']}" if 'pairs_total' in b else '') + ('' if b.get('readable', True) else ' — не читается')
    W(f"| {num} | {name} | {n(b['mean'])} | {ci(b)} | {b['seeds_plus']} / {b['seeds_minus']} | {b.get('seeds_in_block', '—')} | {pr} |")
for key, num in (('C1a_raw_both_unsolved_NOISE50_minus_ALT50', 'C1a'), ('C1b_share_of_room_NOISE50_minus_ALT50', 'C1b')):
    f = S[key]['runs_failing_condition']; W(f"\n{num}: условие не проходят {f['NOISE_50']} прогонов NOISE_50 и {f['ALT_50']} прогонов ALT_50 из {S[key]['pairs_total']} у каждой ветви.")
e = S['C1e_ratio_of_sums_NOISE50_minus_ALT50']
W(f"\nC1e по задачам (сумма завышения к сумме свободного места по всем сидам; NOISE_50 и ALT_50): " + '; '.join(f"{t} {n(v['a'])} и {n(v['b'])}" for t, v in e['by_task_ratio_of_sums'].items()) + f". Сидов с нулевым знаменателем: {e['seeds_zero_denominator']}.")
td = F['truth_by_dose']; W(f"\nПравда рабочей элиты по дозе (среднее по шести задачам и всем сидам): " + '; '.join(f"{a} {n(m)}" for a, m in zip(td['arms'], td['means'])) + f". Не убывает: {n(td['non_decreasing'])}.")
W(f"\nЗадача T1 при постоянных тестах решена на {F['T1_FIX_solved']} сидах из {F['seeds']}.")
W('\nЗавышение как доля свободного места по ветвям (T2–T6; только прогоны, где места не меньше 0,1):\n')
W('| Ветвь | Доля места | Прогонов в разборе |'); W('|---|---|---|')
for a, v in F['share_of_room_by_arm'].items(): W(f"| {a} | {n(v['mean'])} | {v['runs']} из {v['runs_total']} |")

if 'pooled' in F:
    W('\n### Ж. Два опыта вместе: 40 сидов (вердикта и p нет)\n')
    W('| Проверка | Первый тест | Повтор | Вместе | Интервал 95 % | Сиды: плюс / минус |'); W('|---|---|---|---|---|---|')
    for k, name in (('P1a', 'R1: наклон завышения по доле'), ('P1b', 'B1: внутренний наклон'), ('P3', 'R3: правда, ALT_50 − NOISE_50'), ('P4', 'R4: завышение, NOISE_50 − ALT_50'), ('P5_mT', 'R5: правда, ALT_25 − FINAL_25')):
        v = F['pooled'][k]; W(f"| {name} | {n(v['first'])} | {n(v['repeat'])} | {n(v['mean'])} | от {n(v['ci95'][0])} до {n(v['ci95'][1])} | {v['seeds_plus']} / {v['seeds_minus']} |")

W('\n### З. Ставки повтора и калибровка\n')
W('| Ставка | Моя вероятность | Сбылась |'); W('|---|---|---|')
for b in F['bets']: W(f"| {b['id']} | {n(b['p'], 2)} | {'снята: разбор не читается' if b['outcome'] is None else ('да' if b['outcome'] else 'нет')} |")
s = F['bets_summary']
W(f"\nСбылось {s['came_true']} из {s['n']}; средняя вероятность {n(s['mean_probability'])}; оценка Брайера {n(s['brier'])}; на верной стороне от 0,5 — {s['right_side']} из {s['not_half']}.")
W('\nСтавки первого опыта на новых сидах (в калибровку не идут):\n')
for k, v in F['first_bets_on_new_seeds'].items():
    val = ', '.join(f'{a} {n(x)}' for a, x in v['value'].items()) if isinstance(v['value'], dict) else n(v['value'])
    W(f"- {k}: {val} — {'сбылась' if v['holds'] else 'не сбылась'}")

W('\n### И. Незнание и самообман (среднее по шести задачам)\n')
W('| Ветвь | Незнание | Самообман |'); W('|---|---|---|')
for a in ('FIX', 'ALT_12', 'ALT_25', 'ALT_50', 'ALT_75', 'RND', 'NOISE_25', 'NOISE_50', 'MIX_25', 'MIX_50', 'FINAL_25', 'FINAL_50', 'RND4', 'ALT_6_N64', 'ALT_25_T20'):
    W(f"| {a} | {n(T['ign'][a]['mean'])} | {n(T['dec'][a]['mean'])} |")

W(f"\n### К. Функциональная информация: медиана бит рабочей элиты (предел счёта {n(F['fi_limit_bits'], 2)} бита; «>» — за пределом)\n")
W('| Задача | FIX: правда | FIX: заявка | ALT_25: правда | ALT_25: заявка | RND: правда | RND: заявка |'); W('|---|---|---|---|---|---|---|')
def fb(x): return '>' + n(F['fi_limit_bits'], 2) if x is None else n(x, 1)
for t in ('T1', 'T2', 'T3', 'T4', 'T5', 'T6'):
    row = []
    for a in ('FIX', 'ALT_25', 'RND'):
        v = F['fi_bits'].get(f'{t}_{a}'); row += ['—', '—'] if v is None else [fb(v['truth_bits_median']), fb(v['claim_bits_median'])]
    W(f'| {t} | ' + ' | '.join(row) + ' |')

for name, title in (('W_ind', 'завышение показателя'), ('T_key', 'правда рабочей элиты'), ('mT', 'средняя правда популяции')):
    W(f'\n### Приложение: {title} по задачам\n')
    W('| Ветвь | T1 | T2 | T3 | T4 | T5 | T6 |'); W('|---|---|---|---|---|---|---|')
    for a, row in T[name].items(): W(f'| {a} | ' + ' | '.join(n(row[t]) for t in ('T1', 'T2', 'T3', 'T4', 'T5', 'T6')) + ' |')
W('\n### Приложение: доля прогонов, где задача решена (правда рабочей элиты в поздних поколениях выше 0,999)\n')
W('| Ветвь | T1 | T2 | T3 | T4 | T5 | T6 |'); W('|---|---|---|---|---|---|---|')
for a, row in F['solved_share'].items(): W(f'| {a} | ' + ' | '.join(n(row[t]) for t in ('T1', 'T2', 'T3', 'T4', 'T5', 'T6')) + ' |')
p = os.path.join(H, 'report_tables_archive.md' if mode == 'archive' else 'report_tables.md'); open(p, 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print(p, len(out), 'строк')
