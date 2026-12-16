"""Граничные миры для дифференциального зонда мутантов pilot.py (мутант против исходника на одних входах). Каждый мир —
подменённые par/check_out/run1/km_loop и малый вход; печатает json с полями, которые мир проверяет.
python3 worlds.py FMM_DIR"""
import copy, json, os, sys, tempfile
FMM = os.path.abspath(sys.argv[1]); sys.path.insert(0, FMM)
T = tempfile.mkdtemp(prefix='w_'); tempfile.tempdir = T
import pilot as P  # noqa: E402
EXE = {"flip": "FLIP", "pool": "POOL"}; R = {}; CMD = []; TOUT = []
def par_rc(bad=()):
    def par(tasks, workers):
        out = {}
        for k, c, o, t in tasks:
            CMD.append((k, tuple(str(x) for x in c[1:]))); TOUT.append((k, t)); out[k] = {"rc": 1 if k in bad else 0, "wall": 1.0, "stderr": ""}
        return out
    return par
def safe(fn):
    try: return fn()
    except Exception as e: return "EXC " + type(e).__name__
def key(o): return os.path.basename(o)[:-4]
P.DRY = False
# W1: П1, путь walk 1 сид 1001 — каскад 24 → 22 (ранг 22, 23 нет в трассе); остальные — 23 на 1000 + сид
def co1(o, fmt):
    k = key(o); kind, s = int(k[1]), int(k.split('_s')[1])
    if k == 'w1_s1001': return {"ok": True, "best": 22, "current": 22, "traj": [(27, 0), (24, 10), (22, 20)]}
    if k == 'w1_s1002': return {"ok": True, "best": 24, "current": 24, "traj": [(27, 0), (24, 10)]}
    if k == 'w1_s1003': return {"ok": False, "best": 24, "current": 24, "traj": [(27, 0), (24, 10)]}
    return {"ok": True, "best": 23, "current": 23, "traj": [(27, 0), (24, 10), (23, 10**6 - s)]}
P.check_out = co1; P.par = par_rc()
r = safe(lambda: P.p1(EXE, T, 4))
R['W1'] = r if isinstance(r, str) else {'it1001': [x['iters_to_23'] for x in r['runs'] if x['key'] == 'w1_s1001'][0], 'summ': r['summary'], 'crit': r['criterion']}
# W4: rc ≠ 0 при ok в П1, П2, П3а, П4
P.check_out = lambda o, fmt: {"ok": True, "best": 23, "current": 23, "traj": [(27, 0), (23, 5)]}
P.par = par_rc(bad={'w1_s1050'}); r = safe(lambda: P.p1(EXE, T, 4)); R['W4_p1'] = r if isinstance(r, str) else r['criterion']
P.check_out = lambda o, fmt: {"ok": True, "best": P.MUST.get(fmt, 40), "current": 1, "traj": [(9, 0)]}
P.par = par_rc(bad={'f222_s2001'}); r = safe(lambda: P.p2(EXE, T, 4, ['222', '223'], 5)); R['W4_p2'] = r if isinstance(r, str) else r['criterion']
def co3(vals_w, vals_wo, cur=None, bad=()):
    def co(o, fmt):
        k = key(o); L = int(k[1:].split('_s')[0]); s = (int(k.split('_s')[1]) - 3001) % 10; v = (vals_w if L > 0 else vals_wo)[s % len(vals_w)]
        c = (cur[s] if (cur and L > 0) else v)
        return {"ok": not (L > 0 and s in bad), "best": v, "current": c, "traj": [(64, 0), (v + 2, 10**6), (v, 10**8)]}
    return co
P.check_out = co3([49] * 10, [54] * 10); P.par = par_rc(bad={'L0_s3005'}); r = safe(lambda: P.p3a(EXE, T, 4)); R['W4_p3a'] = r if isinstance(r, str) else r['criterion']
P.check_out = lambda o, fmt: {"ok": True, "best": 9, "current": 9, "traj": [(9, 0)], "flips_per_s": 1.0}
P.par = par_rc(bad={'f444_w0'}); r = safe(lambda: P.p4(EXE, T, 4, 60)); R['W4_p4'] = r if isinstance(r, str) else r['criterion']
# W5: сухой прогон — критерий не оценивается (П1, П3а)
P.DRY = True; P.par = par_rc(); P.check_out = co1; r = safe(lambda: P.p1(EXE, T, 4)); R['W5_p1'] = r if isinstance(r, str) else r['criterion']['passed']
P.check_out = co3([49] * 2, [54] * 2); r = safe(lambda: P.p3a(EXE, T, 4)); R['W5_p3a'] = r if isinstance(r, str) else r['criterion']['passed']
P.DRY = False
# W6: П2 без цели; W7: П2а с рангом ниже известного (2×2×2: 6)
P.check_out = lambda o, fmt: {"ok": True, "best": 60, "current": 60, "traj": [(64, 0), (60, 5)]}
r = safe(lambda: P.p2(EXE, T, 4, ['444'], 5)); R['W6'] = r if isinstance(r, str) else r['criterion']['passed']
P.check_out = lambda o, fmt: {"ok": True, "best": {"222": 6}.get(fmt, P.MUST.get(fmt)), "current": 1, "traj": [(9, 0)]}
r = safe(lambda: P.p2(EXE, T, 4, ['222', '223'], 5)); R['W7'] = r if isinstance(r, str) else r['criterion']['passed']
# W8: событие трассы ровно на 10⁶; W9: медиана по несортированному порядку сидов; W10: текущая ≠ лучшей; W11: один прогон без правды
def co8(o, fmt):
    return {"ok": True, "best": 50, "current": 50, "traj": [(64, 0), (55, 10**6), (50, 10**7)]}
P.check_out = co8; r = safe(lambda: P.p3a(EXE, T, 4)); R['W8'] = r if isinstance(r, str) else r['runs'][0]['min_rank_at']
P.check_out = co3([49, 49, 49, 49, 56, 56, 49, 49, 49, 49], [54] * 10); r = safe(lambda: P.p3a(EXE, T, 4)); R['W9'] = r if isinstance(r, str) else r['criterion']
P.check_out = co3([49] * 10, [54] * 10, cur=[60] * 10); r = safe(lambda: P.p3a(EXE, T, 4)); R['W10'] = r if isinstance(r, str) else r['criterion']
P.check_out = co3([49] * 10, [54] * 10, bad=(3,)); r = safe(lambda: P.p3a(EXE, T, 4)); R['W11'] = r if isinstance(r, str) else r['criterion']
# W12: П3б — один прогон KM без правды, порядок лучших не отсортирован
stub = os.path.join(T, 'kmstub'); os.makedirs(stub); open(os.path.join(stub, 'stub_km.py'), 'w').write('')
real_run1, real_km = P.run1, P.km_loop; KMB = {3201: 52, 3202: 50, 3203: 51, 3204: 49}
P.run1 = lambda cmd, outpath, timeout: (TOUT.append(('p3b_ours', timeout)) or {"rc": 0, "wall": 1.0, "stderr": ""})
P.km_loop = lambda kmbin, fmt, seconds, L, seed0, work, keep: {"code": "KM2023", "seed": seed0, "ok": seed0 != 3203, "best": KMB[seed0]}
P.check_out = lambda o, fmt: {"ok": True, "best": {3101: 53, 3102: 49, 3103: 51, 3104: 50}[int(os.path.basename(o)[6:10])], "current": 1, "traj": []}
r = safe(lambda: P.p3b(EXE, T, 4, '444', 5, stub)); R['W12'] = r if isinstance(r, str) else {'crit': r['criterion'], 'summ': r['summary']}
P.run1, P.km_loop = real_run1, real_km
# W13: km_loop — подменный KM отдаёт ту же схему (ранг тот же) с переставленными строками; какая сохранена
import scheme as S  # noqa: E402
fake = os.path.join(T, 'fakekm_rot.py'); src = os.path.join(T, 'strassen224.exp')
ST = [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)]
def fac(x, letter, r, c, tr=False):
    names = [f"{letter}{(k % c) + 1}{(k // c) + 1}" if tr else f"{letter}{(k // c) + 1}{(k % c) + 1}" for k in range(r * c) if x >> k & 1]
    return "(" + "+".join(names) + ")"
open(src, 'w').write("\n".join(fac(a, 'a', 2, 2) + '*' + fac(b, 'b', 2, 2) + '*' + fac(c, 'c', 2, 2, tr=True) for a, b, c in ST) + "\n")
open(fake, 'w').write("#!/usr/bin/env python3\nimport sys\nf, n, m, p, L, sp, rs, dist, chk, seed = sys.argv[1:11]\n"
                      "lines = [x for x in open(" + repr(src) + ").read().split('\\n') if x.strip()]\nk = int(seed) % 7\n"
                      "lines = lines[k:] + lines[:k]\nname = 'kr%s.exp' % seed\nopen(name, 'w').write('\\n'.join(lines) + '\\n')\nprint('%s,%d' % (name, len(lines)))\n")
os.chmod(fake, 0o755); keep = os.path.join(T, 'keep13.exp')
r = safe(lambda: P.km_loop(fake, '222', 0.3, 1000, 5, os.path.join(T, 'kw13'), keep))
k0 = (5 * 10**6) % 7
first = [x for x in open(src).read().split('\n') if x.strip()][k0]
R['W13'] = r if isinstance(r, str) else {'ok': r['ok'], 'kept_first_line_is_call0': open(keep).read().split('\n')[0] == first, 'best': r['best']}
# W16: П4 — команда несёт предел времени seconds; W17: таймауты частей
CMD.clear(); TOUT.clear(); P.check_out = lambda o, fmt: {"ok": True, "best": 9, "current": 9, "traj": [(9, 0)], "flips_per_s": 1.0}; P.par = par_rc()
safe(lambda: P.p4(EXE, T, 4, 60)); R['W16'] = sorted({c[-1] for k, c in CMD})
R['W17'] = {}
for nm, fn in (('p1', lambda: P.p1(EXE, T, 4)), ('p2', lambda: P.p2(EXE, T, 4, ['222'], 900)), ('p3a', lambda: P.p3a(EXE, T, 4)), ('p4', lambda: P.p4(EXE, T, 4, 60))):
    TOUT.clear(); P.check_out = co1 if nm == 'p1' else (co3([49] * 10, [54] * 10) if nm == 'p3a' else (lambda o, fmt: {"ok": True, "best": 7, "current": 7, "traj": [(8, 0), (7, 1)], "flips_per_s": 1.0}))
    safe(fn); R['W17'][nm] = sorted({t for _, t in TOUT})
print(json.dumps(R, ensure_ascii=False, sort_keys=True, default=str))
