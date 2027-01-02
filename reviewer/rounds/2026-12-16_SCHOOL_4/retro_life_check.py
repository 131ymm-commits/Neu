"""SCHOOL р4: снятие награды в жизни (noah.run из коммита предмета), KID_DAY 64, с состояния конца дня 3.
A — день при NOAH_SUBJ=1 дважды с одной копии (повтор дня): бит в бит; затем день B с конца A (день без перехода): новых снятий нет.
C — день при NOAH_SUBJ=2, NOAH_GROWS=29:30,35:30, NOAH_FINAL=subject (так пойдёт день 5, если после дня 4 предмет сменится):
    снятие есть, переход 34 → 35 записан рычагом 0,4 без награды, рост на 35.
Запуск: python3 retro_life_check.py <src дерева предмета> <рабочая папка>"""
import json, os, shutil, subprocess, sys
import numpy as np
SRC, W = sys.argv[1], sys.argv[2]; os.makedirs(W, exist_ok=True)
env0 = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
env0.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", KID_DAY="64",
            OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
D3 = os.path.join(SRC, "gha_out/school_d03/state")
def life(tag, src, extra, days=1):
    st = os.path.join(W, tag); out = st + "_out"; shutil.rmtree(st, ignore_errors=True); shutil.rmtree(out, ignore_errors=True); os.makedirs(st)
    for f in ("state.npz", "meta.json"): shutil.copy(os.path.join(src, f), st)
    r = subprocess.run([sys.executable, "noah.py", str(days), out, st, "900"], cwd=os.path.join(SRC, "kid"), env=dict(env0, **extra), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-600:]
    return st, out, r.stdout
S1 = {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30", "NOAH_FINAL": "subject"}
a1, a1o, p1 = life("A1", D3, S1); a2, a2o, _ = life("A2", D3, S1)
z1, z2 = np.load(os.path.join(a1, "state.npz")), np.load(os.path.join(a2, "state.npz"))
rep = {"weights": all(np.array_equal(z1[k], z2[k]) for k in z1.files), "meta": json.load(open(os.path.join(a1, "meta.json"))) == json.load(open(os.path.join(a2, "meta.json"))),
       "log": open(os.path.join(a1o, "log.jsonl")).read() == open(os.path.join(a2o, "log.jsonl")).read()}
TA = json.load(open(os.path.join(a1, "meta.json")))["teacher"]
b, bo, pb = life("B", a1, S1); TB = json.load(open(os.path.join(b, "meta.json")))["teacher"]
S2 = {"NOAH_SUBJ": "2", "NOAH_GROWS": "29:30,35:30", "NOAH_FINAL": "subject"}
c, co, pc = life("C", D3, S2); mc = json.load(open(os.path.join(c, "meta.json"))); TC = mc["teacher"]
out = {"repeat_bitwise": rep,
       "A": {"n": TA["n"], "cur_arm": TA["arms"][TA["cur"]], "retro": len(TA.get("retro", [])), "printed": [l for l in p1.splitlines() if "SCHOOL р3 № 1" in l]},
       "B_day_after": {"n": TB["n"], "cur_arm": TB["arms"][TB["cur"]], "retro": len(TB.get("retro", [])), "printed": [l for l in pb.splitlines() if "SCHOOL р3 № 1" in l]},
       "C_subj2": {"n": TC["n"], "cur_arm": TC["arms"][TC["cur"]], "retro": len(TC.get("retro", [])), "last_hist": TC["hist"][-1], "stage": mc["stage"],
                   "grows": mc.get("grows"), "H": mc.get("H")}}
print(json.dumps(out, ensure_ascii=False, indent=1))
shutil.rmtree(W, ignore_errors=True)
