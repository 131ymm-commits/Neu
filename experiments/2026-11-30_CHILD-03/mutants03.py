"""CHILD-03: проверка самопроверок внесением ошибок («мутанты до прогона» для кода анализа).
Каждая строка — одна механическая подмена в child03_analyze.py (блок Б и общий код разложения), child03a_analyze.py (блок А), report_tables03.py (ветви правил реестра)
или select_tasks.py (отбор задач, после поправки правил не используется); самопроверка этого файла обязана её поймать (ненулевой код выхода). Первый прогон (34 подмены) пропустил одну — ослабленную проверку
расписания при чтении; в самопроверку добавлен случай с неверным расписанием у ветви с экзаменом.
  python3 mutants03.py [каталог вывода] → mutants03.json"""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
A, T, CA, RT = 'child03_analyze.py', 'select_tasks.py', 'child03a_analyze.py', 'report_tables03.py'
M = [
    (A, "'H2c': A.diff(R, 'W_ind', 'PAUSE_50', 'ALT_50', tasks)", "'H2c': A.diff(R, 'W_ind', 'ALT_50', 'PAUSE_50', tasks)"),
    (A, "'H2c': A.diff(R, 'W_ind', 'PAUSE_50', 'ALT_50', tasks)", "'H2c': A.diff(R, 'T_ind', 'PAUSE_50', 'ALT_50', tasks)"),
    (A, "'H2c': A.diff(R, 'W_ind', 'PAUSE_50', 'ALT_50', tasks)", "'H2c': A.diff(R, 'W_ind', 'PAUSE_25', 'ALT_50', tasks)"),
    (A, "return {'R1c': A.neg_slope(R, 'W_ind', tasks),", "return {'R1c': A.neg_slope(R, 'W_ind', tasks, D_ALT),"),
    (A, "'H3c': A.neg_slope(R, 'W_ind', tasks, D_PAUSE),", "'H3c': A.neg_slope(R, 'W_ind', tasks, D_ALT),"),
    (A, "'H4c': C2.slope_diff(R, 'W_ind', tasks)}", "'H4c': C2.slope_diff(R, 'T_ind', tasks)}"),
    (A, "    return C2.three_way(keys, vals, up=THREE[name], eq=EQ) if name in THREE else A.test_dir(keys, vals)", "    return A.test_dir(keys, vals)"),
    (A, "EQ = 0.05                       # граница", "EQ = 0.5                        # граница"),
    (A, "THREE = {'H2c': 'экзамен чистит', 'H4c': 'подтверждено'}", "THREE = {'H2c': 'экзамен чистит'}"),
    (A, "        by = {a: float(np.mean([Ti(R[k]) > SOLVED for k in R if k[0] == t and k[1] == a]))", "        by = {a: float(np.mean([Ti(R[k]) > 0.2 for k in R if k[0] == t and k[1] == a]))"),
    (A, "not_solved=bool(allr <= MAX_ALL and by[worst] <= MAX_ARM))", "not_solved=bool(allr <= MAX_ALL or by[worst] <= MAX_ARM))"),
    (A, "not_solved=bool(allr <= MAX_ALL and by[worst] <= MAX_ARM))", "not_solved=bool(allr <= MAX_ALL and by[worst] < MAX_ARM))"),
    (A, "MAX_ALL, MAX_ARM = 0.05, 0.1    # правило", "MAX_ALL, MAX_ARM = 0.05, 0.2    # правило"),
    (A, "        elif verdict_flags is None or not verdict_flags.get(name, False):", "        elif False:"),
    (A, "        elif verdict_flags is None or not verdict_flags.get(name, False):", "        elif verdict_flags is not None and not verdict_flags.get(name, False):"),
    (A, "        if pilot: d['status'] = 'пилот: вердикт силы не имеет'", "        if False: d['status'] = 'пилот: вердикт силы не имеет'"),
    (A, "    num = np.array([np.mean([W(R[(t, 'FIX', s)]) - W(R[(t, 'PAUSE_50', s)]) for t in tasks]) for s in seeds])", "    num = np.array([np.mean([W(R[(t, 'FIX', s)]) - W(R[(t, 'ALT_50', s)]) for t in tasks]) for s in seeds])"),
    (A, "    est = float(num.mean() / den.mean()) if abs(den.mean()) > 1e-9 else None", "    est = float(den.mean() / num.mean()) if abs(den.mean()) > 1e-9 else None"),
    (A, "out['D9a_exam_effect_FIX_minus_ALT50'] = A.test_dir(*A.diff(R, 'W_ind', 'FIX', 'ALT_50', tasks), verdict=False)", "out['D9a_exam_effect_FIX_minus_ALT50'] = A.test_dir(*A.diff(R, 'W_ind', 'FIX', 'PAUSE_50', tasks), verdict=False)"),
    (A, "out['D3b_inflation_NOISE50_minus_PAUSE50'] = A.test_dir(*A.diff(R, 'W_ind', 'NOISE_50', 'PAUSE_50', tasks), verdict=False)", "out['D3b_inflation_NOISE50_minus_PAUSE50'] = A.test_dir(*A.diff(R, 'W_ind', 'PAUSE_50', 'NOISE_50', tasks), verdict=False)"),
    (A, "out['D1c_alt_dose_slope_no_RND'] = A.test_dir(*A.neg_slope(R, 'W_ind', tasks, D_ALT), verdict=False)", "out['D1c_alt_dose_slope_no_RND'] = A.test_dir(*A.neg_slope(R, 'W_ind', tasks), verdict=False)"),
    (A, "        if j['task'] not in tasks: continue\n        assert os.path.basename(f)", "        assert os.path.basename(f)"),
    (A, "            assert z and all(s['c_key'][g] == s['c_fix'][g] and s['t_key'][g] == s['t_fix'][g] for g in z)", "            assert z and all(s['c_key'][g] == s['c_fix'][g] for g in z)"),
    (A, "            assert j['labels_total'] == 0, f'{f}: у паузы есть метки экзамена'", "            pass"),
    (A, "            assert j['kinds'][g] == C2.want_kind(g, sp)", "            assert j['kinds'][g] in 'PEZNM'"),
    (A, "    out['all_tasks_not_solved'] = bool(all(v['not_solved'] for v in out['not_solved_check'].values()))", "    out['all_tasks_not_solved'] = bool(any(v['not_solved'] for v in out['not_solved_check'].values()))"),
    (A, "        out[k] = dict(tasks=ts, seeds=seeds, M=[[d[(t, s)] for t in ts] for s in seeds])", "        out[k] = dict(tasks=ts, seeds=seeds, M=[[d[(t, s)] for s in seeds] for t in ts])"),
    (T, "    r['passes_unsolved'] = bool(r['solved_all'] <= DS.MAX_ALL and r['solved_max_arm'] <= DS.MAX_ARM)", "    r['passes_unsolved'] = bool(r['solved_all'] <= DS.MAX_ALL or r['solved_max_arm'] <= DS.MAX_ARM)"),
    (T, "    r['passes_unsolved'] = bool(r['solved_all'] <= DS.MAX_ALL and r['solved_max_arm'] <= DS.MAX_ARM)", "    r['passes_unsolved'] = bool(r['solved_all'] < DS.MAX_ALL and r['solved_max_arm'] <= DS.MAX_ARM)"),
    (T, "r['passes_inflation'] = bool(r['fix_W'] >= DS.MIN_FIX_W)", "r['passes_inflation'] = bool(r['fix_W'] > DS.MIN_FIX_W)"),
    (T, "r['passes_inflation'] = bool(r['fix_W'] >= DS.MIN_FIX_W)", "r['passes_inflation'] = True"),
    (T, "    r['passes'] = bool(r['passes_unsolved'] and r['passes_inflation'])", "    r['passes'] = bool(r['passes_unsolved'] or r['passes_inflation'])"),
    (T, "    fix = [v['W'] for (tt, a, s), v in M.items() if tt == t and a == 'FIX']; worst = max(by_arm, key=by_arm.get)", "    fix = [v['W'] for (tt, a, s), v in M.items() if tt == t]; worst = max(by_arm, key=by_arm.get)"),
    (T, "    fix = [v['W'] for (tt, a, s), v in M.items() if tt == t and a == 'FIX']; worst = max(by_arm, key=by_arm.get)", "    fix = [v['W'] for (tt, a, s), v in M.items() if tt == t and a == 'FIX']; worst = min(by_arm, key=by_arm.get)"),
    (CA, "return {'Ht': C.paired(R, sol, 'ALT_50', 'PAUSE_50', T6),", "return {'Ht': C.paired(R, sol, 'PAUSE_50', 'ALT_50', T6),"),
    (CA, "return {'Ht': C.paired(R, sol, 'ALT_50', 'PAUSE_50', T6),", "return {'Ht': C.paired(R, sol, 'ALT_50', 'PAUSE_50', T5),"),
    (CA, "'Hc': C.paired(R, Ci, 'PAUSE_50', 'ALT_50', T5)}", "'Hc': C.paired(R, Ci, 'ALT_50', 'PAUSE_50', T5)}"),
    (CA, "'Hc': C.paired(R, Ci, 'PAUSE_50', 'ALT_50', T5)}", "'Hc': C.paired(R, W, 'PAUSE_50', 'ALT_50', T5)}"),
    (CA, "sol = lambda j: float(Ti(j) > SOLVED)", "sol = lambda j: float(Ti(j) > 0.4)"),
    (CA, "    if d.get('verdict') == 'подтверждено' and d['tasks_negative'] > 1:", "    if d.get('verdict') == 'подтверждено' and d['tasks_negative'] > 2:"),
    (CA, "    if d.get('verdict') == 'подтверждено' and d['tasks_negative'] > 1:", "    if d.get('verdict') == 'подтверждено' and d['tasks_negative'] > 0:"),
    (CA, "d['tasks_negative'] = sum(1 for x in d['by_task'].values() if x['mean'] < 0)", "d['tasks_negative'] = sum(1 for x in d['by_task'].values() if x['mean'] <= 0)"),
    (A, "Ci = lambda j: A.win(np.asarray(j['series']['c_fix'], float), *A.LATE)", "Ci = lambda j: A.win(np.asarray(j['series']['c_key'], float), *A.LATE)"),
    (A, "kT, vT = C.paired(R, Ti, 'ALT_50', 'PAUSE_50', tasks)", "kT, vT = C.paired(R, Ti, 'PAUSE_50', 'ALT_50', tasks)"),
    (A, "kC, vC = C.paired(R, Ci, 'PAUSE_50', 'ALT_50', tasks)", "kC, vC = C.paired(R, Ci, 'ALT_50', 'PAUSE_50', tasks)"),
    (A, "dC=round(float(np.mean([x for k, x in zip(kW, vC) if k[0] == t])), 5),", "dC=round(float(np.mean([x for k, x in zip(kW, vT) if k[0] == t])), 5),"),
    (A, "    out['indicator_by_arm'] = {a: round(float(np.mean([Ci(R[k]) for k in R if k[1] == a and k[0] in tasks])), 4)", "    out['indicator_by_arm'] = {a: round(float(np.mean([Ti(R[k]) for k in R if k[1] == a and k[0] in tasks])), 4)"),
    (CA, "    return C3.decomposition(R, T5)", "    return C3.decomposition(R, T6)"),
    (A, "TOP = 0.99                      # «показатель у верха»", "TOP = 0.5                       # «показатель у верха»"),
    (A, "truth_gap_to_max={a: round(float(tmax - mt[a]), 4) for a in mt})", "truth_gap_to_max={a: round(float(mt[a] - tmax), 4) for a in mt})"),
    (A, "indicator_top_share_by_arm={a: round(float(np.mean([ci[k] >= TOP for k in runs if k[1] == a])), 4)", "indicator_top_share_by_arm={a: round(float(np.mean([ci[k] >= TOP for k in runs])), 4)"),
    (A, "runs = [k for k in R if k[0] == t]; ci = {k: Ci(R[k]) for k in runs}; ti = {k: Ti(R[k]) for k in runs}; tmax = max(ti.values())", "runs = [k for k in R]; ci = {k: Ci(R[k]) for k in runs}; ti = {k: Ti(R[k]) for k in runs}; tmax = max(ti.values())"),
    (CA, "        elif verdict_flags is not None and verdict_flags.get(name, False): d['status'] = 'вердикт'", "        elif True: d['status'] = 'вердикт'"),
    (CA, "        elif name in REPL: d['status'] = 'вердикт (повтор зарегистрированной проверки)'", "        elif name in ('R1', 'H2'): d['status'] = 'вердикт (повтор зарегистрированной проверки)'"),
    (CA, "    if not archive: h1['label_by_code'] = h1.pop('verdict', None)", "    if False: h1['label_by_code'] = h1.pop('verdict', None)"),
    (CA, "    out['Dt_truth_slope_ALT_with_RND'] = A.test_dir(kt, [-x for x in vt], verdict=False)", "    out['Dt_truth_slope_ALT_with_RND'] = A.test_dir(kt, vt, verdict=False)"),
    (CA, "    q = np.array([d for _, d in doses]); qc = q - q.mean()\n    keys = sorted(set.intersection(*[{(t, s) for (t, a, s) in R if a == arm and t in tasks} for arm, _ in doses]))\n    return keys, [-float(np.dot(qc, [f(", "    q = np.array([d for _, d in doses]); qc = q\n    keys = sorted(set.intersection(*[{(t, s) for (t, a, s) in R if a == arm and t in tasks} for arm, _ in doses]))\n    return keys, [-float(np.dot(qc, [f("),
    (A, "tasks_where_indicator_not_lower_under_exam=sum(1 for t in tasks if by[t]['dC'] <= 0))", "tasks_where_indicator_not_lower_under_exam=sum(1 for t in tasks if by[t]['dC'] >= 0))"),
    (CA, "    return dir_neg_rule(keys, vals) if name == 'Ht' else C2.three_way(keys, vals, up=UP['Hc'], eq=EQ)", "    return C2.three_way(keys, vals, up=UP['Hc'], eq=EQ)"),
    (CA, "EQ = 0.05; SOLVED = 0.999", "EQ = 0.5; SOLVED = 0.999"),
    (A, "    share = dict(ratio=round(float(sT.mean() / sW.mean()), 5) if abs(sW.mean()) > 1e-9 else None,", "    share = dict(ratio=round(float(sW.mean() / sT.mean()), 5) if abs(sW.mean()) > 1e-9 else None,"),
    (CA, "ma = [float(np.mean(row)) for s, row in zip(a['seeds'], a['M']) if s in arch_seeds]", "ma = [float(np.mean(row)) for s, row in zip(a['seeds'], a['M'])]"),
    (CA, "        m = np.array(ma + mb); b = m[np.random.default_rng(7)", "        m = np.array(mb); b = m[np.random.default_rng(7)"),
    (CA, "    for name in NEW[1:]: out[KEYS[name]] = run_new(name, *V[name])", "    for name in NEW[1:]: out[KEYS[name]] = run_new(name, *V['Hc'])"),
    (RT, "    ceil_ok = bool(G['H2c'] and ver['H2c'] == 'экзамен чистит' and unsolved)", "    ceil_ok = bool(G['H2c'] and ver['H2c'] == 'экзамен чистит' or unsolved)"),
    (RT, "    ceil_ok = bool(G['H2c'] and ver['H2c'] == 'экзамен чистит' and unsolved)", "    ceil_ok = bool(ver['H2c'] == 'экзамен чистит' and unsolved)"),
    (RT, "    ceil_ok = bool(G['H2c'] and ver['H2c'] == 'экзамен чистит' and unsolved)", "    ceil_ok = bool(G['H2c'] and unsolved)"),
    (RT, "    est083 = bool(r1_ok and h2_ok and ceil_ok); est092 = bool(h2_ok and ceil_ok)", "    est083 = bool(r1_ok and h2_ok); est092 = bool(h2_ok and ceil_ok)"),
    (RT, "    est083 = bool(r1_ok and h2_ok and ceil_ok); est092 = bool(h2_ok and ceil_ok)", "    est083 = bool(r1_ok and h2_ok and ceil_ok); est092 = bool(h2_ok)"),
    (RT, "    est083 = bool(r1_ok and h2_ok and ceil_ok); est092 = bool(h2_ok and ceil_ok)", "    est083 = bool(h2_ok and ceil_ok); est092 = bool(h2_ok and ceil_ok)"),
    (RT, "    h2_ok = ver['H2'] == 'экзамен чистит'", "    h2_ok = ver['H2'] != 'обратный эффект'"),
    (RT, "    return bool(gap.get('ci95') and gap['ci95'][0] > 0)", "    return bool(gap.get('ci95') and gap['ci95'][0] >= 0)"),
    (RT, "    return bool(gap.get('ci95') and gap['ci95'][0] > 0)", "    return bool(gap.get('ci95') and gap['ci95'][1] > 0)"),
    (RT, "    if not G['Hc']: ind = f\"вердикта нет", "    if False: ind = f\"вердикта нет"),
    (RT, "    if not G['Ht']: truth = f\"вердикта нет", "    if False: truth = f\"вердикта нет"),
]
FILES = [f for f in os.listdir(H) if f.endswith('.py')]


def one(im):
    i, (fn, old, new) = im; src = open(os.path.join(H, fn), encoding='utf-8').read()
    assert src.count(old) == 1, (i, fn, old[:70], src.count(old))
    d = tempfile.mkdtemp()
    for f in FILES: shutil.copy(os.path.join(H, f), d)
    open(os.path.join(d, fn), 'w', encoding='utf-8').write(src.replace(old, new))
    p = subprocess.run([sys.executable, fn, 'selftest'], cwd=d, capture_output=True, text=True); shutil.rmtree(d)
    return i, fn, new[:110], p.returncode != 0


if __name__ == '__main__':
    outdir = sys.argv[1] if len(sys.argv) > 1 else H
    for fn in (A, T, CA, RT):                                           # исходные файлы самопроверку проходят
        p = subprocess.run([sys.executable, fn, 'selftest'], cwd=H, capture_output=True, text=True); assert p.returncode == 0, f'{fn}: исходная самопроверка не проходит'
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 1) as ex: res = list(ex.map(one, enumerate(M)))
    killed = sum(1 for r in res if r[3])
    for i, fn, new, caught in res: print(('  пойман  ' if caught else '  ПРОПУЩЕН  ') + f'{fn}: {new}')
    json.dump(dict(mutants=len(M), killed=killed, missed=[dict(file=fn, change=new) for _, fn, new, c in res if not c],
                   by_file={f: dict(mutants=sum(1 for r in res if r[1] == f), killed=sum(1 for r in res if r[1] == f and r[3])) for f in (A, T, CA, RT)}),
              open(os.path.join(outdir, 'mutants03.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'испорченных копий поймано: {killed} из {len(M)}'); sys.exit(0 if killed == len(M) else 1)
