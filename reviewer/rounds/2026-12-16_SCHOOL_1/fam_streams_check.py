"""Расширение FAM не меняет проверку учителя и потоки первых 29 задач: make_tests при F 29 и F 35 — те же числа и ответы у задач 0–28
(X сравнивается по столбцам цифр и кодов 0–28), поток дня (выбор задач и пачки) на ступени 28 — тот же. Только numpy, без обучения."""
import json, os, subprocess, sys
code = r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import noah; K = noah.K
T = K.make_tests(); r = np.random.default_rng(1000 + 5641); st = 28
err = np.ones(st + 1); fk = [st if r.random() < .4 else int(r.choice(st + 1, p=err / err.sum())) for _ in range(K.B)]; X, Y = K.batch(r, fk)
out = {"F": K.F, "tests": [[x[1].tolist() for x in ins] + [o[1].tolist()] for ins, o in T[:29]],
       "testsX": [float(sum(np.abs(x[0][:, :, :49]).sum() for x in ins)) for ins, _ in T[:29]], "fk": fk, "Y": Y.tolist(), "X49": float(np.abs(X[:, :, :49]).sum()), "Xrest": float(np.abs(X[:, :, 49:]).sum())}
print(json.dumps(out))
"""
env = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
env.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", PYTHONDONTWRITEBYTECODE="1")
a = json.loads(subprocess.run([sys.executable, "-c", code, sys.argv[1]], env=env, capture_output=True, text=True, check=True).stdout)
b = json.loads(subprocess.run([sys.executable, "-c", code, sys.argv[1]], env=dict(env, NOAH_SUBJ="1", NOAH_GROWS="29:30"), capture_output=True, text=True, check=True).stdout)
print(json.dumps({"F": [a["F"], b["F"]], "tests_same_Y": a["tests"] == b["tests"], "tests_same_X49": a["testsX"] == b["testsX"],
                  "day_stream_same": a["fk"] == b["fk"] and a["Y"] == b["Y"] and a["X49"] == b["X49"], "new_cols_zero": b["Xrest"] == 0.0}))
