"""CHILD-03: записи в реестр, собранные из json (числа не набираются руками). Тексты — по веткам правил PREREG §5 (report_facts.json) и оговоркам совета 82.
  python3 registry03.py          — напечатать три записи
  python3 registry03.py apply    — внести через tools/ledger.py set и дописать веса в journal/support_bits.json"""
import json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
J = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
A = J(H, 'child03a_results.json'); B = J(H, 'child03_results.json'); F = J(H, 'report_facts.json'); PA = J(H, 'power03a.json'); C2 = J(ROOT, 'experiments', '2026-11-29_CHILD-02', 'child02_results.json')
REG = 'fd79afa0'; REP = 'experiments/2026-11-30_CHILD-03/REPORT-CHILD-03.md'


def n(x, d=3):
    s = f'{x:.{d}f}'.rstrip('0').rstrip('.') if abs(x) >= 10 ** -d else ('0' if x == 0 else f'{x:.2g}')
    return s.replace('.', ',').replace('-', '−')


iv = lambda v: f"{n(v['mean'])} ({n(v['ci95'][0])}…{n(v['ci95'][1])})"
R1, H2, H3, H4, Ht = (A[k] for k in ('R1_alt_dose_slope_with_RND', 'H2_purge_PAUSE50_minus_ALT50', 'H3_pause_dose_slope', 'H4_exam_slope_minus_pause_slope', 'Ht_solved_ALT50_minus_PAUSE50'))
H2c, R1c = B['H2c_purge_PAUSE50_minus_ALT50'], B['R1c_alt_dose_slope_with_RND']; ns = B['not_solved_check']; rb = A['robust_one_outlier']['H2']; W = PA['weights']
assert F['verdicts']['R1'] == R1['verdict'] and F['verdicts']['H2'] == H2['verdict'] and F['verdicts']['H2c'] == H2c['verdict'] and not F['established_C092'] and not F['established_C083']
assert R1['verdict'] == 'подтверждено' and H2['verdict'] == 'не решено' and H4['verdict'] == 'подтверждено' and H3['verdict'] == 'не решено' and H2c['verdict'] == 'экзамен чистит', 'тексты ниже написаны под этот набор исходов'
edge = '; '.join(f"{t}, ветвь {v['worst_arm']}: {round(v['solved_max_arm'] * len(B['seeds']))} прогона из {len(B['seeds'])}" for t, v in ns.items() if v['solved_max_arm'] >= 0.1)
C083 = (f"CHILD-03 (регистрация {REG}), сиды 160–179: R1 — четвёртый повтор, «подтверждено» {iv(R1)}, {R1['seeds_positive']} сидов из {R1['seeds']}, {R1['tasks_positive']} задач из {R1['tasks_total']}; четвёртая группа опор. "
        f"H4 «подтверждено»: наклон по дозе экзамена круче, чем по дозе паузы, — {iv(H4)}, {H4['seeds_positive']} сидов из {H4['seeds']}, {H4['tasks_positive']} задачи из {H4['tasks_total']}; первая проверка с вердиктом, повтора нет, одна группа с R1. "
        f"«Установлено» нет: правило PREREG §5 требует сразу H2 «экзамен чистит» и контроля потолка, а H2 в повторе — «не решено» ({iv(H2)}, p {n(H2['p_predicted'], 4)}). "
        f"Одна пауза (H3) — в двух опытах «не решено» ({n(C2['H3_pause_dose_slope']['mean'])} и {n(H3['mean'])}). На новых задачах T7–T9 наклон — описание без вердикта: {iv(R1c)}. "
        f"Один мир; ожидания записаны со знанием CHILD-02. Совет 82 — принято единогласно")
C092 = (f"CHILD-03 ({REG}): в повторе на новых сидах не решено — H2 {iv(H2)}, p {n(H2['p_predicted'], 4)} при пороге 0,005, {H2['seeds_positive']} сидов из {H2['seeds']}, {H2['tasks_positive']} задачи из {H2['tasks_total']}. "
        f"Знак тот же; оценка равна среднему архива ({n(PA['archive']['H2']['mean'])}); мощность при таком эффекте была {n(W['H2']['power_as_archive'])}. Это не опровержение; вес — ноль. Без сида {rb['dropped_seed']} — {n(rb['without_one']['mean'])}. "
        f"На новых задачах T7–T9 H2c «экзамен чистит»: {iv(H2c)}, {H2c['seeds_positive']} сидов из {H2c['seeds']}, {H2c['tasks_positive']} задачи из {H2c['tasks_total']} — на других задачах; контроль выбран после пилота; повтора на T2–T6 не заменяет; "
        f"условие «задачи не решены» выполнено на границе ({edge}). «Установлено» нет. Причина различия оценок на T2–T6 и T7–T9 не проверялась. Совет 82 — принято единогласно")
C084 = (f"CHILD-03 ({REG}): против паузы с элитой по показателю не проверено — мощность Ht {n(W['Ht']['power_at_sesoi'])}, ниже 0,5, проверка по правилу мощности в описании. "
        f"Наблюдение без вердикта: доля решённых ALT_50 − PAUSE_50 {iv(Ht)}; в CHILD-02 — {iv(C2['D5a_solved_ALT50_minus_PAUSE50'])}; по задачам между опытами не повторяется. Статус не меняется")
ENTRIES = (('C-083', C083), ('C-092', C092), ('C-084', C084))
if __name__ == '__main__':
    for cid, why in ENTRIES: print(cid, '—', why, '\n')
    if len(sys.argv) > 1 and sys.argv[1] == 'apply':
        for cid, why in ENTRIES:
            r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'ledger.py'), 'set', cid, 'подтверждено', '--why', why, '--support', REP], capture_output=True, text=True); print(cid, r.stdout.strip()[-200:], r.stderr.strip()[-300:])
        p = os.path.join(ROOT, 'journal', 'support_bits.json'); sb = json.load(open(p, encoding='utf-8')); grp = f'CHILD-03 ({REG})'
        if not any(x['group'] == grp for x in sb['C-083']['supports']):
            sb['C-083']['supports'].append({'class': 'наш_рег', 'group': grp, 'false_level': W['R1']['false_level_used'], 'power': W['R1']['power_at_sesoi'], 'held': True,
                                            'note': f"R1 «подтверждено» в четвёртый раз ({n(R1['mean'])}); мощность на 0,05 — power03a.json (30 сидов архива CHILD-02); новые сиды 160–179 — четвёртая группа. H4 «подтверждено» ({n(H4['mean'])}) — те же прогоны и тот же наклон экзамена: одна группа, в сумму идёт R1 (PREREG §3, совет 82)"})
        note = f"{grp}: H2 в повторе «не решено» ({n(H2['mean'])}, p {n(H2['p_predicted'], 4)}) — по PREREG §3 «не решено» у трёхсторонней проверки веса не даёт; H2c «экзамен чистит» на T7–T9 ({n(H2c['mean'])}) — та же группа, справочно, к весу не прибавляется; пилот блока Б опорой не считается"
        sb['C-092'].setdefault('notes', [])
        if note not in sb['C-092']['notes']: sb['C-092']['notes'].append(note)
        json.dump(sb, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('веса записаны')
