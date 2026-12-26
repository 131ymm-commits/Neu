#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: настройки повторного пилота А по правилу «пол и потолок» (RULES_BEFORE_DATA.md, §5 и поправка 3).

Запуск: python3 make_config_repeat.py <config первого пилота А> <этап> <поколений> <первый сид> <config.json>
Условия и сетки (sigma, alpha) берутся из первого пилота А без изменений; меняются только число поколений, сиды и имя
этапа. Число сидов и остальной бюджет (пары, эпизоды, частота записи правды, omega) — прежние.
"""
import json
import sys


def main():
    base = json.load(open(sys.argv[1], encoding="utf-8"))
    stage, gens, first, out = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    if any("grid" not in c for c in base["conditions"]):
        raise ValueError("в исходных настройках есть условие без сетки: это не первый пилот А")
    common = dict(base["common"])
    old_gens = common["generations"]
    if gens not in (old_gens // 2, old_gens * 2, old_gens // 4, old_gens * 4):
        raise ValueError("правило меняет число поколений вдвое за срабатывание (не больше двух): %d -> %d" % (old_gens, gens))
    if gens % common["eval_every"] != 0:
        raise ValueError("число поколений не кратно частоте записи правды")
    common["generations"] = gens
    cfg = {"stage": stage, "common": common, "seeds": [first, base["seeds"][1]], "conditions": base["conditions"],
           "note": "Повторный пилот А по правилу «пол и потолок»: поколений %d вместо %d, сиды с %d; условия и сетки — "
                   "из %s без изменений (make_config_repeat.py)." % (gens, old_gens, first, sys.argv[1])}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    cells = sum(len(c["grid"]["sigma"]) * len(c["grid"]["alpha"]) for c in cfg["conditions"])
    print("этап %s: условий %d, клеток %d, сидов %d, прогонов %d, поколений %d" % (
        stage, len(cfg["conditions"]), cells, cfg["seeds"][1], cells * cfg["seeds"][1], gens))
    return 0


if __name__ == "__main__":
    sys.exit(main())
