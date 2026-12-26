#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: числа пилотов Б и расчёта мощности, на которые ссылается отчёт, — из json раннеров в один файл.

Запуск (из корня репозитория): python3 experiments/2026-12-07_ORBIT-01/make_pilot_numbers.py
Пишет experiments/2026-12-07_ORBIT-01/pilot_numbers.json. Сам ничего не считает: переносит числа и называет источник.
Зачем: генератор отчёта (make_report.py) и его проверка на заглушках работают без папки gha_out пилотов;
числа отчёта при этом должны браться из json, а не из текста PREREG.
"""
import json
import os

H = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(H))
PILOTS = [("pilotB", "config_pilotB.json"), ("pilotB_g500", "config_pilotB_g500.json"), ("pilotB_g250", "config_pilotB_g250.json")]
POINTS = [("1/16", "iso_l0.0625"), ("1/4", "iso_l0.25"), ("1/2", "iso_l0.5"), ("1", "iso_l1"), ("2", "iso_l2"), ("4", "iso_l4"), ("16", "iso_l16")]
DIAG_POINTS = [("1/16", "diag_l0.0625"), ("1/4", "diag_l0.25"), ("1", "diag_l1"), ("4", "diag_l4"), ("16", "diag_l16")]


def J(*p):
    return json.load(open(os.path.join(*p), encoding="utf-8"))


out = {"note": "ORBIT-01: числа пилотов Б (по 40 сидов вне теста) и расчёта мощности для отчёта; пишет make_pilot_numbers.py из json раннеров",
       "pilots": [], "power": {}}
for name, cfg_name in PILOTS:
    d = os.path.join(ROOT, "gha_out", "orbit01_%s_an" % name)
    p, cfg = J(d, "pilotB.json"), J(H, cfg_name)
    row = {"stage": name, "source": "gha_out/orbit01_%s_an/pilotB.json" % name, "generations": cfg["common"]["generations"],
           "T": p["params"]["T"], "iso": {}, "diag": {}}
    for arm, points in (("iso", POINTS), ("diag", DIAG_POINTS)):
        for pt, cond in points:
            c = p["conditions"][cond]
            row[arm][pt] = {"cond": cond, "solved": c["solved"], "n": c["n"]}
    row["perm"] = {"solved": p["conditions"]["perm"]["solved"], "n": p["conditions"]["perm"]["n"]}
    out["pilots"].append(row)
pw = J(ROOT, "gha_out", "orbit01_pilotB_g250_an", "power.json")
out["power"] = {"source": "gha_out/orbit01_pilotB_g250_an/power.json", "bases": pw["bases"], "r_list": pw["r_list"],
                "pilot_shares": pw["pilot_shares"], "n_chosen": pw["n_chosen"],
                "interaction_min_power_at_n_r0": pw["interaction_min_power_at_n_r0"]}
with open(os.path.join(H, "pilot_numbers.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("pilot_numbers.json:", "; ".join("%s — %d поколений, T = %s" % (r["stage"], r["generations"], r["T"]) for r in out["pilots"]))
