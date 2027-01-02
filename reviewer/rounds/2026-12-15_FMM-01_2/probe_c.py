"""FMM-01, р2 проверяющего: проба поведения перебора на C (flip.c, pool.c, flipcore.h) — для решения «мутант меняет поведение».
Сиды — не из пилота (21–29). Каждая строка вывода нормирована: без секунд; у прогонов с пределом времени — только категория
времени и признаки структуры (счёт там зависит от скорости машины).
python3 probe_c.py ПАПКА_КОДА out.json"""
import json, os, subprocess, sys, tempfile, time

CODE, OUT = os.path.abspath(sys.argv[1]), sys.argv[2]
B = tempfile.mkdtemp(prefix="pc_")
ok = {}
for prog in ("flip", "pool"):
    r = subprocess.run(["gcc", "-O2", "-o", os.path.join(B, prog), os.path.join(CODE, prog + ".c")], capture_output=True, text=True)
    ok[prog] = r.returncode == 0
res = {"build": ok}
if not all(ok.values()):
    json.dump(res, open(OUT, "w")); sys.exit(0)


def norm(text):
    out = []
    for line in text.rstrip("\n").split("\n"):
        f = line.split()
        if f and f[0] == "B": out.append(" ".join(f[:3]))
        elif f and f[0] == "S": out.append(" ".join(f[:3] + f[4:]))
        else: out.append(line)
    return out


def run(prog, args, init=None, timeout=10):
    cmd = [os.path.join(B, prog)] + [str(a) for a in args] + ([init] if init else [])
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout, time.time() - t0, r.returncode
    except subprocess.TimeoutExpired:
        return "TIMEOUT", time.time() - t0, -9


def wr(name, terms):
    fn = os.path.join(B, name); open(fn, "w").write("%d\n" % len(terms) + "".join("%x %x %x\n" % t for t in terms)); return fn


STRASSEN = [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)]
fs = wr("strassen.txt", STRASSEN)
std2 = [(1 << (i * 2 + j), 1 << (j * 2 + k), 1 << (i * 2 + k)) for i in range(2) for j in range(2) for k in range(2)]
# сводимая каскадом схема 2×2×2: стандарт, у которого слагаемое 0 расщеплено дважды по позиции 2 (две лишние пары)
t0_ = std2[0]
casc = std2[1:] + [(t0_[0], t0_[1], 0x1), (t0_[0], t0_[1], 0x2), (t0_[0], t0_[1], 0x2 ^ t0_[2] ^ 0x1)]
fc = wr("cascade.txt", casc)
# схема с нулевым множителем в позиции 2 и парой: два шага сведения подряд
zc = std2 + [(0x3, 0x3, 0x0)]
fz = wr("zero2.txt", zc)
# заход 2 (после первого прогона мутантов): несводимая схема 2×2×3 ранга 39 — текущая схема исходного flip
# (2 2 3 31 20000 3 0 0 0); у пула с неё бывают каскады после flip в km_alg1 (шаг 4) — проба для K38
HI223 = [(14, 13, 42), (2, 21, 10), (10, 33, 19), (1, 19, 54), (3, 51, 19), (11, 34, 15), (11, 6, 6), (13, 26, 19), (3, 23, 11),
         (4, 6, 18), (2, 42, 59), (8, 39, 27), (15, 24, 40), (7, 2, 27), (6, 24, 28), (10, 24, 17), (7, 38, 24), (2, 10, 25),
         (10, 11, 45), (4, 25, 31), (1, 43, 44), (6, 16, 50), (1, 7, 32), (8, 14, 13), (5, 26, 22), (8, 43, 1), (5, 1, 33),
         (11, 52, 53), (3, 57, 49), (3, 56, 52), (10, 2, 50), (15, 33, 24), (9, 21, 4), (8, 8, 59), (15, 11, 18), (7, 16, 10),
         (7, 27, 22), (3, 19, 43), (8, 52, 11)]
fh = wr("hi223.txt", HI223)

D = {}
for key, prog, args, init in [
    ("w1 333 21", "flip", [3, 3, 3, 21, 50000, 0, 1, 0, 0], None),
    ("w1 333 22 L300", "flip", [3, 3, 3, 22, 50000, 300, 1, 0, 0], None),
    ("w0 333 23 L300", "flip", [3, 3, 3, 23, 80000, 300, 0, 0, 0], None),
    ("w0 333 24", "flip", [3, 3, 3, 24, 80000, 0, 0, 0, 0], None),
    ("w1 444 21", "flip", [4, 4, 4, 21, 15000, 0, 1, 0, 0], None),
    ("w0 444 25 L2000", "flip", [4, 4, 4, 25, 200000, 2000, 0, 0, 0], None),
    ("w1 234 26 L200", "flip", [2, 3, 4, 26, 30000, 200, 1, 0, 0], None),
    ("w1 333 27 t23", "flip", [3, 3, 3, 27, 200000, 0, 1, 23, 0], None),
    ("iso L10 w0", "flip", [2, 2, 2, 21, 1000, 10, 0, 0, 0], fs),
    ("iso L10 w1", "flip", [2, 2, 2, 22, 997, 10, 1, 0, 0], fs),
    ("iso L0", "flip", [2, 2, 2, 23, 1000, 0, 0, 0, 0], fs),
    ("iso L7 steps 23", "flip", [2, 2, 2, 24, 23, 7, 0, 0, 0], fs),
    ("cascade flip", "flip", [2, 2, 2, 25, 0, 0, 0, 0, 0], fc),
    ("cascade flip w1", "flip", [2, 2, 2, 26, 200, 0, 1, 0, 0], fc),
    ("zero2 flip", "flip", [2, 2, 2, 27, 0, 0, 0, 0, 0], fz),
    ("pool 233 21", "pool", [2, 3, 3, 21, 100000, 5, 15, 3], None),
    ("pool 333 22", "pool", [3, 3, 3, 22, 200000, 4, 24, 3], None),
    ("pool 224 23", "pool", [2, 2, 4, 23, 100000, 6, 14, 3], None),
    ("pool cascade", "pool", [2, 2, 2, 24, 1000, 3, 7, 3], fc),
    ("pool zero2", "pool", [2, 2, 2, 25, 1000, 3, 7, 3], fz),
    # заход 2: границы и редкие ветви
    ("iso L7 steps 8", "flip", [2, 2, 2, 24, 8, 7, 0, 0, 0], fs),          # it + d == steps: плюс на последней итерации (F06)
    ("plus fails 112", "flip", [1, 1, 2, 30, 60, 3, 0, 0, 0], None),       # единственная пара делит множитель: плюс не находит пары (F10)
    ("plus cascade 223", "flip", [2, 2, 3, 39, 20000, 10, 0, 0, 0], None), # каскад после плюса ниже лучшего (F11)
    ("pool hi223 31", "pool", [2, 2, 3, 31, 2000, 4, 11, 0], fh),          # каскад после flip в km_alg1 (K38)
    ("pool hi223 33", "pool", [2, 2, 3, 33, 2000, 4, 11, 0], fh),
    ("w1 222 52 L3", "flip", [2, 2, 2, 52, 3000, 3, 1, 0, 0], None),       # много сведений при шаге KM: запрет шага назад после сведения (K18)
]:
    txt, sec, rc = run(prog, args, init)
    D[key] = {"rc": rc, "out": norm(txt) if rc == 0 else txt[:200]}
# прогоны с пределом времени: категория времени и структура
for key, prog, args, lim in [("time flip", "flip", [3, 3, 3, 28, 10**12, 0, 0, 0, 0.5], 0.5),
                             ("time pool", "pool", [3, 3, 3, 29, 10**6, 50, 0, 0.25], 0.25),
                             ("time pool 555", "pool", [5, 5, 5, 21, 10**6, 3, 0, 0.3], 0.3),
                             ("time pool iso", "pool", [2, 2, 2, 26, 1000, 3, 0, 0.2], 0.2)]:
    txt, sec, rc = run(prog, args, timeout=20)
    S = next((l.split() for l in txt.split("\n") if l.startswith("S ")), None)
    # заход 2: «перебор времени» — по отношению к пределу (в заходе 1 порог 1,6·lim + 0,3 с не видел удвоения F16)
    D[key] = {"rc": rc, "over": sec > lim * 1.5, "has_S": S is not None, "best": S[1] if S else None,
              "levels": [l.split()[1] for l in txt.split("\n") if l.startswith("B ")] if key == "time pool iso" else None}
res["runs"] = D
json.dump(res, open(OUT, "w"), ensure_ascii=False)
