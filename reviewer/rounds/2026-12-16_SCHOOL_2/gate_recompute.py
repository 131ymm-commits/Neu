"""SCHOOL р2: ворота второй редакции и смена предмета дней 1 (пересчёт) и 2 — независимо от school_read.py, по задачам из json
и порогам README §8.1–8.2 (литералы ниже). Плюс сверка «прежние поля сводки дня 1 совпали» своим обходом всех полей.
Ещё: Г4п «против опоры kid6» — что охраняет на деле (уровень kid6 по предмету 1). Запуск из корня; пишет gate_recompute.json рядом."""
import json, os
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
D = os.path.dirname(os.path.abspath(__file__))
J = lambda p: json.load(open(os.path.join(ROOT, p)))
d1, v2, d2 = J("gha_out/school_d01/summary.json"), J("gha_out/school_d01_v2/summary.json"), J("gha_out/school_d02/summary.json")
OLD, MM, S1 = range(24), range(24, 29), range(29, 35)
T = dict(old_mean=.02, old_task=.1, mm_mean=.02, mm_task=.1, self_max=.01, cur_mean=.2, cur_task=.05, prev=.02, mastery=.2, stall=.01)


def ov(per, f): return per[f]["acc47"] - per[f]["guess47_len"]


def gates(ref, end, stage_end):
    pr, pe = ref["kid"]["per"], end["kid"]["per"]
    m = lambda per, fs, k: float(np.mean([per[f][k] for f in fs]))
    g1 = m(pe, OLD, "acc10") >= m(pr, OLD, "acc10") - T["old_mean"] and max(pr[f]["acc10"] - pe[f]["acc10"] for f in OLD) <= T["old_task"]
    g2 = m(pe, MM, "acc47") >= m(pr, MM, "acc47") - T["mm_mean"] and max(pr[f]["acc47"] - pe[f]["acc47"] for f in MM) <= T["mm_task"]
    g3 = float(np.mean([pe[f]["self17"] for f in range(stage_end + 1)])) <= T["self_max"]
    o = [ov(pe, f) for f in S1]; g4 = float(np.mean(o)) >= T["cur_mean"] and min(o) >= T["cur_task"]
    return [bool(g1), bool(g2), bool(g3), bool(g4), True]  # Г4п: прежних предметов нет


res = {}
for name, s, prev in (("day1_v2", v2, None), ("day2", d2, v2)):
    ref = s["ref_measure"] or s["start"]; mine = gates(ref, s["end"], s["end"]["stage"]); code = list(s["gate_phone"]["checks"].values())
    sa = float(np.mean([ov(s["start"]["kid"]["per"], f) for f in S1])); sb = float(np.mean([ov(s["end"]["kid"]["per"], f) for f in S1]))
    mn = min(ov(s["end"]["kid"]["per"], f) for f in S1); stall = sb - sa < T["stall"]
    stall_prev = prev["switch"]["stall_today"] if prev else None
    sw = {"mastery": mn >= T["mastery"], "stall_today": stall, "stall_prev": stall_prev, "switch": bool(mn >= T["mastery"] or (stall and stall_prev is True)), "delta": sb - sa, "min": mn}
    res[name] = {"gates_mine": mine, "gates_code": code, "same": mine == code, "switch_mine": sw,
                 "switch_same": all(s["switch"][k] == sw[k] for k in ("mastery", "stall_today", "stall_prev", "switch")) and abs(s["switch"]["delta"] - sw["delta"]) < 1e-12}
# Г4п против kid6: уровень опоры по предмету 1 — что «охраняется» после смены предмета, пока на телефоне kid6
k6 = d2["ref_measure"]["kid"]["per"]
res["kid6_subj1_over_len"] = {"mean": float(np.mean([ov(k6, f) for f in S1])), "per_task": [round(ov(k6, f), 4) for f in S1]}
res["G4p_floor_vs_kid6"] = res["kid6_subj1_over_len"]["mean"] - T["prev"]
res["day2_subj1_over_len_mean"] = float(np.mean([ov(d2["end"]["kid"]["per"], f) for f in S1]))


# прежние поля сводки дня 1 в пересчёте — свой обход (числа — точное равенство)
def walk(a, b, path, bad):
    if isinstance(b, dict):
        for k in b: walk(a.get(k) if isinstance(a, dict) else None, b[k], path + "/" + str(k), bad)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b): bad.append(path); return
        for i, (x, y) in enumerate(zip(a, b)): walk(x, y, f"{path}[{i}]", bad)
    elif a != b or type(a) != type(b): bad.append(path)


bad = []; walk(v2, d1, "", bad)
n_leaves = sum(1 for _ in json.dumps(d1))  # грубая мера размера
res["day1_old_fields_equal"] = {"mismatches": len(bad), "first": bad[:5]}
json.dump(res, open(os.path.join(D, "gate_recompute.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
