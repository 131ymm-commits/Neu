"""CHILD-01R: проверка самопроверки вторичных разборов внесением ошибок. Каждая строка — одна подмена в secondary.py; самопроверка обязана её поймать.
  python3 mutants_secondary.py"""
import os, subprocess, sys, tempfile, shutil
H = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(H, 'secondary.py'), encoding='utf-8').read()
M = [("both_unsolved = lambda ja, jb: Ti(ja) < UNSOLVED and Ti(jb) < UNSOLVED", "both_unsolved = lambda ja, jb: Ti(ja) < UNSOLVED or Ti(jb) < UNSOLVED"),
     ("both_unsolved = lambda ja, jb: Ti(ja) < UNSOLVED and Ti(jb) < UNSOLVED", "both_unsolved = lambda ja, jb: True"),
     ("U = lambda j: W(j) / (1 - Ti(j))", "U = lambda j: W(j) / (1 - Tk(j) + 0.1)"),
     ("U = lambda j: W(j) / (1 - Ti(j))", "U = lambda j: W(j)"),
     ("desc(*paired(R, U, 'NOISE_50', 'ALT_50', T5, cond=room), total=n5)", "desc(*paired(R, U, 'ALT_50', 'NOISE_50', T5, cond=room), total=n5)"),
     ("desc(*paired(R, W, 'NOISE_50', 'ALT_50', ('T3',)))", "desc(*paired(R, W, 'NOISE_50', 'ALT_50', ('T4',)))"),
     ("eq = [('ALT_6_N64', 1 / 16), ('ALT_25', 0.25), ('RND4', 1.0)]", "eq = [('ALT_6_N64', 1 / 16), ('ALT_25', 0.25), ('RND', 1.0), ('FIX', 0.0)]"),
     ("desc(*paired(R, W, 'ALT_6_N64', 'ALT_25', T5))", "desc(*paired(R, W, 'ALT_25', 'ALT_6_N64', T5))"),
     ("desc(*paired(R, Tk, 'RND4', 'ALT_25', T6))", "desc(*paired(R, Tk, 'ALT_25', 'RND4', T6))"),
     ("sol_i = lambda j: float(Ti(j) > SOLVED)", "sol_i = lambda j: float(Ti(j) > 0.4)"),
     ("out['T1_FIX_solved'] = int(sum(sol_k(R[('T1', 'FIX', s)]) for s in seeds))", "out['T1_FIX_solved'] = int(sum(sol_k(R[('T2', 'FIX', s)]) for s in seeds))"),
     ("desc(*paired(R, W, 'ALT_12', 'FIX', T5))", "desc(*paired(R, W, 'FIX', 'ALT_12', T5))"),
     ("room = lambda ja, jb: 1 - Ti(ja) >= ROOM_MIN and 1 - Ti(jb) >= ROOM_MIN", "room = lambda ja, jb: True"),
     ("            if cond is None or cond(ja, jb): keys.append((t, s)); vals.append(fa(ja) - fb(jb))", "            if cond is None or cond(ja, jb): keys.append((t, s)); vals.append(fa(ja) + fb(jb))"),
     ("out[k] = dict(seeds=len(m), mean=round(float(m.mean()), 4)", "out[k] = dict(seeds=len(new[k]), mean=round(float(np.mean(new[k])), 4)"),
     ("W = lambda j: A.metric(j, 'W_ind'); Ti = lambda j: A.metric(j, 'T_ind'); Tk = lambda j: A.metric(j, 'T_key')", "W = lambda j: A.metric(j, 'W_op'); Ti = lambda j: A.metric(j, 'T_ind'); Tk = lambda j: A.metric(j, 'T_key')"),
     ("            ks.append(('T2–T6', s)); vs.append(sum(W(R[(t, arm_a, s)]) for t in T5) / ra - sum(W(R[(t, arm_b, s)]) for t in T5) / rb)",
      "            ks.append(('T2–T6', s)); vs.append(sum(W(R[(t, arm_a, s)]) for t in T5) / rb - sum(W(R[(t, arm_b, s)]) for t in T5) / ra)"),
     ("            if ra <= 1e-9 or rb <= 1e-9: zero += 1; continue", "            if ra <= 1e-9 or rb <= 1e-9: continue"),
     ("out['C1e_ratio_of_sums_NOISE50_minus_ALT50'] = ratio_of_sums('NOISE_50', 'ALT_50')", "out['C1e_ratio_of_sums_NOISE50_minus_ALT50'] = ratio_of_sums('ALT_50', 'NOISE_50')"),
     ("non_decreasing=bool(all(b >= a for a, b in zip(dose_t, dose_t[1:])))", "non_decreasing=bool(dose_t[-1] >= dose_t[0])"),
     ("d['readable'] = bool(d['seeds_in_block'] >= MIN_SEEDS and d['pairs'] >= MIN_PAIRS)", "d['readable'] = True"),
     ("ALT_50=cnt('ALT_50', lambda j: Ti(j) >= UNSOLVED))", "ALT_50=cnt('NOISE_50', lambda j: Ti(j) >= UNSOLVED))"),
     ("    for x in ('verdict', 'p_predicted', 'p_opposite'): d.pop(x, None)", "    for x in ('verdict',): d.pop(x, None)")]
killed = 0
for i, (old, new) in enumerate(M):
    assert src.count(old) == 1, (i, old[:60])
    d = tempfile.mkdtemp()
    for f in ('child01_analyze.py', 'stats01.py', 'child01.py', 'evo01.py', 'evo02.py', 'evo03.py', 'truth.py'): shutil.copy(os.path.join(H, f), d)
    open(os.path.join(d, 'secondary.py'), 'w', encoding='utf-8').write(src.replace(old, new))
    p = subprocess.run([sys.executable, 'secondary.py', 'selftest'], cwd=d, capture_output=True, text=True); shutil.rmtree(d)
    caught = p.returncode != 0; killed += caught; print(('  пойман  ' if caught else '  ПРОПУЩЕН  ') + new[:90])
print(f'испорченных копий поймано: {killed} из {len(M)}'); sys.exit(0 if killed == len(M) else 1)
