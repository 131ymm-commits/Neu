#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: искусственный вывод этапа с подложенными эффектами — только для проверки цепочки разбора.

Это выдуманные числа, не данные опыта. Исход «решено» на сиде в условии — срез скрытой величины
0,6·u(сид) + 0,8·шум; итог — около −190 у решённых и около −950 у нерешённых; у условий-тождеств записи скопированы
с базового условия. Модуль зовёт checks_analysis.py; при запуске из командной строки пишет части в папку.
"""
import hashlib
import json
import math
import os
import random
import statistics
import sys

import make_plan

G_LIST = list(range(0, 1001, 50))
ND = statistics.NormalDist()


def make_runs(cfg, shares, adapt=0.4):
    """shares: условие -> доля решённых (по умолчанию shares['*']). Возвращает (план, список записей прогонов)."""
    plan = make_plan.build(cfg)
    recs = {}
    for it in plan["runs"]:
        cond, seed, c = it["cond"], it["seed"], it["cfg"]
        rnd = random.Random("%s|%d" % (cond, seed))
        u = random.Random("сид%d" % seed).gauss(0, 1)
        p = shares.get(cond, shares["*"])
        z = 0.6 * u + 0.8 * rnd.gauss(0, 1)
        # доля ровно 1 или 0 (потолок и пол, как у базовых условий в пилоте Б): срез скрытой величины не определён
        ok = True if p >= 1.0 else False if p <= 0.0 else z < ND.inv_cdf(p)
        final = (-190 + 30 * rnd.gauss(0, 1)) if ok else (-950 + 120 * rnd.gauss(0, 1))
        ev = [round(-1250 + (final + 1250) * (1 - math.exp(-g / 250.0)) / (1 - math.exp(-4.0)), 3) for g in G_LIST]
        rho0 = 0.07 + math.log(c["lam"])
        r = {"id": it["id"], "seed": seed, "cond": cond, "hp": it["hp"], "arm": c["arm"], "act": c["act"],
             "transform": c["transform"], "lam": c["lam"], "sigma": c["sigma"], "alpha": c["alpha"], "g": G_LIST, "eval": ev,
             "train": [None] + ev[1:], "rho": [round(rho0 + (-0.35 - rho0) * 0.3 * g / 1000.0, 5) for g in G_LIST],
             "ln_norm": [1.0] * len(G_LIST), "diverged_at": None,
             "theta_sha": hashlib.sha256(it["id"].encode("utf-8")).hexdigest(), "seconds": 0.1}
        if c["arm"] == "diag":
            r["sig_ratio"] = [round(adapt * 2 * math.log(c["lam"]) * g / 1000.0 + 0.02 * rnd.gauss(0, 1) * (g > 0), 5) for g in G_LIST]
        recs[(cond, seed)] = r
    # близнецы: одинаковая запись прогона на одном сиде — один и тот же счёт (как в настоящем прогоне); копия — с первого
    first = {}
    for it in plan["runs"]:
        key = (json.dumps(it["cfg"], ensure_ascii=False, sort_keys=True), it["seed"])
        if key in first and not it["cond"].endswith("_id"):
            b = recs[first[key]]
            for f in ("eval", "train", "rho", "theta_sha", "sig_ratio"):
                if f in b:
                    recs[(it["cond"], it["seed"])][f] = b[f]
        first.setdefault(key, (it["cond"], it["seed"]))
    for (cond, seed), r in recs.items():
        if cond.endswith("_id"):
            arm = cond.split("_")[0]
            b = recs[("diag_l1" if arm == "diagcov" else arm + "_l1", seed)]
            for f in ("eval", "train", "theta_sha"):
                r[f] = b[f]
    return plan, [recs[(it["cond"], it["seed"])] for it in plan["runs"]]


def write_parts(plan, runs, out, parts, core_sha="искусственный", prefix="part"):
    plan_sha = hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    dirs = []
    for i in range(parts):
        d = os.path.join(out, "%s%02d" % (prefix, i))
        os.makedirs(d, exist_ok=True)
        part = [r for j, r in enumerate(runs) if j % parts == i]
        with open(os.path.join(d, "runs_part%dof%d.json" % (i, parts)), "w", encoding="utf-8") as f:
            json.dump({"commit": "искусственный вывод", "error": None, "versions": {"python": "-", "numpy": "-"}, "seconds": 0.0,
                       "stage": plan["stage"], "part": [i, parts], "workers": 1, "plan_sha256": plan_sha, "core_sha256": core_sha,
                       "partial": False, "runs_planned": len(part), "runs": part}, f, ensure_ascii=False)
        dirs.append(d)
    return dirs


def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    out, parts = sys.argv[2], int(sys.argv[3])
    plan, runs = make_runs(cfg, {"*": 0.7})
    write_parts(plan, runs, out, parts)
    print("искусственный этап %s: прогонов %d в %d частях" % (cfg["stage"], len(runs), parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
