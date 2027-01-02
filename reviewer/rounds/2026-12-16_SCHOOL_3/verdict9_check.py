"""SCHOOL р3: сверка чисел вердикта автора на р2 № 9 по журналу дня 2 (проверка учителя, 493 дня): a mod 11 (код 12) на длинах 1–7 и на 10 цифрах;
задачи предмета 1 (29–34) на длинах 1–7 — ст. откл. по дням. И чем мера смены отличается: она на длинах 4–7 и над угадыванием по длинам."""
import gzip, json, numpy as np
L = [json.loads(x) for x in gzip.open("/home/user/Neu/gha_out/school_d02/log.jsonl.gz", "rt")]
out = {"days": [L[0]["day"], L[-1]["day"], len(L)]}
s = lambda f, k: np.array([r["kid"]["per"][f][k] for r in L])
for f in [12] + list(range(29, 35)):
    a, o = s(f, "acc"), s(f, "ood")
    out[str(f)] = {"acc17_mean": round(float(a.mean()), 4), "acc17_sd": round(float(a.std(ddof=1)), 4), "acc17_min": round(float(a.min()), 4), "acc17_max": round(float(a.max()), 4),
                   "ood10_sd": round(float(o.std(ddof=1)), 4), "acc17_sd_of_daily_diff/√2": round(float(np.diff(a).std(ddof=1) / np.sqrt(2)), 4)}
json.dump(out, open("verdict9_check.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
