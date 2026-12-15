"""FMM-01, раунд 1 проверяющего: проба поведения Python-модулей (scheme.py, verify.py, flip.py) для мутантов.
Независимая от самопроверок мера «мутант меняет поведение»: набор входов настоящей формы, ответы пишутся в json;
мутант меняет поведение, если ответы отличаются от ответов исходного кода. Заглушки — stubs/ (вывод исходных flip.c и
pool.c коммита 2a9c9469: flip 3 3 3 1 200000 1000000 0 0 0; flip 3 3 3 2 …; pool 2 3 3 1 100000 5 15 2; flip 3 3 3 6 200000 2000 2 0 0).
python3 probe.py папка_кода out.json"""
import json, os, random, subprocess, sys, tempfile
CODE = os.path.abspath(sys.argv[1]); OUT = sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__)); STUBS = os.path.join(HERE, "stubs")
sys.path.insert(0, CODE)
res = {}


def put(key, fn):
    try:
        v = fn()
        res[key] = v if isinstance(v, (bool, int, str, type(None))) else json.loads(json.dumps(v, default=str))
    except Exception as e:  # noqa: BLE001
        res[key] = "EXC " + type(e).__name__


def read(name): return open(os.path.join(STUBS, name)).read()


def scheme_of(text, which="best"):
    L = text.rstrip("\n").split("\n"); iS = next(i for i, l in enumerate(L) if l.startswith("S ")); r = int(L[iS].split()[1])
    if which == "best": return [tuple(int(x, 16) for x in L[iS + 1 + k].split()) for k in range(r)]
    iC = next(i for i, l in enumerate(L) if l.startswith("C ")); return [tuple(int(x, 16) for x in l.split()) for l in L[iC + 1:]]


try:
    import scheme as S
except Exception as e:  # noqa: BLE001
    S = None; res["import scheme"] = "EXC " + type(e).__name__
if S is not None:
    U, V, W = S.strassen(); z = S.to_z2(U, V, W)
    z23 = scheme_of(read("flip333_s1.txt")); z24 = scheme_of(read("flip333_s2.txt"))
    rng = random.Random(11); bad23 = []
    for _ in range(6):
        t = [list(x) for x in z23]; r = rng.randrange(len(t)); q = rng.randrange(3); t[r][q] ^= 1 << rng.randrange(9); bad23.append([tuple(x) for x in t])
    cands = {
        "strassen": (z, (2, 2, 2)), "empty": ([], (2, 2, 2)), "drop": (z[1:], (2, 2, 2)),
        "bit_a": ([(z[0][0] ^ 2,) + z[0][1:]] + z[1:], (2, 2, 2)), "bit_c": ([z[0][:2] + (z[0][2] ^ 1,)] + z[1:], (2, 2, 2)),
        "dup": (z + [z[0]], (2, 2, 2)), "swapc": ([(z[0][0], z[0][1], z[1][2]), (z[1][0], z[1][1], z[0][2])] + z[2:], (2, 2, 2)),
        "std234": (S.standard(2, 3, 4), (2, 3, 4)), "std345": (S.standard(3, 4, 5), (3, 4, 5)), "std444": (S.standard(4, 4, 4), (4, 4, 4)),
        "std345_drop": (S.standard(3, 4, 5)[1:], (3, 4, 5)), "z23": (z23, (3, 3, 3)), "z24": (z24, (3, 3, 3)),
        "z23_highbit": ([(z23[0][0] | 1 << 40,) + z23[0][1:]] + z23[1:], (3, 3, 3)),
    }
    for i, b in enumerate(bad23): cands[f"z23_bad{i}"] = (b, (3, 3, 3))
    for k, (t, f) in cands.items():
        put(f"check_z2 {k}", lambda t=t, f=f: S.check_z2(t, *f))
        put(f"check_z2_random {k}", lambda t=t, f=f: S.check_z2_random(t, *f))
    U2 = U.copy(); U2[3, 3] = 2; Us = U.copy(); Us[5, 0] = 1
    put("check_int strassen", lambda: S.check_int(U, V, W, 2, 2, 2)); put("check_int coef2", lambda: S.check_int(U2, V, W, 2, 2, 2))
    put("check_int sign", lambda: S.check_int(Us, V, W, 2, 2, 2)); put("to_z2 strassen", lambda: S.to_z2(U, V, W))
    put("to_z2 coef2", lambda: S.to_z2(U2, V, W)); put("target 234 sum", lambda: int(S.target(2, 3, 4).sum()))
    import numpy as np
    r_ = np.random.default_rng(3); A = r_.integers(0, 2, (3, 3)); B_ = r_.integers(0, 2, (3, 3))
    put("apply_z2 z23", lambda: S.apply_z2(z23, A, B_, 3, 3, 3).tolist())
    put("tensor_z2 z23 sum", lambda: int(S.tensor_z2(z23, 3, 3, 3).sum()))

try:
    import verify as VR
except Exception as e:  # noqa: BLE001
    VR = None; res["import verify"] = "EXC " + type(e).__name__
if VR is not None:
    tmp = tempfile.mkdtemp(prefix="probe_")
    def rep(lines, f=(3, 3, 3), name="x.txt"):
        fn = os.path.join(tmp, name); open(fn, "w").write("\n".join(lines) + "\n"); r = VR.report(fn, *f)
        return {k: r[k] for k in ("summary", "trajectory", "best", "current", "ok", "best_scheme")}
    L0 = read("flip333_s1.txt").rstrip("\n").split("\n"); iS = next(i for i, l in enumerate(L0) if l.startswith("S ")); iC = next(i for i, l in enumerate(L0) if l.startswith("C "))
    def fb(line, pos, bit): g = line.split(); g[pos] = "%x" % (int(g[pos], 16) ^ (1 << bit)); return " ".join(g)
    variants = {"exact": L0, "plus": read("flip333_plus_s6.txt").rstrip("\n").split("\n")}
    Lb = list(L0); Lb[iS + 3] = fb(Lb[iS + 3], 1, 3); variants["bad_best"] = Lb
    Lc = list(L0); Lc[iC + 4] = fb(Lc[iC + 4], 2, 5); variants["bad_cur"] = Lc
    Lt = list(L0); Lt.insert(iS, "B %d %s 0.1" % (int(L0[iS].split()[1]) - 1, L0[iS].split()[2])); variants["lie_B"] = Lt
    variants["trailing"] = list(L0) + list(L0)
    Ld = list(L0); del Ld[iC + 1]; g = Ld[iC].split(); g[1] = str(int(g[1]) - 1); Ld[iC] = " ".join(g); variants["cur_short"] = Ld
    for k, v in variants.items(): put(f"report {k}", lambda v=v: rep(v))
    put("report pool", lambda: rep(read("pool233_s1.txt").rstrip("\n").split("\n"), (2, 3, 3)))
    fa = os.path.join(tmp, "a.txt"); fb_ = os.path.join(tmp, "b.txt"); open(fa, "w").write(read("flip333_s1.txt")); open(fb_, "w").write(read("flip333_s2.txt"))
    def main2():
        r = subprocess.run([sys.executable, os.path.join(CODE, "verify.py"), "3", "3", "3", fa, fb_], capture_output=True, text=True,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        return [(x["file"], x["ok"], x["best"]["rank"]) for x in json.loads(r.stdout)]
    put("verify main 2 files", main2)

try:
    import flip as FP
except Exception as e:  # noqa: BLE001
    FP = None; res["import flip"] = "EXC " + type(e).__name__
if FP is not None and S is not None:
    put("walk 222", lambda: [len(x) if isinstance(x, list) else x for x in [FP.walk(S.standard(2, 2, 2), 20000, random.Random(2), limit=7)[0]]] +
        [sorted(FP.walk(S.standard(2, 2, 2), 20000, random.Random(2), limit=7)[0])])
    put("walk 333", lambda: sorted(FP.walk(S.standard(3, 3, 3), 3000, random.Random(1))[0]))
    put("reduce ab", lambda: FP._reduce([(1, 2, 4), (1, 2, 8), (16, 32, 64)]))
    put("reduce ac", lambda: FP._reduce([(1, 2, 4), (1, 8, 4), (16, 32, 64)]))
    put("reduce bc", lambda: FP._reduce([(1, 2, 4), (8, 2, 4), (16, 32, 64)]))
    put("reduce zero_c", lambda: FP._reduce([(1, 2, 0), (16, 32, 64)]))
    def fl():
        T = [(1, 2, 4), (1, 8, 16), (32, 64, 128)]; FP.flip(T, 0, 1, 0); return T
    put("flip a", fl)
json.dump(res, open(OUT, "w"), ensure_ascii=False, sort_keys=True)
