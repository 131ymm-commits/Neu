"""SCHOOL р4: без NOAH_SUBJ noah.py = kid2.py бит в бит — и на состоянии, где снятие сработало бы (kid6 + подложенный переход
ступени 28, 796 дней, награда 1/796 рычагу 0,4, как в H2). Один день, KID_DAY 64; состояние, meta и журнал сравниваются целиком.
Запуск: python3 kid2_equal_check.py <src дерева предмета> <рабочая папка>"""
import json, os, shutil, subprocess, sys
import numpy as np
SRC, W = sys.argv[1], sys.argv[2]; os.makedirs(W, exist_ok=True)
env = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
env.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", KID_DAY="64",
           OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
def life(prog, tag):
    st = os.path.join(W, tag); out = st + "_out"; shutil.rmtree(st, ignore_errors=True); shutil.rmtree(out, ignore_errors=True); os.makedirs(st)
    shutil.copy(os.path.join(SRC, "gha_out/kid6_grow/state/state.npz"), st)
    m = json.load(open(os.path.join(SRC, "gha_out/kid6_grow/state/meta.json"))); T = m["teacher"]
    T["hist"].append({"stage": 28, "arm": .4, "days": 796}); T["n"][0] += 1; T["r"][0] += 1 / 796
    json.dump(m, open(os.path.join(st, "meta.json"), "w"))
    r = subprocess.run([sys.executable, prog, "1", out, st, "600"], cwd=os.path.join(SRC, "kid"), env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-500:]
    return st, out
a, ao = life("kid2.py", "k2"); b, bo = life("noah.py", "noah")
z1, z2 = np.load(os.path.join(a, "state.npz")), np.load(os.path.join(b, "state.npz"))
w = sorted(z1.files) == sorted(z2.files) and all(np.array_equal(z1[k], z2[k]) for k in z1.files)
m1, m2 = json.load(open(os.path.join(a, "meta.json"))), json.load(open(os.path.join(b, "meta.json")))
l1, l2 = open(os.path.join(ao, "log.jsonl")).read(), open(os.path.join(bo, "log.jsonl")).read()
h = [x for x in m2["teacher"]["hist"] if x["stage"] == 28]
print(json.dumps({"weights_equal": w, "meta_equal": m1 == m2, "log_equal": l1 == l2, "noah_record_28": h, "retro_in_noah_meta": "retro" in m2["teacher"],
                  "n": [m1["teacher"]["n"], m2["teacher"]["n"]]}, ensure_ascii=False))
shutil.rmtree(W, ignore_errors=True)
