#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: история пилотов на трёх бюджетах поколений — таблицы из json раннеров, без счёта.

Запуск: python3 pilot_history.py [<файл .md>]
Читает выводы заданий сводки пилота А (chosen.json) и разбора пилота Б (threshold.json, pilotB.json) на 1000, 500 и
250 поколений; пишет таблицы для PREREG или отчёта о подготовке. Числа берутся из json как есть; новых чисел скрипт
не считает, кроме признака правила «пол и потолок» (доля решённых у iso_l1 ниже 0,3 или выше 0,97) и признака
совпадения настроек (настройка заново выбрала те же σ и α, что в точке 1).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FLOOR, CEIL = 0.3, 0.97
STAGES = [  # поколений, сиды пилота А, сиды пилота Б, сводка пилота А, разбор пилота Б
    (1000, "9000–9011", "9100–9139", "orbit01_pilotA_sum2", "orbit01_pilotB_an"),
    (500, "9200–9211", "9300–9339", "orbit01_pilotA_g500_sum2", "orbit01_pilotB_g500_an"),
    (250, "9400–9411", "9500–9539", "orbit01_pilotA_g250_sum2", "orbit01_pilotB_g250_an"),
]
ISO = ("iso_l0.0625", "iso_l0.25", "iso_l0.5", "iso_l1", "iso_l2", "iso_l4", "iso_l16")
DIAG = ("diag_l0.0625", "diag_l0.25", "diag_l1", "diag_l4", "diag_l16")
OTHER = ("isoR_l0.25", "isoR_l4", "smg_l1", "mult_l1", "norm_l1", "perm", "tanh_l1", "tanh_flip", "iso_bad")


def num(x, d=3):
    if x is None:
        return "—"
    if isinstance(x, int):
        return str(x)
    s = ("%.*f" % (d, x)).rstrip("0").rstrip(".") if "." in ("%.*f" % (d, x)) else "%.*f" % (d, x)
    return s.replace(".", ",").replace("-", "−")


def g(x):
    return ("%g" % x).replace(".", ",").replace("-", "−")


def load(*p):
    path = os.path.join(ROOT, "gha_out", *p)
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def stage(gen, seeds_a, seeds_b, dir_a, dir_b):
    ch, thr, an = load(dir_a, "chosen.json"), load(dir_b, "threshold.json"), load(dir_b, "pilotB.json")
    out = {"generations": gen, "seeds_a": seeds_a, "seeds_b": seeds_b, "dir_a": dir_a, "dir_b": dir_b,
           "have_a": ch is not None, "have_b": thr is not None and an is not None}
    if ch is not None:
        c = ch["chosen"]
        out["hp"] = {k: (v["sigma"], v["alpha"]) for k, v in c.items()}
        out["extended"] = sorted(k for k, v in c.items() if v.get("extensions_done", 0) > 0)
        out["bad_cell"] = (c["iso_l1"]["bad_cell"]["sigma"], c["iso_l1"]["bad_cell"]["alpha"])
        out["retune_same"] = {k: out["hp"][k] == out["hp"]["iso_l1"] for k in ("iso_l0.25", "iso_l4")}
    if out["have_b"]:
        d = thr["detail"]
        out["T"], out["gap"], out["gap_between"] = thr["T"], d.get("gap"), (d.get("below"), d.get("above"))
        out["share_at_or_above_T"], out["finals"] = d.get("share_at_or_above_T"), d.get("values")
        cs = an["conditions"]
        out["solved"] = {k: (cs[k]["solved"], cs[k]["n"]) for k in ISO + DIAG + OTHER if k in cs}
        s, n = out["solved"]["iso_l1"]
        out["iso_l1_share"] = s / n
        out["rule"] = "потолок" if s / n > CEIL else "пол" if s / n < FLOOR else "в пределах"
        ident = an["checks"]["identity"]
        out["v1"] = (sum(1 for r in ident.values() if r["ok"]), len(ident))
        v4 = an["checks"]["positive"].get("V4")
        out["v4"] = None if v4 is None else (v4["diff"], v4["verdict"])
        out["twins"] = an.get("twins")
        out["pilot_labels"] = {k: (r["verdict"], r.get("diff", r.get("diff_of_diffs"))) for k, r in an["checks"]["confirmatory"].items()}
        out["runs"] = an["input"]["runs"]
    return out


def history():
    return [stage(*s) for s in STAGES]


def table(rows):
    def cell(r, f):
        return f(r) if r["have_b"] else "нет данных"

    def cnt(r, keys):
        return "; ".join("%d" % r["solved"][k][0] for k in keys) + " из %d" % r["solved"][keys[0]][1]

    head = "| что | " + " | ".join("%d поколений" % r["generations"] for r in rows) + " |"
    md = [head, "|---|" + "---|" * len(rows)]
    md.append("| сиды пилота А; пилота Б | " + " | ".join("%s; %s" % (r["seeds_a"], r["seeds_b"]) for r in rows) + " |")
    md.append("| `iso_l1`: σ; α (пилот А) | " + " | ".join(
        "%s; %s" % (g(r["hp"]["iso_l1"][0]), g(r["hp"]["iso_l1"][1])) if r["have_a"] else "нет данных" for r in rows) + " |")
    md.append("| настройка заново при λ = 1/4; λ = 4 (σ; α) | " + " | ".join(
        "%s; %s и %s; %s" % (g(r["hp"]["iso_l0.25"][0]), g(r["hp"]["iso_l0.25"][1]), g(r["hp"]["iso_l4"][0]), g(r["hp"]["iso_l4"][1]))
        if r["have_a"] else "нет данных" for r in rows) + " |")
    md.append("| настройка заново совпала с точкой 1 (λ = 1/4; λ = 4) | " + " | ".join(
        "%s; %s" % ("да" if r["retune_same"]["iso_l0.25"] else "нет", "да" if r["retune_same"]["iso_l4"] else "нет")
        if r["have_a"] else "нет данных" for r in rows) + " |")
    md.append("| порог T по правилу | " + " | ".join(cell(r, lambda r: "отказ" if r["T"] is None else g(r["T"])) for r in rows) + " |")
    md.append("| разрыв (между итогами) | " + " | ".join(cell(r, lambda r: "—" if r["gap"] is None else "%s (%s и %s)" % (
        num(r["gap"], 1), num(r["gap_between"][0], 1), num(r["gap_between"][1], 1))) for r in rows) + " |")
    md.append("| доля итогов не ниже T | " + " | ".join(cell(r, lambda r: num(r["share_at_or_above_T"], 3)) for r in rows) + " |")
    md.append("| `iso_l1`: решено | " + " | ".join(cell(r, lambda r: "%d из %d" % r["solved"]["iso_l1"]) for r in rows) + " |")
    md.append("| правило «пол и потолок» | " + " | ".join(cell(r, lambda r: r["rule"]) for r in rows) + " |")
    md.append("| `iso` при λ = 1/16; 1/4; 1/2; 1; 2; 4; 16 | " + " | ".join(cell(r, lambda r: cnt(r, ISO)) for r in rows) + " |")
    md.append("| `diag` при λ = 1/16; 1/4; 1; 4; 16 | " + " | ".join(cell(r, lambda r: cnt(r, DIAG)) for r in rows) + " |")
    md.append("| `isoR` при λ = 1/4; 4 | " + " | ".join(cell(r, lambda r: cnt(r, ("isoR_l0.25", "isoR_l4"))) for r in rows) + " |")
    md.append("| `smg`; `mult`; `norm` в точке 1 | " + " | ".join(cell(r, lambda r: cnt(r, ("smg_l1", "mult_l1", "norm_l1"))) for r in rows) + " |")
    md.append("| `perm`; `tanh_l1`; `tanh_flip` | " + " | ".join(cell(r, lambda r: cnt(r, ("perm", "tanh_l1", "tanh_flip"))) for r in rows) + " |")
    md.append("| `iso_bad` (V4): решено; разность с `iso_l1` | " + " | ".join(cell(r, lambda r: "%d из %d; %s" % (
        r["solved"]["iso_bad"][0], r["solved"]["iso_bad"][1], "—" if r["v4"] is None else num(r["v4"][0], 3))) for r in rows) + " |")
    md.append("| V1: сверок тождеств прошло | " + " | ".join(cell(r, lambda r: "%d из %d" % r["v1"]) for r in rows) + " |")
    return "\n".join(md)


def main():
    rows = history()
    text = table(rows) + "\n"
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as f:
            f.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
