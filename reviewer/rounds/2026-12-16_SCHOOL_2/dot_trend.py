"""SCHOOL р2, вопрос (б) автора: «строка на столбец» (код 24, Σ aₜ·bₜ mod 10) на длинах 4–7 растёт без уроков матриц.
Ряд по журналам (проверка учителя: длины 1–7 — acc, 10 цифр — ood) у kid6 на ступени 28 и в учебные дни 1–2;
доля задачи 24 в дневных примерах по устройству kid2.run: (1 − pnew)·err₂₄/Σerr, err — по проверке учителя начала суток
(= запись прошлых суток: между ними обучения нет; в дни роста — не так, такие сутки пропущены), pnew — рука учителя.
Запуск из корня; пишет dot_trend.json рядом."""
import gzip, json, os
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
D = os.path.dirname(os.path.abspath(__file__))
k6 = [json.loads(x) for x in open(os.path.join(ROOT, "gha_out/kid6_grow/log.jsonl"))]
l1 = [json.loads(x) for x in gzip.open(os.path.join(ROOT, "gha_out/school_d01/log.jsonl.gz"), "rt")]
l2 = [json.loads(x) for x in gzip.open(os.path.join(ROOT, "gha_out/school_d02/log.jsonl.gz"), "rt")]
allr = [r for r in k6 if r["stage"] >= 24] + l1 + l2
arm = None; out = {"series": []}
# рука учителя: после каждого открытия — next_arm; до первого открытия в окне — из истории kid6 (ступень 28 шла с рукой cur после открытия 28)
m6 = json.load(open(os.path.join(ROOT, "gha_out/kid6_grow/state/meta.json")))
arm = m6["teacher"]["arms"][m6["teacher"]["cur"]]  # рука на ступени 28 у kid6 (cur не менялся до дня 5640)
arms = {}
cur_arm = None
for r in allr:
    if r["stage"] == 28 and r["day"] <= 5640: arms[r["day"]] = arm
for r in l1 + l2:
    pass
# в учебные дни: рука меняется при открытии (rec["teacher"]["next_arm"]) и действует со следующих суток
a = arm
for r in l1 + l2:
    arms[r["day"]] = a
    if "teacher" in r: a = r["teacher"]["next_arm"]
prev = None
for r in allr:
    d = r["day"]; st = r["stage"]
    if prev is not None and d in arms and "grow_more" not in prev and "grow" not in prev and prev["day"] == d - 1:
        e = np.array([1 - prev["kid"]["per"][f]["acc"] + prev["kid"]["per"][f]["self"] + .02 for f in range(st + 1)])
        share24 = (1 - arms[d]) * e[24] / e.sum()
    else:
        share24 = None
    out["series"].append({"day": d, "stage": st, "acc24": r["kid"]["per"][24]["acc"], "ood24": r["kid"]["per"][24]["ood"], "share24": share24,
                          "arm": arms.get(d)})
    prev = r
S = out["series"]
def seg(lo, hi):
    xs = [s for s in S if lo <= s["day"] <= hi]
    sh = [s["share24"] for s in xs if s["share24"] is not None]
    return {"days": [xs[0]["day"], xs[-1]["day"], len(xs)], "acc24_first50": float(np.mean([s["acc24"] for s in xs[:50]])), "acc24_last50": float(np.mean([s["acc24"] for s in xs[-50:]])),
            "ood24_first50": float(np.mean([s["ood24"] for s in xs[:50]])), "ood24_last50": float(np.mean([s["ood24"] for s in xs[-50:]])),
            "share24_mean": float(np.mean(sh)) if sh else None, "slope_acc24_per_100d": float(np.polyfit([s["day"] for s in xs], [s["acc24"] for s in xs], 1)[0] * 100)}
out["kid6_stage28"] = seg(4846, 5640); out["kid6_stage28_last300"] = seg(5341, 5640)
out["school_d1"] = seg(5641, 6289); out["school_d2"] = seg(6290, 6782)
out.pop("series")
json.dump(out, open(os.path.join(D, "dot_trend.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
