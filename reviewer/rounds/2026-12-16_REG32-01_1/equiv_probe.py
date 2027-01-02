"""REG32-01 р1, проверяющий: зонд эквивалентности живых после моего патча мутантов G19 и G94 (бит в бит с исходным кодом).
G19 — pad без проверки THINK: при THINK = 0 конкатенация с пустым Z; G94 — net.tgt не сбрасывается после шага.
Сравниваю json жизней (H 12, 40 шагов) исходного кода и мутанта: reg, regshuf, regb, think, thinkpre; think и thinkpre ещё при THINK = 0."""
import importlib.util, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE); from mutants_r1 import M
MUT = {x["id"]: x for x in M}


def load(tag, mut):
    d = os.path.join(HERE, "_tmp", f"eq_{tag}"); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for f in ("reg32.py", "kid2.py", "gru.py", "subjects.py"): shutil.copy(os.path.join(REPO, "kid", f), d)
    if mut:
        p = os.path.join(d, "reg32.py"); s = open(p).read(); assert s.count(mut["old"]) == 1; open(p, "w").write(s.replace(mut["old"], mut["new"]))
    for k in ("reg32", "kid2", "gru", "subjects"): sys.modules.pop(k, None)
    sys.path.insert(0, d); spec = importlib.util.spec_from_file_location("reg32", os.path.join(d, "reg32.py")); m = importlib.util.module_from_spec(spec)
    sys.modules["reg32"] = m; spec.loader.exec_module(m); sys.path.remove(d); return m, d


def lives(m, think):
    m.THINK = think; out = tempfile.mkdtemp(dir=os.path.join(HERE, "_tmp")); R = {}
    for arm in ("reg", "regshuf", "regb", "think", "thinkpre"):
        r = m.run((arm, 3, 40, .3, 12, out)); r.pop("seconds"); R[arm] = json.dumps(r, sort_keys=True)
    shutil.rmtree(out); return R


res = {}
o, _ = load("orig", None); base1, base0 = lives(o, 1), lives(o, 0)
for mid in ("G19", "G94"):
    m, _ = load(mid, MUT[mid]); r1, r0 = lives(m, 1), lives(m, 0)
    res[mid] = {"THINK=1 бит в бит": all(r1[a] == base1[a] for a in base1), "THINK=0 бит в бит": all(r0[a] == base0[a] for a in base0)}
    print(mid, MUT[mid]["note"], res[mid])
json.dump(res, open(os.path.join(HERE, "equiv_probe.json"), "w"), ensure_ascii=False, indent=1)
