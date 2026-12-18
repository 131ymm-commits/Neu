"""SCHOOL р4: правило застоя «0,01 · n / 450» и то, как сводку зовут.
(а) Шаблон: n = wc -l "$OUT/log.jsonl", сводка сверяет --days со строками того же файла — сверка не может провалиться. Пример — смешанный
    журнал (3 строки прошлого прогона + 450 новых, как в повторе до патча р3 № 5): --days 453 проходит сверку; дни конца и начала
    (b.day − a.day = 450) расходятся с n, но их сводка не сверяет.
(б) Пересчёт _v2 (gha_par/school_d03_v2.sh, стр. 14) зовёт сводку без --days: порог — 0,01 при любой длине дня. Короткий день (300 дней)
    с ростом 0,008: с --days 300 — не застой (порог 0,00667), без --days — застой. Цепочка берёт _v2 первой (make_day.py, want).
(в) stall_prev — булево поле вчерашней сводки, посчитанное её правилом и её n; сегодняшнее правило его не пересчитывает.
Заглушки настоящей формы мер (school_read.groups), NOAH_SUBJ=1. Запуск: python3 stall_days_check.py <src дерева предмета> <папка>"""
import json, os, subprocess, sys
SRC, W = sys.argv[1], sys.argv[2]; os.makedirs(W, exist_ok=True)
code = r"""
import copy, json, os, sys
sys.path.insert(0, sys.argv[1] + "/kid"); import school_read as SR
F = SR.K.F; W = sys.argv[2]
def per(v):
    c = SR.SUBJ_CODES[1]   # задача c[3] стоит на 0,05 над угадыванием (как задача 32 дня 3): освоения нет, рост среднего — 5/6 роста остальных
    return [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": (.1 + (.05 if f == c[3] else v)) if f in c else .6, "guess47": .1, "guess47_len": .1, "acc10": .9, "guess10": .3} for f in range(F)]
def meas(v, day):
    p = per(v); g = SR.groups(p, F - 1); return {"day": day, "stage": F - 1, "H": 210, "subj": 1, "grows": {}, "sd": None, "kid": {"per": p, "groups": g}, "twin": {"per": p, "groups": g}}
rec = lambda d: {"day": d, "stage": F - 1, "kid": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                 "twin": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
SR.sets = lambda seed=16122026: None; res = {}
# (а) смешанный журнал: 3 строки прошлого прогона (дни 7415–7417) + 450 строк этого (7415–7864); начало 7414, конец 7864
MS = {"A": meas(.30, 7414), "B": meas(.305, 7864)}; SR.measure = lambda path, S: copy.deepcopy(MS[path])
lg = os.path.join(W, "mixed.jsonl"); open(lg, "w").write("".join(json.dumps(rec(d)) + "\n" for d in list(range(7415, 7418)) + list(range(7415, 7865))))
n = sum(1 for _ in open(lg))   # так считает шаблон: wc -l
try:
    o = SR.summary("A", "B", lg, life_days=n); res["a_mixed"] = {"n_wc": n, "assert": "прошла", "end_minus_start": MS["B"]["day"] - MS["A"]["day"],
                                                                 "thr": o["switch"]["stall_threshold"], "days_in_log_unique": len({json.loads(x)["day"] for x in open(lg)})}
except AssertionError as e: res["a_mixed"] = {"assert": "отказ", "e": str(e)[:200]}
# (б) короткий день 300 дней (7415–7714), рост среднего 5/6 · 0,0096 = 0,008: с --days и без
MS.update({"A2": meas(.30, 7414), "B2": meas(.3096, 7714)}); lg2 = os.path.join(W, "short.jsonl")
open(lg2, "w").write("".join(json.dumps(rec(d)) + "\n" for d in range(7415, 7715)))
w = SR.summary("A2", "B2", lg2, life_days=300)["switch"]; wo = SR.summary("A2", "B2", lg2)["switch"]
res["b_short"] = {"with_days": {"thr": w["stall_threshold"], "stall_today": w["stall_today"]}, "without_days": {"thr": wo["stall_threshold"], "stall_today": wo["stall_today"]}}
# (в) stall_prev — булево вчерашней сводки: вчера короткий день без --days (застой по 0,01), сегодня полный день с застоем -> смена
# сегодня полный день, рост 5/6 · 0,006 = 0,005 — застой
MS.update({"A3": meas(.3096, 7714), "B3": meas(.3156, 8164)}); lg3 = os.path.join(W, "full.jsonl")
open(lg3, "w").write("".join(json.dumps(rec(d)) + "\n" for d in range(7715, 8165)))
prev_wo = {"switch": wo, "end": MS["B2"], "start": MS["A2"]}; prev_w = {"switch": w, "end": MS["B2"], "start": MS["A2"]}
s_wo = SR.summary("A3", "B3", lg3, prev=prev_wo, life_days=450)["switch"]; s_w = SR.summary("A3", "B3", lg3, prev=prev_w, life_days=450)["switch"]
res["c_chain"] = {"yesterday_without_days": {"stall_prev": s_wo["stall_prev"], "switch": s_wo["switch"]}, "yesterday_with_days": {"stall_prev": s_w["stall_prev"], "switch": s_w["switch"]}}
print(json.dumps(res, ensure_ascii=False))
"""
env = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
env.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", NOAH_SUBJ="1", PYTHONDONTWRITEBYTECODE="1")
p = subprocess.run([sys.executable, "-c", code, SRC, W], env=env, capture_output=True, text=True)
print(p.stdout.strip() if p.returncode == 0 else p.stderr[-800:])
v2 = open(os.path.join(SRC, "gha_par/school_d03_v2.sh"), encoding="utf-8").read()
md = open(os.path.join(SRC, "docs/school/jobs/make_day.py"), encoding="utf-8").read()
print(json.dumps({"v2_job_summary_call_has_days": "--days" in [l for l in v2.splitlines() if "school_read.py" in l][0],
                  "chain_prefers_v2": 'want = v2 if os.path.exists(v2) else f"{p}/summary.json"' in md}, ensure_ascii=False))
