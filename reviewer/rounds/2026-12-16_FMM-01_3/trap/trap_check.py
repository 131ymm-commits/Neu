"""FMM-01 р3 проверяющего: выводят ли плюс-переходы (наш flip.c, код f5a74aa8, walk 0, L = 5·10³) из изолированных схем 4×4×4.
Старты: (а) текущая схема ранга 49 прогона П3а L5000_s3002 (вывод пилота, коммит 4511b612); (б) опубликованная схема KM 444-47-mod2
(клон e31a0a0f). Сиды 990001–990005 — не сиды пилота и не его сухого прогона. Шаги T = 10⁸ итераций (изолированные — пачкой).
Печать: старт, сид, наименьший ранг, flip, итерации, плюсы, сведения, пар у конечной схемы, совпадает ли конечная схема со стартом
как множество слагаемых. Запуск из корня папки раунда: PYTHONDONTWRITEBYTECODE=1 python3 trap/trap_check.py"""
import itertools, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.path.join(HERE, '..', '_tmp')
sys.path.insert(0, os.path.join(TMP, 'fmmcode', 'fmm'))
import km_import as K  # noqa: E402

def npairs(sc): return sum(1 for a, b in itertools.combinations(sc, 2) for s in range(3) if a[s] == b[s])

def parse_out(txt):
    L = txt.split('\n'); S = [l for l in L if l.startswith('S ')][0]; i = L.index(S); best = int(S.split()[1])
    bs = [tuple(int(x, 16) for x in L[i + 1 + k].split()) for k in range(best)]
    j = i + 1 + best; cr = int(L[j].split()[1]); cs = [tuple(int(x, 16) for x in L[j + 1 + k].split()) for k in range(cr)]
    return S.split(), bs, cs

exe = os.path.join(TMP, 'flip_bin')
subprocess.run(['gcc', '-O2', '-o', exe, os.path.join(TMP, 'fmmcode', 'fmm', 'flip.c')], check=True)
# (а) схема 49 из вывода пилота
_, _, cur49 = parse_out(open(os.path.join(TMP, 'out', 'fmm_p3a', 'p3a', 'L5000_s3002.txt')).read())
# (б) KM 444-47 (mod 2)
km47 = [tuple(x) for x in K.load_exp('/tmp/tmp.phEJH4AlxB/flips/solutions/444-47-mod2.exp', 4, 4, 4) if all(x)]
res = []
for name, sc in (('p3a_L5000_s3002_cur49', cur49), ('KM_444-47-mod2', km47)):
    init = os.path.join(TMP, f'init_{name}.txt')
    with open(init, 'w') as f:
        f.write(f'{len(sc)}\n' + ''.join(f'{a:x} {b:x} {c:x}\n' for a, b, c in sc))
    for seed in range(990001, 990006):
        r = subprocess.run([exe, '4', '4', '4', str(seed), str(10**8), '5000', '0', '0', '60', init], capture_output=True, text=True, timeout=120)
        s, bs, cs = parse_out(r.stdout)
        rec = {'start': name, 'R0': len(sc), 'pairs0': npairs(sc), 'seed': seed, 'best': int(s[1]), 'flips': int(s[2]), 'sec': float(s[3]),
               'iters': int(s[4]), 'plus': int(s[5]), 'red': int(s[7]), 'cur_R': len(cs), 'pairs_cur': npairs(cs),
               'cur_same_as_start': set(cs) == set(sc)}
        res.append(rec); print(json.dumps(rec, ensure_ascii=False))
json.dump(res, open(os.path.join(HERE, 'trap_check.json'), 'w'), ensure_ascii=False, indent=1)
