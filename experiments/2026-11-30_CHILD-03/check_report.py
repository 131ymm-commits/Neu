"""CHILD-03: сверка отчёта ключ за ключом — каждое главное число REPORT-CHILD-03.md пересчитывается из json и ищется в тексте.
Другой код, чем make_report.py: формат числа здесь свой. Расхождение — ненулевой код выхода.
  python3 check_report.py [каталог с итогами и отчётом; по умолчанию — каталог опыта]"""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H)); SRC = sys.argv[1] if len(sys.argv) > 1 else H
L = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
T = open(os.path.join(SRC, 'REPORT-CHILD-03.md'), encoding='utf-8').read()
A = L(SRC, 'child03a_results.json'); B = L(SRC, 'child03_results.json'); F = L(SRC, 'report_facts.json'); RA = L(SRC, 'recheck03a.json'); RB = L(SRC, 'recheck03.json')
WA = L(H, 'power03a.json')['weights']; WB = L(H, 'power03.json')['weights']; AR = L(H, 'archive_test_results.json'); PR = L(H, 'pilot_results.json')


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
def has(label, cond): checks.append((label, '', bool(cond)))
iv = lambda v: f"{fmt(v['mean'])} (от {fmt(v['ci95'][0])} до {fmt(v['ci95'][1])})"
KA = {'R1': 'R1_alt_dose_slope_with_RND', 'H2': 'H2_purge_PAUSE50_minus_ALT50', 'H3': 'H3_pause_dose_slope', 'H4': 'H4_exam_slope_minus_pause_slope',
      'Ht': 'Ht_solved_ALT50_minus_PAUSE50', 'Hc': 'Hc_indicator_PAUSE50_minus_ALT50'}
KB = {'R1c': 'R1c_alt_dose_slope_with_RND', 'H2c': 'H2c_purge_PAUSE50_minus_ALT50', 'H3c': 'H3c_pause_dose_slope', 'H4c': 'H4c_exam_slope_minus_pause_slope'}
for k, key in list(KA.items()) + list(KB.items()):
    v = (A if k in KA else B)[key]; old = (AR if k in KA else PR)[key]
    chk(f'{k} среднее и интервал', iv(v)); chk(f'{k} до теста', iv(old))
    chk(f'{k} сидов с плюсом', f"{v['seeds_positive']} из {v['seeds']}"); chk(f'{k} задач с плюсом', f"{v['tasks_positive']} из {v['tasks_total']}")
    chk(f'{k} p', fmt(v['p_predicted'], 6))
    if F['gets_verdict'][k]: chk(f'{k} вердикт', f"«{v['verdict']}»"); has(f'{k}: ключ verdict есть, статус «вердикт…»', 'verdict' in v and v['status'].startswith('вердикт'))
    else: chk(f'{k} ярлык кода', str(v.get('label_by_code', v.get('verdict')))); has(f'{k}: ключа verdict нет, ярлык — в label_by_code (замок правила мощности)', 'verdict' not in v and 'label_by_code' in v)
for k in ('R1', 'H2', 'H4', 'H2c'):
    rb = (A if k in KA else B)['robust_one_outlier'][k]; chk(f'{k} без крайнего сида', f"без сида {rb['dropped_seed']} — {fmt(rb['without_one']['mean'])}")
for name, d in (('А', A['decomposition_PAUSE50_vs_ALT50']), ('Б', B['decomposition_PAUSE50_vs_ALT50'])):
    chk(f'разложение {name}', f"{fmt(d['mean']['dW'])} = {fmt(d['mean']['dC'])} + {fmt(d['mean']['dT'])}")
    chk(f'разложение {name}: разность показателя', iv(d['dC_indicator_PAUSE50_minus_ALT50'])); chk(f'разложение {name}: разность правды', iv(d['dT_truth_ALT50_minus_PAUSE50']))
    has(f'разложение {name}: тождество', d['identity_max_abs_deviation'] < 1e-9 and abs(d['mean']['dW'] - d['mean']['dC'] - d['mean']['dT']) < 2e-5)
    chk(f'разложение {name}: задач, где показатель не ниже', f"не ниже в {d['tasks_where_indicator_not_lower_under_exam']} из {len(d['by_task'])} задач")
P = A['pooled_with_archive']
has('сводка двух опытов: сиды CHILD-02 140–159 и теста 160–179', P['archive_seeds'] == list(range(140, 160)) and P['new_seeds'] == list(range(160, 180)))
for k in ('R1', 'H2', 'H3', 'H4', 'Ht', 'Hc'): chk(f'два опыта вместе, {k}', iv(P['checks'][k]))
for key in ('D4a_room_share_PAUSE50_minus_ALT50', 'D5a_solved_ALT50_minus_PAUSE50', 'H1_truth_ALT50_minus_PAUSE50', 'D2_truth_ALT50_minus_NOISE50', 'D3c_purge_NOISE50_minus_ALT50'): chk(key, iv(A[key]))
d8 = A['D8_pause_share_of_exam_effect_at_half']; chk('D8 блок А', f"{fmt(d8['ratio'])} (от {fmt(d8['ci95'][0])} до {fmt(d8['ci95'][1])})")
d8 = B['D8c_pause_share_of_exam_effect_at_half']; chk('D8c блок Б', f"{fmt(d8['ratio'])} (от {fmt(d8['ci95'][0])} до {fmt(d8['ci95'][1])})")
for a in ('FIX', 'ALT_50', 'PAUSE_50', 'RND'): chk(f'доля решённых {a}', f"{a} {fmt(A['solved_share_T_ind'][a])}")
for t, v in B['not_solved_check'].items(): chk(f'не решают {t}', f"{t} — решённых {fmt(v['solved_all'])}, наибольшая доля по ветви {fmt(v['solved_max_arm'])}")
for t, v in B['top_check'].items(): chk(f'верх шкалы {t}', f"наибольший показатель {fmt(v['indicator_max_run'])}, наибольшая правда {fmt(v['truth_max_run'])}")
chk('пересчёт другим кодом, блок А', f"расхождений {len(RA['mismatches'])} из {len(RA['checks'])}"); chk('пересчёт другим кодом, блок Б', f"{len(RB['mismatches'])} из {len(RB['checks'])}")
hit = sum(1 for b in F['bets'].values() if b['outcome']); chk('ставки', f"Сбылось {hit} из {len(F['bets'])}"); chk('Брайер', fmt(F['brier'], 4))
withv = [k for k, g in F['gets_verdict'].items() if g]; W = {**WA, **WB}
chk('ложный уровень серии', fmt(sum(W[k]['false_confirm_if_no_effect'] + W[k]['false_reverse_if_no_effect'] for k in withv)))
chk('«установлено» C-092', f"C-092 — {'да' if F['established_C092'] else 'нет'}"); chk('«установлено» C-083', f"C-083 — {'да' if F['established_C083'] else 'нет'}")
chk('ветвь правила C-092 — текст из report_facts', F['c092']); chk('ветвь правила C-083 — текст из report_facts', F['c083'][1]); chk('ветвь H3 — текст из report_facts', F['h3'])
has('контроль потолка в фактах согласован с итогами', F['ceiling_control_passed'] == bool(F['gets_verdict']['H2c'] and B[KB['H2c']].get('verdict') == 'экзамен чистит' and B['all_tasks_not_solved']))
has('«установлено» C-092 согласовано с итогами', F['established_C092'] == bool(A[KA['H2']]['verdict'] == 'экзамен чистит' and F['ceiling_control_passed']))
has('«установлено» C-083 согласовано с итогами', F['established_C083'] == bool(F['established_C092'] and A[KA['R1']]['verdict'] == 'подтверждено'))
for j in range(10):
    p = os.path.join(ROOT, 'gha_out', f'child03_test_{j}', 'steps.txt'); st = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
    has(f'часть {j}: код 0, 198 файлов, «как в регистрации» × 9, код прогонов сверён', 'код 0' in st and 'файлов прогона: 198' in st and st.count('как в регистрации') == 9 and 'код прогонов совпадает с кодом мира в каталоге' in st)
p = os.path.join(ROOT, 'gha_out', 'child03_test_analyze', 'steps.txt'); st = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
has('задание анализа: 19 файлов как в регистрации, 16 сумм архивов, 1980 прогонов, код прогонов сверён, 4 суммы вывода', st.count('как в регистрации') == 19 and st.count('сумма архива сошлась') == 16 and 'файлов прогона: 1980' in st and 'код прогонов совпадает с кодом мира в каталоге' in st and st.count('sha256 вывода:') == 4)
p = os.path.join(ROOT, 'gha_out', 'child03_report', 'steps.txt'); st = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
has('задание отчёта: 4 файла как в регистрации, 4 суммы как в задании анализа, код 0', st.count('как в регистрации') == 4 and st.count('сумма как в задании анализа') == 4 and 'report_tables03.py: код 0' in st)
for name in ('child03a_results.json', 'child03_results.json', 'recheck03a.json', 'recheck03.json'):
    g = os.path.join(ROOT, 'gha_out', 'child03_test_analyze', name)
    has(f'{name} в каталоге опыта побайтно совпадает с выводом задания анализа', os.path.exists(g) and open(g, 'rb').read() == open(os.path.join(SRC, name), 'rb').read())
g = os.path.join(ROOT, 'gha_out', 'child03_report', 'report_facts.json')
has('report_facts.json побайтно совпадает с выводом задания отчёта', os.path.exists(g) and open(g, 'rb').read() == open(os.path.join(SRC, 'report_facts.json'), 'rb').read())
bad = [c for c in checks if not c[2]]
for lab, s, ok in checks: print(('совпало  ' if ok else ('НЕТ В ТЕКСТЕ  ' if s else 'НЕ ВЫПОЛНЕНО  ')) + lab + (f'  «{s[:120]}»' if s else ''))
print(f'проверок: {len(checks)}, расхождений: {len(bad)}')
json.dump(dict(checks=len(checks), mismatches=len(bad)), open(os.path.join(SRC, 'check_report.json'), 'w'))
sys.exit(1 if bad else 0)
