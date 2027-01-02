"""FMM-01, р2 проверяющего: проба поведения verify.py, km_import.py и кода критериев pilot.py — для решения «мутант меняет
поведение». Входы построены вручную (форма настоящего вывода: трасса B, строки P, сводка S, схемы), значения по обе стороны
порогов; подпроцессы pilot.py подменены записью команд. Ничего не считается долго; код KM не запускается.
python3 probe_py.py ПАПКА_КОДА out.json"""
import json, os, sys, tempfile, time, subprocess
CODE, OUT = os.path.abspath(sys.argv[1]), sys.argv[2]
sys.path.insert(0, CODE)
KMDIR = "/tmp/claude-0/s/165575337334/scratchpad/ext/flips/solutions"
STUB = "/tmp/claude-0/s/165575337334/scratchpad/kmstub"
TMP = tempfile.mkdtemp(prefix="pp_")
res = {}


def safe(fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        return "EXC " + type(e).__name__


STR = [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)]


def out_text(best, cur, traj=((8, 0), (7, 12)), extra_B="", s_extra="", c_count=None, plines=()):
    L = [f"B {r} {f} 0.0{k}" + extra_B for k, (r, f) in enumerate(traj)] + list(plines)
    L.append(f"S {len(best)} 100 0.1 100 0 0 1 0" + s_extra)
    L += ["%x %x %x" % t for t in best]
    L.append(f"C {len(cur) if c_count is None else c_count}")
    L += ["%x %x %x" % t for t in cur]
    return "\n".join(L) + "\n"


# ---------- verify.py ----------
try:
    import verify as V
    cases = {
        "ok": out_text(STR, STR),
        "zero_term": out_text(STR + [(0x3, 0x0, 0x5)], STR, traj=((8, 0),)),
        "outbit_only": out_text(STR + [(16, 1, 1)], STR, traj=((8, 0),)),
        "outbit_plus": out_text(STR[:-1] + [(STR[-1][0] | 32, STR[-1][1], STR[-1][2])], STR),
        "extra_B_field": out_text(STR, STR, extra_B=" x"),
        "S_extra": out_text(STR, STR, s_extra=" 9"),
        "C_mismatch": out_text(STR, STR, c_count=6),
        "nonstrict": out_text(STR, STR, traj=((8, 0), (8, 5), (7, 12))),
        "pool": out_text(STR, STR, plines=("P 7 3 5",)),
        "trace_first": out_text(STR, STR, traj=((7, 0),)),
    }
    vr = {}
    for k, txt in cases.items():
        p = os.path.join(TMP, k + ".txt"); open(p, "w").write(txt)
        vr[k] = safe(lambda: (lambda r: {x: r[x] for x in ("best", "current", "consistent", "ok")})(V.report(p, 2, 2, 2)))
    std234 = [(1 << (i * 3 + j), 1 << (j * 4 + k), 1 << (i * 4 + k)) for i in range(2) for j in range(3) for k in range(4)]
    vr["check234"] = safe(lambda: V.check(std234, 2, 3, 4))
    s = [(1, 1, 1), (1, 1, 2)]  # пара с двумя общими множителями
    g3 = [(1, 1, 4), (1, 2, 8), (1, 3, 16)]  # группа a=1: b зависимы (1+2=3)
    z2 = [(1, 1, 0), (2, 2, 2)]
    gpos2 = [(1, 4, 8), (2, 8, 8), (4, 12, 8)]  # группа c=8: b зависимы — видна только по позиции 2
    vr["irr"] = [safe(lambda t=t: V.irreducible(t)) for t in (STR, s, g3, z2, gpos2)]
    res["verify"] = vr
except Exception as e:  # noqa: BLE001
    res["verify"] = "IMPORT " + repr(e)[:80]

# ---------- km_import.py ----------
try:
    import km_import as K
    kr = {}
    lines = ["(a11+a22)*(b11+b22)*(c11+c22)", "-((a21+a22)*b11*(c12-c22))", "a11*(b12-b22+2*b11)*(c21+c22)", "(-a11+a21)*(b11+b12)*c22",
             "-(a11+a12)*(b22)*(c11-c21)", "(2*a11)*(b11)*(c11)"]
    kr["lines"] = [safe(lambda l=l: K.parse_text(l, 2, 2, 2)) for l in lines]
    kr["rect"] = safe(lambda: K.parse_text("a11*b14*c42\na23*b34*c42", 2, 3, 4))
    kr["name"] = [safe(lambda n=n: K.format_from_name(n)) for n in ("555-97-mod0a.exp", "444-47-mod2.exp")]
    kr["init"] = safe(lambda: K.init_text(STR))
    files = sorted(f for f in os.listdir(KMDIR) if f.endswith(".exp"))
    allk = []
    for f in files:
        def one(f=f):
            (n, m, p), named, mod = K.format_from_name(f)
            t = K.load_exp(os.path.join(KMDIR, f), n, m, p)
            return [f, len(t), sum(hash(x) % 1000003 for x in t) % 1000003]
        allk.append(safe(one))
    kr["all"] = allk
    res["km_import"] = kr
except Exception as e:  # noqa: BLE001
    res["km_import"] = "IMPORT " + repr(e)[:80]

# ---------- pilot.py: критерии и команды ----------
try:
    import pilot as P
    pr = {}
    # check_out на настоящих по форме файлах
    good = os.path.join(TMP, "good.txt"); open(good, "w").write(out_text(STR, STR))
    badt = os.path.join(TMP, "bad.txt"); open(badt, "w").write(out_text(STR[:-1] + [(STR[-1][0] ^ 1, STR[-1][1], STR[-1][2])], STR))
    junk = os.path.join(TMP, "junk.txt"); open(junk, "w").write("нет вывода\n")
    pr["check_out"] = [safe(lambda f=f: (lambda r: [r.get("ok"), r.get("best")])(P.check_out(f, "222"))) for f in (good, badt, junk)]
    CMDS = []

    def fake_par(tasks, workers):
        out = {}
        for k, c, o, t in tasks:
            CMDS.append([str(x) for x in c[1:]] + [str(t)]); out[k] = {"rc": 0, "wall": 1.0, "stderr": ""}
        return out
    P.par = fake_par
    EXE = {"flip": "FLIP", "pool": "POOL"}

    # П1, сценарий A: все прошли правду, у шага KM ровно 90 из 100 дошли до 23 (граница), у равномерного — 50.
    # Сценарий B: у шага KM 89 честных 23 и ещё одна «23», не прошедшая правду (сиды 99, 100 — не ok).
    def mk_p1(scn):
        def co_p1(o, fmt):
            b = os.path.basename(o)[:-4]; kind, seed = int(b[1]), int(b.split("_s")[1]) % 1000
            if seed == 0: seed = 1000
            okr = not (scn == "B" and kind == 1 and seed in (99, 100))
            if kind == 1: best = 23 if (seed <= 90 if scn == "A" else (seed <= 89 or seed == 99)) else 24
            else: best = 23 if seed <= 50 else 24
            return {"ok": okr, "best": best, "traj": [(27, 0), (24, 100 + seed), (23, 1000 + seed)] if best == 23 else [(27, 0), (24, 100 + seed)]}
        return co_p1
    P.DRY = False; pr["p1"] = {}
    for scn in ("A", "B"):
        P.check_out = mk_p1(scn); CMDS.clear()
        r1 = safe(lambda: P.p1(EXE, TMP, 4))
        pr["p1"][scn] = r1 if isinstance(r1, str) else {"summary": r1["summary"], "crit": r1["criterion"], "cmds": sorted(CMDS)[:3] + [len(CMDS)],
                                                       "iters": [x.get("iters_to_23") for x in r1["runs"]][:5]}

    # П2: все MUST дошли, кроме 2×3×4 (21 при цели 20)
    def co_p2(o, fmt):
        best = {"234": 21}.get(fmt, P.MUST.get(fmt, 99))
        return {"ok": True, "best": best}
    P.check_out = co_p2; CMDS.clear()
    r2 = safe(lambda: P.p2(EXE, TMP, 4, ["222", "223", "224", "233", "225", "234", "333", "444"], 900))
    pr["p2"] = r2 if isinstance(r2, str) else {"crit": r2["criterion"], "cmds": sorted(CMDS)}

    # П3а: три сценария — медианы 50 против 50,5 (верхняя медиана меняет исход), равные медианы, один прогон с плюсами не прошёл правду
    def mk_co(with_v, without_v, bad_with=()):
        def co(o, fmt):
            b = os.path.basename(o)[:-4]; L = int(b[1:].split("_s")[0]); s = int(b.split("_s")[1]) % 10
            v = (with_v if L > 0 else without_v)[s]
            return {"ok": not (L > 0 and s in bad_with), "best": v, "traj": [(64, 0), (v + 3, 5 * 10**6), (v, 9 * 10**7)]}
        return co
    p3 = {}
    for name, w, wo, bad in [("A", [48, 48, 48, 48, 49, 51, 51, 51, 51, 51], [50, 50, 50, 50, 50, 51, 51, 51, 51, 51], ()),
                             ("B", [50] * 10, [50] * 10, ()), ("C", [49] * 10, [50] * 10, (3,))]:
        P.check_out = mk_co(w, wo, bad); CMDS.clear()
        r3 = safe(lambda: P.p3a(EXE, TMP, 4))
        p3[name] = r3 if isinstance(r3, str) else {"crit": r3["criterion"], "mra": r3["runs"][0]["min_rank_at"]}
    p3["cmds"] = sorted(CMDS)
    pr["p3a"] = p3

    # П3б: команды обоих кодов и правда; km_loop подменён записью аргументов
    KML = []

    def fake_km(kmbin, fmt, seconds, L, seed0, work, keep):
        KML.append([fmt, seconds, L, seed0]); return {"code": "KM2023", "seed": seed0, "ok": seed0 % 2 == 0, "best": 50}
    real_km = P.km_loop
    P.km_loop = fake_km; P.check_out = lambda o, fmt: {"ok": True, "best": 49}; CMDS.clear()
    RUNS = []

    def fake_run1(cmd, outpath, timeout):
        RUNS.append([str(x) for x in cmd[1:]] + [str(timeout)]); return {"rc": 0, "wall": 1.0, "stderr": ""}
    real_run1 = P.run1; P.run1 = fake_run1
    r4 = safe(lambda: P.p3b(EXE, TMP, 4, "444", 1800, STUB))
    pr["p3b"] = r4 if isinstance(r4, str) else {"crit": r4["criterion"], "summary": r4["summary"], "ours": sorted(RUNS), "km": sorted(KML)}
    P.run1 = real_run1; P.km_loop = real_km

    # km_loop на подменном коде KM: (а) честный — схема и ранг верны; (б) ранг в выводе на 1 больше числа слагаемых;
    # аргументы командной строки записываются
    fake = os.path.join(TMP, "fakekm.py")
    open(fake, "w").write("#!/usr/bin/env python3\nimport sys, json\nf, n, m, p, L, sp, rs, dist, chk, seed = sys.argv[1:11]\n"
                          "open('args.log', 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
                          "lines = [x for x in open(f).read().split('\\n') if x.strip()]\n"
                          "lie = 1 if int(seed) // 1000 == 7 else 0\nname = 'kf%s.exp' % seed\nopen(name, 'w').write('\\n'.join(lines) + '\\n')\n"
                          "print('%s,%d' % (name, len(lines) - lie))\n")
    os.chmod(fake, 0o755)
    kl = {}
    for seed0 in (6, 7):
        w = os.path.join(TMP, f"kmw{seed0}")
        r = safe(lambda: P.km_loop(fake, "222", 0.4, 1000, seed0, w, os.path.join(TMP, f"keep{seed0}.exp")))
        args = [json.loads(x) for x in open(os.path.join(w, "args.log"))][:1] if os.path.exists(os.path.join(w, "args.log")) else None
        kl[seed0] = r if isinstance(r, str) else {"ok": r["ok"], "best": r["best"], "args": [a[1:9] for a in args] if args else None,
                                                    "time_ok": r["wall"] >= 0.35}
    pr["km_loop"] = kl
    res["pilot"] = pr
except Exception as e:  # noqa: BLE001
    res["pilot"] = "IMPORT " + repr(e)[:120]

json.dump(res, open(OUT, "w"), ensure_ascii=False, default=str)
