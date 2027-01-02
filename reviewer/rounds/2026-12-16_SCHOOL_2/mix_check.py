"""SCHOOL р2, вопрос (а) автора: «357 из 493» — замеры учителя дня 2 (выборка kid2.make_tests) против опоры из сводки (выборка зерна 16122026).
Сверка: (1) та же оценка на одной выборке — опора kid6 по его собственной проверке учителя (последняя запись kid6_grow/log.jsonl, день 5640,
те же примеры: make_tests идёт по задачам подряд, задачи 0–28 — в начале потока); (2) сдвиг выборок на одном и том же мозге:
kid6 по сводке (16122026) против kid6 по проверке учителя; и конец дня 2 по сводке против последней записи журнала дня 2 (тот же мозг).
Запуск из корня; пишет mix_check.json рядом."""
import gzip, json, os
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
D = os.path.dirname(os.path.abspath(__file__))
d2 = json.load(open(os.path.join(ROOT, "gha_out/school_d02/summary.json")))
log2 = [json.loads(x) for x in gzip.open(os.path.join(ROOT, "gha_out/school_d02/log.jsonl.gz"), "rt")]
k6 = None
for line in open(os.path.join(ROOT, "gha_out/kid6_grow/log.jsonl")):
    r = json.loads(line)
    if r["day"] == 5640: k6 = r
assert k6 is not None and k6["stage"] == 28
OLD = list(range(24))
ref_sum = np.array([d2["ref_measure"]["kid"]["per"][f]["acc10"] for f in OLD])   # kid6, выборка сводки
ref_tch = np.array([k6["kid"]["per"][f]["ood"] for f in OLD])                     # kid6, выборка учителя (10 цифр, 300)
end_sum = np.array([d2["end"]["kid"]["per"][f]["acc10"] for f in OLD])            # конец дня 2, выборка сводки
end_tch = np.array([log2[-1]["kid"]["per"][f]["ood"] for f in OLD])               # конец дня 2, выборка учителя (тот же мозг)


def g1(day_tch, ref, refm):
    return bool(np.mean(day_tch) >= refm - .02 and np.max(ref - day_tch) <= .1)


days = [np.array([r["kid"]["per"][f]["ood"] for f in OLD]) for r in log2]
mixed = sum(g1(x, ref_sum, ref_sum.mean()) for x in days)          # способ журнала: учитель против опоры сводки
same = sum(g1(x, ref_tch, ref_tch.mean()) for x in days)           # одна выборка: учитель против kid6 по учителю
worst_mixed = [float(np.max(ref_sum - x)) for x in days]; worst_same = [float(np.max(ref_tch - x)) for x in days]
out = {
    "days": len(days),
    "pass_mixed_journal_method": int(mixed), "pass_same_sample_teacher": int(same),
    "kid6_sample_shift_per_task_sum_minus_teacher": {"mean": float((ref_sum - ref_tch).mean()), "max": float((ref_sum - ref_tch).max()),
                                                      "min": float((ref_sum - ref_tch).min()), "argmax": int(np.argmax(ref_sum - ref_tch))},
    "end_day2_sample_shift_sum_minus_teacher": {"mean": float((end_sum - end_tch).mean()), "max": float((end_sum - end_tch).max()), "min": float((end_sum - end_tch).min())},
    "end_day2_G1_by_summary": g1(end_sum, ref_sum, ref_sum.mean()), "end_day2_G1_mixed": g1(end_tch, ref_sum, ref_sum.mean()), "end_day2_G1_teacher_both": g1(end_tch, ref_tch, ref_tch.mean()),
    "worst_drop_median": {"mixed": float(np.median(worst_mixed)), "same": float(np.median(worst_same))},
    "worst_task_mixed_counts": {int(k): int(v) for k, v in zip(*np.unique([int(np.argmax(ref_sum - x)) for x in days], return_counts=True))},
    "worst_task_same_counts": {int(k): int(v) for k, v in zip(*np.unique([int(np.argmax(ref_tch - x)) for x in days], return_counts=True))},
}
json.dump(out, open(os.path.join(D, "mix_check.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
