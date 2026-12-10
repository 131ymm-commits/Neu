#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: план прогонов из файла настроек.

Запуск: python3 make_plan.py <config.json> <plan.json>
Настройки: {"stage": имя, "common": {pairs, episodes, generations, eval_every, omega},
            "seeds": [первый, сколько],
            "conditions": [{"cond": имя условия, "arm", "act", "transform", "lam",
                            "grid": {"sigma": [...], "alpha": [...]}  или  "hp": [{"tag", "sigma", "alpha"}, ...],
                            "extra": {...} (необязательно: sig_init, smg_floor), "seeds": [первый, сколько] (необязательно)}]}
План детерминирован: одинаковые настройки дают одинаковый файл (порядок: условие, набор настроек, сид).
Номер прогона: "<условие>|<метка настроек>|<сид>".
"""
import json
import sys


def tag_of(sigma, alpha):
    return "s%g_a%g" % (sigma, alpha)


def build(cfg):
    runs = []
    seen = set()
    for c in cfg["conditions"]:
        first, count = c.get("seeds", cfg["seeds"])
        if "grid" in c:
            hps = [{"tag": tag_of(s, a), "sigma": s, "alpha": a} for s in c["grid"]["sigma"] for a in c["grid"]["alpha"]]
        else:
            hps = c["hp"]
        for hp in hps:
            for seed in range(int(first), int(first) + int(count)):
                rc = dict(cfg["common"])
                rc.update({"arm": c["arm"], "act": c["act"], "transform": c["transform"], "lam": float(c.get("lam", 1.0)),
                           "sigma": float(hp["sigma"]), "alpha": float(hp["alpha"])})
                rc.update(c.get("extra", {}))
                rid = "%s|%s|%d" % (c["cond"], hp["tag"], seed)
                if rid in seen:
                    raise ValueError("повтор номера прогона: " + rid)
                seen.add(rid)
                runs.append({"id": rid, "cond": c["cond"], "hp": hp["tag"], "seed": seed, "cfg": rc})
    return {"stage": cfg["stage"], "runs": runs}


def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    plan = build(cfg)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    conds = {}
    for r in plan["runs"]:
        conds[r["cond"]] = conds.get(r["cond"], 0) + 1
    print("этап %s: прогонов %d, условий %d" % (plan["stage"], len(plan["runs"]), len(conds)))
    for k, v in conds.items():
        print("  %-28s %d" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main())
