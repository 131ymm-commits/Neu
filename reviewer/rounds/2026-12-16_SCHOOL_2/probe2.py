"""SCHOOL р2: дифференциальный зонд мутантов school_read.py на настоящих мозгах и журналах (а не на заглушках).
Ответы сетей на наборах сводки (зерно 16122026) считаются один раз и кладутся в кэш; мутант исполняет свой school_read.py
(загрузка из временного файла), а K.load и sets подменены кэшем — так зонд мутанта идёт доли секунды. Сравнивается json сводки
и печать (show) с неизменённым кодом. Сценарии:
  d1   — день 1 как пересчёт v2: начало kid6, конец school_d01, опора = начало, без --prev (NOAH_SUBJ=1);
  d2   — день 2 как был: начало school_d01, конец school_d02, опора kid6, --prev school_d01_v2 (NOAH_SUBJ=1);
  d2p  — день 2, но вчера застой того же предмета (prev с stall_today = True) — смена по застою возможна;
  s2   — «после смены предмета»: NOAH_SUBJ=2, начало school_d01, конец school_d02, опора kid6 — Г4п по предмету 1;
  s2s  — NOAH_SUBJ=2, опора = конец дня 2 (мозг, знающий предмет 1) — Г4п не пуст;
  s2p  — NOAH_SUBJ=2, вчерашняя сводка — предмет 1 с застоем (смена не должна сработать от чужого предмета).
python3 probe2.py <NOAH_SUBJ> <сценарии через запятую> <id мутантов…|all>   (окружение дня KID_*; пишет probe2_<subj>.jsonl)"""
import gzip, importlib.util, io, json, os, shutil, sys, tempfile, contextlib
import numpy as np
ROOT = "/home/user/Neu"; KID = os.path.join(ROOT, "kid"); HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KID); sys.path.insert(0, HERE)
import noah, subjects  # noqa: E402  (NOAH_SUBJ — из окружения)
K = noah.K
from mutants2 import M  # noqa: E402
SUBJ = noah.SUBJ
BASE_SR = open(os.path.join(KID, "school_read.py")).read()
TMP = tempfile.mkdtemp(prefix="probe2_", dir=os.environ.get("PROBE_TMP"))
ST = {"kid6": os.path.join(ROOT, "gha_out/kid6_grow/state"), "d01": os.path.join(ROOT, "gha_out/school_d01/state"), "d02": os.path.join(ROOT, "gha_out/school_d02/state")}
LOG = {}
for d in ("school_d01", "school_d02"):
    p = os.path.join(TMP, d + ".jsonl"); open(p, "w").write(gzip.open(os.path.join(ROOT, f"gha_out/{d}/log.jsonl.gz"), "rt").read()); LOG[d] = p
PREV_V2 = os.path.join(ROOT, "gha_out/school_d01_v2/summary.json")
pv = json.load(open(PREV_V2)); pv["switch"]["stall_today"] = True; PREV_STALL = os.path.join(TMP, "prev_stall.json"); json.dump(pv, open(PREV_STALL, "w"))


def load_mod(src, name):
    f = os.path.join(TMP, name + ".py"); open(f, "w").write(src)
    spec = importlib.util.spec_from_file_location(name, f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


base = load_mod(BASE_SR, "sr_base")
S = base.sets()
REAL_LOAD = K.load
CACHE, METAH = {}, {}
for key, path in ST.items():
    nets, meta = REAL_LOAD(path); METAH[path] = (int(K.H), meta)
    for who in ("kid", "twin"):
        for s17, s47, (X10, Y10) in S:
            for X, _ in list(s17) + list(s47) + [(X10, Y10)]:
                CACHE[(path, who, id(X))] = nets[who].fwd(X)[1]


class Cached:
    def __init__(s, path, who): s.path, s.who = path, who
    def fwd(s, X): return None, CACHE[(s.path, s.who, id(X))]


def cached_load(path):
    H, meta = METAH[path]; K._setH(H); return {"kid": Cached(path, "kid"), "twin": Cached(path, "twin")}, json.loads(json.dumps(meta))


K.load = cached_load
SCEN = {"d1": (ST["kid6"], ST["d01"], LOG["school_d01"], ST["kid6"], None), "d2": (ST["d01"], ST["d02"], LOG["school_d02"], ST["kid6"], PREV_V2),
        "d2p": (ST["d01"], ST["d02"], LOG["school_d02"], ST["kid6"], PREV_STALL), "s2": (ST["d01"], ST["d02"], LOG["school_d02"], ST["kid6"], PREV_V2),
        "s2s": (ST["d01"], ST["d02"], LOG["school_d02"], ST["d02"], PREV_V2), "s2p": (ST["d01"], ST["d02"], LOG["school_d02"], ST["kid6"], PREV_STALL)}


def run(mod, scen):
    start, end, logp, ref, prev = SCEN[scen]
    mod.sets = lambda seed=16122026: S
    o = mod.summary(start, end, logp, ref=ref, prev=json.load(open(prev)) if prev else None)
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): mod.show(o)
        txt = buf.getvalue()
    except Exception as e: txt = f"ПАДЕНИЕ show: {e!r}"
    return json.loads(json.dumps(o)), txt


def diff(a, b, path="", out=None, lim=6):
    out = [] if out is None else out
    if len(out) >= lim: return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)): diff(a.get(k), b.get(k), f"{path}/{k}", out, lim)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)): diff(x, y, f"{path}[{i}]", out, lim)
    elif a != b: out.append(f"{path}: {str(b)[:60]} → {str(a)[:60]}")
    return out


if __name__ == "__main__":
    scen = sys.argv[2].split(","); ids = sys.argv[3:]
    muts = [m for m in M if m[1] == "kid/school_read.py" and (ids == ["all"] or m[0] in ids)]
    ref = {s: run(base, s) for s in scen}
    outp = os.path.join(HERE, f"probe2_subj{SUBJ}.jsonl")
    for m in muts:
        assert BASE_SR.count(m[2]) == 1, m[0]
        rec = {"id": m[0], "note": m[4], "subj": SUBJ}
        try:
            mod = load_mod(BASE_SR.replace(m[2], m[3]), "sr_" + m[0])
        except Exception as e:
            rec["import_error"] = repr(e)[:200]; open(outp, "a").write(json.dumps(rec, ensure_ascii=False) + "\n"); print(json.dumps(rec, ensure_ascii=False)); continue
        for s in scen:
            try:
                o, txt = run(mod, s); d = diff(o, ref[s][0]); rec[s] = {"json_diff": d, "text_diff": txt != ref[s][1]}
            except Exception as e:
                rec[s] = {"error": repr(e)[:200]}
        rec["changes"] = any(("error" in rec[s]) or rec[s]["json_diff"] or rec[s]["text_diff"] for s in scen)
        open(outp, "a").write(json.dumps(rec, ensure_ascii=False) + "\n"); print(json.dumps(rec, ensure_ascii=False), flush=True)
    shutil.rmtree(TMP, ignore_errors=True)
