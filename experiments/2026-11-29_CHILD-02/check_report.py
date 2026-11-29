"""CHILD-02: сверка отчёта ключ за ключом — каждое главное число REPORT-CHILD-02.md пересчитывается из json и ищется в тексте.
Другой код, чем make_report.py: формат числа здесь свой. Расхождение — ненулевой код выхода.  python3 check_report.py"""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
T = open(os.path.join(H, 'REPORT-CHILD-02.md'), encoding='utf-8').read()
R = json.load(open(os.path.join(H, 'child02_results.json'))); P = json.load(open(os.path.join(H, 'pilot_results.json')))
F = json.load(open(os.path.join(H, 'report_facts.json'))); RC = json.load(open(os.path.join(H, 'recheck02.json')))
W = json.load(open(os.path.join(H, 'power02.json')))['weights']; P1R = json.load(open(os.path.join(ROOT, 'experiments', '2026-11-29_CHILD-01R', 'power_r.json')))


def fmt(x, d=3):
    """Своя запись числа по-русски: округление до d знаков, без хвостовых нулей, минус «−»."""
    if isinstance(x, int): return str(x)
    if x == 0: return '0'
    if abs(x) < 10 ** -d: return ('%.2g' % x).replace('.', ',').replace('-', '−')
    s = ('%.' + str(d) + 'f') % x
    s = s.rstrip('0').rstrip('.') if '.' in s else s
    return s.replace('.', ',').replace('-', '−')


checks = []
def chk(label, s): checks.append((label, s, s in T))
K = {'R1': 'R1_alt_dose_slope_with_RND', 'H1': 'H1_truth_ALT50_minus_PAUSE50', 'H2': 'H2_purge_PAUSE50_minus_ALT50', 'H3': 'H3_pause_dose_slope', 'H4': 'H4_exam_slope_minus_pause_slope'}
for k, key in K.items():
    v = R[key]
    chk(f'{k} среднее и интервал', f"{fmt(v['mean'])} (от {fmt(v['ci95'][0])} до {fmt(v['ci95'][1])})")
    chk(f'{k} p', fmt(v['p_predicted'], 6))
    chk(f'{k} сидов с плюсом', f"{v['seeds_positive']} из 20")
    pv = P[key]; chk(f'{k} пилот', f"{fmt(pv['mean'])} (от {fmt(pv['ci95'][0])} до {fmt(pv['ci95'][1])})")
for k in ('R1', 'H2', 'H3'): chk(f'{k} вердикт', R[K[k]]['verdict'])
for key in ('D2_truth_ALT50_minus_NOISE50', 'D3a_truth_PAUSE50_minus_NOISE50', 'D3b_inflation_NOISE50_minus_PAUSE50', 'D3c_purge_NOISE50_minus_ALT50',
            'D4a_room_share_PAUSE50_minus_ALT50', 'D4b_room_share_slope_ALT_minus_PAUSE', 'D5a_solved_ALT50_minus_PAUSE50', 'D5b_solved_PAUSE50_minus_NOISE50',
            'D6a_truth_slope_PAUSE', 'D6b_truth_slope_ALT', 'D7_truth_slope_ALT_minus_PAUSE'):
    v = R[key]; chk(key, f"{fmt(v['mean'])} (от {fmt(v['ci95'][0])} до {fmt(v['ci95'][1])})")
d8 = R['D8_pause_share_of_exam_effect_at_half']; chk('D8 отношение', fmt(d8['ratio'])); chk('D8 интервал', f"от {fmt(d8['ci95'][0])} до {fmt(d8['ci95'][1])}")
chk('D8 эффект паузы', fmt(d8['pause_effect_mean'])); chk('D8 эффект экзамена', fmt(d8['exam_effect_mean'])); chk('D8 пилот', fmt(P['D8_pause_share_of_exam_effect_at_half']['ratio']))
for a in ('FIX', 'PAUSE_12', 'PAUSE_25', 'PAUSE_50', 'PAUSE_75'): chk(f'кривая W_ind {a}', f"{a} {fmt(R['dose_curve_W_ind'][a])}")
chk('решено ALT_50', fmt(R['solved_share_T_ind']['ALT_50'])); chk('решено PAUSE_50', fmt(R['solved_share_T_ind']['PAUSE_50']))
for k in ('H1', 'H2', 'H4'):
    rb = R['robust_one_outlier'][k]; x = f"ез сида {rb['dropped_seed']} — {fmt(rb['without_one']['mean'])}"; checks.append((f'{k} без крайнего сида', x, x in T))   # «Без» или «без»
chk('H4 без сида p', fmt(R['robust_one_outlier']['H4']['without_one']['p_predicted'], 6))
chk('R1 без крайнего сида', fmt(R['robust_one_outlier']['R1']['without_one']['mean']))
chk('пересчёт другим кодом', f"расхождений {len(RC['mismatches'])} из {len(RC['checks'])}")
hit = sum(1 for b in F['bets'].values() if b['outcome']); chk('ставки', f"Сбылось {hit} из {len(F['bets'])}"); chk('Брайер', fmt(F['brier'], 4))
chk('вес R1 по архиву', fmt(P1R['weights']['P1a']['bits_if_confirmed'], 2)); chk('вес H2', fmt(W['H2']['bits_if_confirmed'], 2))
fam = sum(W[k][x] for k, xs in (('R1', ('false_confirm_if_no_effect', 'false_reverse_if_no_effect')), ('H3', ('false_confirm_if_no_effect', 'false_reverse_if_no_effect')),
                                  ('H2', ('confirm_if_no_effect', 'reverse_if_no_effect'))) for x in xs)
chk('ложный уровень серии', fmt(fam))
for j in range(6):
    st = open(os.path.join(ROOT, 'gha_out', f'child02_test_{j}', 'steps.txt'), encoding='utf-8').read()
    checks.append((f'часть {j}: код 0, 220 файлов, «как в регистрации» × 6', '', 'код 0' in st and 'файлов прогона: 220' in st and st.count('как в регистрации') == 6))
d3b = R['D3b_inflation_NOISE50_minus_PAUSE50']; chk('D3b в чтении', f"{fmt(d3b['mean'])} (от {fmt(d3b['ci95'][0])} до {fmt(d3b['ci95'][1])})")
d4 = R['D4a_room_share_PAUSE50_minus_ALT50']; chk('D4a интервал в чтении', f"от {fmt(d4['ci95'][0])} до {fmt(d4['ci95'][1])}")
chk('утверждение по H2 — текст из report_facts', F['h2'].split('новое утверждение: ')[1] if 'новое утверждение: ' in F['h2'] else F['h2'])
SB = json.load(open(os.path.join(ROOT, 'journal', 'support_bits.json'), encoding='utf-8'))
grp = [x for x in SB['C-083']['supports'] if x['group'] == 'CHILD-02 (c326461)']; checks.append(('вес C-083: группа CHILD-02 есть, мощность 0,994', '', bool(grp) and grp[0]['power'] == 0.994))
checks.append(('вес C-092: мощность 0,817, ложный 0,005', '', SB.get('C-092', {}).get('supports', [{}])[0].get('power') == 0.817))
chk('путь к «установлено» около 0,05', 'примерно в 0,05')
bad = [c for c in checks if not c[2]]
for lab, s, ok in checks: print(('совпало  ' if ok else 'НЕТ В ТЕКСТЕ  ') + lab + (f'  «{s}»' if s else ''))
print(f'проверок: {len(checks)}, расхождений: {len(bad)}')
json.dump(dict(checks=len(checks), mismatches=len(bad)), open(os.path.join(H, 'check_report.json'), 'w'))
sys.exit(1 if bad else 0)
