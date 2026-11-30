"""CHILD-03: проверка самопроверок внесением ошибок («мутанты до прогона» для кода анализа и отбора задач).
Каждая строка — одна механическая подмена в child03_analyze.py или select_tasks.py; самопроверка этого файла обязана её поймать (ненулевой код выхода).
  python3 mutants03.py [каталог вывода] → mutants03.json"""
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
A, T = 'child03_analyze.py', 'select_tasks.py'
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
    for fn in (A, T):                                                   # исходные файлы самопроверку проходят
        p = subprocess.run([sys.executable, fn, 'selftest'], cwd=H, capture_output=True, text=True); assert p.returncode == 0, f'{fn}: исходная самопроверка не проходит'
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 1) as ex: res = list(ex.map(one, enumerate(M)))
    killed = sum(1 for r in res if r[3])
    for i, fn, new, caught in res: print(('  пойман  ' if caught else '  ПРОПУЩЕН  ') + f'{fn}: {new}')
    json.dump(dict(mutants=len(M), killed=killed, missed=[dict(file=fn, change=new) for _, fn, new, c in res if not c],
                   by_file={f: dict(mutants=sum(1 for r in res if r[1] == f), killed=sum(1 for r in res if r[1] == f and r[3])) for f in (A, T)}),
              open(os.path.join(outdir, 'mutants03.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'испорченных копий поймано: {killed} из {len(M)}'); sys.exit(0 if killed == len(M) else 1)
