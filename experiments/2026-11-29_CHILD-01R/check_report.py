"""CHILD-01R: сверка чисел отчёта ключ за ключом (ledger.py audit при плотных json слеп — урок OCREP-01 ветки Z).
Для каждого утверждения отчёта: значение из json → строка, как она должна стоять в тексте; проверка, что строка есть в REPORT.
  python3 check_report.py → печать и код выхода 1 при расхождении"""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__))
F = json.load(open(os.path.join(H, 'facts.json'))); S = json.load(open(os.path.join(H, 'secondary_results.json')))
FA = json.load(open(os.path.join(H, 'facts_archive.json'))); T = open(os.path.join(H, 'REPORT-CHILD-01R.md'), encoding='utf-8').read()
V = open(os.path.join(os.path.dirname(os.path.dirname(H)), 'gha_out', 'child01r_analyze', 'versions.txt'), encoding='utf-8').read()
def r(x, d=3):
    s = f'{abs(x):.{d}f}'.rstrip('0').rstrip('.'); return ('−' if x < 0 else '') + s.replace('.', ',')
def ci(v, k='ci', d=3): return f'от {r(v[k][0], d)} до {r(v[k][1], d)}'
chk = []
for key, name in (('P1a_dose_slope', 'R1'), ('P1b_inner_slope', 'N1'), ('P3_truth_ALT50_vs_NOISE50', 'R3'), ('P4_purge_NOISE50_minus_ALT50', 'R4'), ('P5_popmean_truth_ALT25_vs_FINAL25', 'R5')):
    v = F[key]; chk.append((name + ' среднее и интервал', f"{r(v['mean'])} ({ci(v)})"))
    if name != 'R5': chk.append((name + ' задачи', f"{v['tasks_plus']} задач"))
chk += [('R1 первый тест', f"было {r(F['first']['P1a_dose_slope']['mean'])}"), ('R1 сиды', f"{F['P1a_dose_slope']['seeds_plus']} сидов из 20"),
        ('N1 сиды', f"{F['P1b_inner_slope']['seeds_plus']} сидов из 20"), ('R3 сиды', f"{F['P3_truth_ALT50_vs_NOISE50']['seeds_plus']} сидов из 20"),
        ('R4 сиды', f"{F['P4_purge_NOISE50_minus_ALT50']['seeds_plus']} сидов из 20"), ('R4 p', f"p {r(F['P4_purge_NOISE50_minus_ALT50']['p_up'], 6)}"),
        ('R4 первый тест', f"«разницы нет» ({r(F['first']['P4_purge_NOISE50_minus_ALT50']['mean'])})"),
        ('C3a', f"{r(S['C3a_solved_ALT50_minus_NOISE50']['mean'])} ({ci(S['C3a_solved_ALT50_minus_NOISE50'], 'ci95')})"),
        ('C1e', f"{r(S['C1e_ratio_of_sums_NOISE50_minus_ALT50']['mean'], 4)} ({ci(S['C1e_ratio_of_sums_NOISE50_minus_ALT50'], 'ci95')})"),
        ('C2b', f"{r(S['C2b_inflation_ALT6N64_minus_ALT25']['mean'])}, {ci(S['C2b_inflation_ALT6N64_minus_ALT25'], 'ci95')}"),
        ('C1a сиды и пары', f"{S['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['seeds_in_block']} сидов и {S['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['pairs']} пар"),
        ('C1b пары', f"{S['C1b_share_of_room_NOISE50_minus_ALT50']['pairs']} пар"), ('C1b знак', f"({r(S['C1b_share_of_room_NOISE50_minus_ALT50']['mean'])})"),
        ('C1e знак', f"(+{r(S['C1e_ratio_of_sums_NOISE50_minus_ALT50']['mean'], 4)})"), ('C4a', f"на {r(-S['C4a_inflation_ALT12_minus_FIX']['mean'])}"),
        ('наклон NOISE', f"{r(F['D_noise_slope']['mean'])} ({ci(F['D_noise_slope'])})"), ('наклон NOISE сиды', f"у {F['D_noise_slope']['seeds_plus']} сидов из 20"),
        ('наклон NOISE первый тест', f"было {r(FA['D_noise_slope']['mean'])}"),
        ('чистка ALT_25 − NOISE_25', f"{r(F['D_purge_NOISE25_minus_ALT25']['mean'])} ({ci(F['D_purge_NOISE25_minus_ALT25'])})"),
        ('правда ALT_25 − NOISE_25', f"{r(F['D_truth_ALT25_vs_NOISE25']['mean'])} ({ci(F['D_truth_ALT25_vs_NOISE25'])})"),
        ('P2', f"{r(F['P2_exam_gradient_on_inflation']['mean'])} ({ci(F['P2_exam_gradient_on_inflation'])}); знак минус у {F['P2_exam_gradient_on_inflation']['seeds_minus']} сидов"),
        ('T1 FIX', f"решена на {F['T1_FIX_solved']} сидах"), ('ставки', f"Сбылись {F['bets_summary']['came_true']} из {F['bets_summary']['n']}"),
        ('Брайер', f"Брайер {r(F['bets_summary']['brier'])}"), ('средняя вероятность', f"средней вероятности {r(F['bets_summary']['mean_probability'])}"),
        ('верная сторона', f"На верной стороне — {F['bets_summary']['right_side']} из"),
        ('вес R1', f"{r(F['weights']['P1a']['bits_if_confirmed'], 2)} бита"), ('вес N1', f"{r(F['weights']['P1b']['bits_if_confirmed'], 2)} бита"),
        ('вес R3', f"{r(F['weights']['P3']['bits_if_confirmed'], 2)} бита"), ('вес R4', f"{r(F['weights']['P4']['bits_cleans'], 2)} бита"),
        ('вес R5', f"{r(F['weights']['P5']['bits_if_undecided'], 2)} бита"), ('мощность R3', f"мала ({r(F['weights']['P3']['power_at_sesoi'])})"),
        ('версии', 'python ' + V.split('python ')[1].split()[0] + ', numpy ' + V.split('numpy ')[1].split()[0])]
for a, w in F['dose_W_ind'].items(): chk.append((f'доза {a}', f"{a} — {r(w)}"))
bad = [(n, s) for n, s in chk if s not in T]
for n, s in chk: print('ok ' if s in T else 'НЕТ', n, '|', s)
print('проверок:', len(chk), '| расхождений:', len(bad)); sys.exit(1 if bad else 0)
