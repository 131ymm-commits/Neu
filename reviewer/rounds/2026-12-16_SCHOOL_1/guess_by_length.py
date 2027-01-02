"""Угадывание Г4: доля самого частого ответа по всему набору 4–7 (как school_read.major) против доли самого частого ответа
на каждой длине (сеть знает длину: число шагов). Наборы — school_read.sets() (зерно 16122026), только ответы Y, без сети.
Довод одной строкой: Σ_L max_c n_L(c) ≥ Σ_L n_L(c*) = n(c*), поэтому «по длине» ≥ «по набору» всегда.
Запуск: NOAH_SUBJ=4 KID_* как в задании дня; python3 guess_by_length.py <папка kid>"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR, subjects
S = SR.sets(); out = {}
for f in range(29, SR.K.F):
    s47 = S[f][1]; ys = [Y for _, Y in s47]
    pooled = SR.major(ys); per_len = float(np.mean([np.bincount(Y, minlength=10).max() / len(Y) for Y in ys]))
    s10 = S[f][2][1]; out[f] = {"name": SR.K.FAM[f][0], "guess47_pooled": round(pooled, 4), "guess47_by_length": round(per_len, 4),
                               "gap": round(per_len - pooled, 4), "guess10": round(float(np.bincount(s10, minlength=10).max() / len(s10)), 4)}
subj = {k: [f for f in SR.SUBJ_CODES[k]] for k in SR.SUBJ_CODES}
res = {"per_task": out, "by_subject": {k: {"mean_gap": round(float(np.mean([out[f]["gap"] for f in fs])), 4),
                                            "mean_pooled": round(float(np.mean([out[f]["guess47_pooled"] for f in fs])), 4),
                                            "mean_by_length": round(float(np.mean([out[f]["guess47_by_length"] for f in fs])), 4)} for k, fs in subj.items()}}
print(json.dumps(res, ensure_ascii=False, indent=1))
