#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: настройки этапа (пилот Б или тест) из выбранных в пилоте А настроек.

Запуск: python3 make_config.py <chosen.json> <этап> <первый сид> <число сидов> <число сидов тождеств> <config.json>
Условия этапа (одни и те же в пилоте Б и в тесте):
  iso_l<lam>   — изотропное правило с настройками, выбранными в точке lam = 1, в точках 1/16, 1/4, 1/2, 1, 2, 4, 16;
  isoR_l<lam>  — изотропное правило с настройками, выбранными заново в точках 1/4 и 4;
  diag_l<lam>  — покоординатная sigma (настройки из точки 1) в точках 1/16, 1/4, 1, 4, 16;
  smg_l1, mult_l1, norm_l1 — ковариантные правила в точке 1;
  perm         — изотропное правило после перестановки нейронов (контроль цепочки);
  iso_bad      — изотропное правило в точке 1 с заведомо плохими настройками (положительный контроль чувствительности);
  tanh_l1, tanh_flip — изотропное правило на tanh без преобразования и с отражением знаков (контроль цепочки);
  *_id         — ковариантные правила и diag с преобразованной sigma в точках 1/4 и 4 на первых сидах (точные тождества).
Числа настроек берутся из chosen.json, руками не переносятся.
"""
import json
import sys

ISO_LAMS = (0.0625, 0.25, 0.5, 1.0, 2.0, 4.0, 16.0)
DIAG_LAMS = (0.0625, 0.25, 1.0, 4.0, 16.0)
ID_LAMS = (0.25, 4.0)


def build_config(chosen, stage, first, count, id_count):
    ch = chosen["chosen"]

    def hp(src):
        return [{"tag": "s%g_a%g" % (ch[src]["sigma"], ch[src]["alpha"]), "sigma": ch[src]["sigma"], "alpha": ch[src]["alpha"]}]

    def cond(name, arm, act, transform, lam, src, extra=None, seeds=None):
        c = {"cond": name, "arm": arm, "act": act, "transform": transform, "lam": lam, "hp": hp(src), "hp_from": src}
        if extra:
            c["extra"] = extra
        if seeds:
            c["seeds"] = seeds
        return c

    conds = []
    for lam in ISO_LAMS:
        conds.append(cond("iso_l%g" % lam, "iso", "relu", "none" if lam == 1.0 else "scale", lam, "iso_l1"))
    conds.append(cond("isoR_l0.25", "iso", "relu", "scale", 0.25, "iso_l0.25"))
    conds.append(cond("isoR_l4", "iso", "relu", "scale", 4.0, "iso_l4"))
    for lam in DIAG_LAMS:
        conds.append(cond("diag_l%g" % lam, "diag", "relu", "none" if lam == 1.0 else "scale", lam, "diag_l1"))
    for arm in ("smg", "mult", "norm"):
        conds.append(cond("%s_l1" % arm, arm, "relu", "none", 1.0, "%s_l1" % arm))
    conds.append(cond("perm", "iso", "relu", "perm", 1.0, "iso_l1"))
    bad = ch["iso_l1"]["bad_cell"]
    conds.append({"cond": "iso_bad", "arm": "iso", "act": "relu", "transform": "none", "lam": 1.0, "hp_from": "iso_l1: bad_cell",
                  "hp": [{"tag": "s%g_a%g" % (bad["sigma"], bad["alpha"]), "sigma": bad["sigma"], "alpha": bad["alpha"]}]})
    conds.append(cond("tanh_l1", "iso", "tanh", "none", 1.0, "tanh_l1"))
    conds.append(cond("tanh_flip", "iso", "tanh", "flip", 1.0, "tanh_l1"))
    ids = [first, id_count]
    for arm in ("smg", "mult", "norm"):
        for lam in ID_LAMS:
            conds.append(cond("%s_l%g_id" % (arm, lam), arm, "relu", "scale", lam, "%s_l1" % arm, seeds=ids))
    for lam in ID_LAMS:
        conds.append(cond("diagcov_l%g_id" % lam, "diag", "relu", "scale", lam, "diag_l1", extra={"sig_init": "cov"}, seeds=ids))
    return {"stage": stage, "common": chosen["common"], "seeds": [first, count], "conditions": conds,
            "note": "Настройки (sigma, alpha) взяты из chosen.json скриптом make_config.py."}


def main():
    chosen = json.load(open(sys.argv[1], encoding="utf-8"))
    stage, first, count, id_count, out = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
    cfg = build_config(chosen, stage, first, count, id_count)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    conds = cfg["conditions"]
    full = sum(1 for c in conds if "seeds" not in c)
    print("этап %s: условий %d (полных %d, тождеств %d); прогонов %d" % (
        stage, len(conds), full, len(conds) - full, full * count + (len(conds) - full) * id_count))
    return 0


if __name__ == "__main__":
    sys.exit(main())
