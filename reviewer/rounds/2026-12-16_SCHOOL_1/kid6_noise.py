"""Разброс мер ворот от дня к дню у kid6 на последнем уроке (дни 4846–5640, урок 28), по журналу gha_out/kid6_grow/log.jsonl
(проверка учителя: 1–7 цифр по 100 на длину, 10 цифр по 300). Сколько раз «потеря > 0,02» случилась бы между соседними днями и между
днями через 1, 10, 100 дней — без смены метода, только от хода жизни."""
import json, numpy as np
L = [json.loads(x) for x in open("/home/user/Neu/gha_out/kid6_grow/log.jsonl")]; L = [r for r in L if r["stage"] == 28]
old10 = np.array([np.mean([r["kid"]["per"][f]["ood"] for f in range(24)]) for r in L])
mm17 = np.array([np.mean([r["kid"]["per"][f]["acc"] for f in range(24, 29)]) for r in L])
self_all = np.array([r["kid"]["self_deception"] for r in L])
out = {"days": len(L), "first_day": L[0]["day"], "last_day": L[-1]["day"]}
for name, x in (("old24_ood10", old10), ("mm_acc17", mm17)):
    d = {"mean": round(float(x.mean()), 4), "sd": round(float(x.std()), 4)}
    for lag in (1, 10, 100):
        dx = x[lag:] - x[:-lag]; d[f"lag{lag}_sd"] = round(float(dx.std()), 4); d[f"lag{lag}_share_drop_gt_0.02"] = round(float((dx < -0.02).mean()), 4)
    out[name] = d
out["self_deception_open29"] = {"mean": round(float(self_all.mean()), 4), "min": round(float(self_all.min()), 4), "max": round(float(self_all.max()), 4),
                                 "share_gt_0.01": round(float((self_all > 0.01).mean()), 4)}
print(json.dumps(out, ensure_ascii=False))
