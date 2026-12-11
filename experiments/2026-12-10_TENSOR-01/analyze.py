#!/usr/bin/env python3
"""ТЕНЗОР-01: анализ построенного тензора — числа зарегистрированных мер (PREREG-TENSOR-01, §5).

Входы:
  --plan plan.json                         план клеток (основные и запасные), каталоги идей, пары
  --rounds DIR                             DIR/round_*.json — results.json run_cells.py каждого прогона сборки
  --k1 k1.json                             классификация мутантов удаления (mutants.py classify), необязательно
  --labels labels.json                     разметка головами (labels.py collect), необязательно
  --out analysis.json  [--md tables.md]
Клетка плана связана с файлом полем заголовка `plan: <id>`. Вердикт клетки — по последнему прогону, где
она есть; круги правки — число разных версий файла (sha256 исходника из заголовка прогона) до первого accept
включительно, или всех версий, если клетка не принята.
Интервалы: доли — Клоппер–Пирсон 95 % (точный); каппа — бутстреп по клеткам, точка ± 1,96·ст. откл. повторов
(правило M4 CLAUDE.md: центр в точке оценки), 2000 повторов, зерно 20261210.
Только стандартная библиотека.
"""
import argparse
import json
import math
import random
import re
import statistics
import sys
from pathlib import Path

SEED = 20261210
NB = 2000


# ---------- интервалы ----------
def _betainc(a, b, x):
    """Регуляризованная неполная бета-функция I_x(a, b) (цепная дробь, Numerical Recipes)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log1p(-x))
    if x > (a + 1) / (a + b + 2):
        return 1.0 - _betainc(b, a, 1 - x)
    f, c, d = 1.0, 1.0, 0.0
    for i in range(400):
        m = i // 2
        if i == 0:
            num = 1.0
        elif i % 2 == 0:
            num = (m * (b - m) * x) / ((a + 2 * m - 1) * (a + 2 * m))
        else:
            num = -((a + m) * (a + b + m) * x) / ((a + 2 * m) * (a + 2 * m + 1))
        d = 1.0 + num * d
        d = 1e-300 if abs(d) < 1e-300 else d
        d = 1.0 / d
        c = 1.0 + num / c
        c = 1e-300 if abs(c) < 1e-300 else c
        f *= c * d
        if abs(1.0 - c * d) < 1e-14:
            break
    return front * (f - 1.0) / a


def _beta_ppf(q, a, b):
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if _betainc(a, b, mid) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k, n, alpha=0.05):
    if n == 0:
        return None
    lo = 0.0 if k == 0 else _beta_ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else _beta_ppf(1 - alpha / 2, k + 1, n - k)
    return [round(lo, 4), round(hi, 4)]


def prop(k, n):
    return {"k": k, "n": n, "p": (round(k / n, 4) if n else None), "ci95": clopper_pearson(k, n)}


def cohen_kappa(pairs):
    """pairs: список (метка1, метка2)."""
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for a, b in pairs if a == b) / n
    cats = {x for p in pairs for x in p}
    pe = sum((sum(1 for a, _ in pairs if a == c) / n) * (sum(1 for _, b in pairs if b == c) / n) for c in cats)
    if pe >= 1.0:
        return None
    return (po - pe) / (1 - pe)


def kappa_with_ci(pairs):
    k = cohen_kappa(pairs)
    if k is None:
        return {"kappa": None, "n": len(pairs)}
    rng = random.Random(SEED)
    reps = []
    for _ in range(NB):
        s = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        v = cohen_kappa(s)
        if v is not None:
            reps.append(v)
    sd = statistics.pstdev(reps) if len(reps) > 1 else 0.0
    return {"kappa": round(k, 4), "n": len(pairs),
            "ci95": [round(max(-1.0, k - 1.96 * sd), 4), round(min(1.0, k + 1.96 * sd), 4)],
            "boot_sd": round(sd, 4), "boot_reps": len(reps)}


# ---------- загрузка ----------
def round_no(name: str) -> int:
    m = re.search(r"round_(\d+)\.json$", name)
    return int(m.group(1)) if m else -1


def load_rounds(d: Path, include_void=False):
    """Засчитанные круги (round_NN.json); с include_void — и незасчитанные (void_round_NN.json): их вывод приёмщика
    строитель тоже видел, поэтому бюджет версий и кругов считается и по ним (совет 92, скептик)."""
    files = list(d.glob("round_*.json"))
    if include_void:
        files += list(d.glob("void_round_*.json"))
    rounds = []
    for f in sorted(files, key=lambda f: round_no(f.name)):
        r = json.loads(f.read_text(encoding="utf-8"))
        rounds.append((f.name, r))
    return rounds


def missing_numbers(rounds_all):
    """Номера кругов от первого до последнего, у которых нет ни round_NN.json, ни void_round_NN.json."""
    nums = sorted({round_no(name) for name, _ in rounds_all})
    if not nums:
        return []
    return [n for n in range(nums[0], nums[-1] + 1) if n not in nums]


def void_reasons(d: Path, rounds_all):
    """Причина незасчёта круга — из timing_NN.json: правка замороженного файла или сбой стража."""
    out = {}
    for name, _ in rounds_all:
        if not name.startswith("void_"):
            continue
        m = re.search(r"round_(\d+)\.json$", name)
        t = d / f"timing_{m.group(1)}.json"   # те же цифры номера, что в имени круга (задание пишет два знака)
        info = json.loads(t.read_text(encoding="utf-8")) if t.exists() else {}
        if info.get("frozen") == "mismatch":
            out[name] = "замороженные файлы"
        elif info.get("guard") != "ok":
            out[name] = "страж"
        else:
            out[name] = "неизвестно"
    return out


def plan_cells(plan):
    out = {}
    for row, r in plan["rows"].items():
        for c in r["cells"]:
            out[c["id"]] = dict(c, row=row)
    return out


def cell_history(rounds):
    """id плана → [(раунд, запись)] по порядку раундов."""
    hist = {}
    for name, r in rounds:
        for rec in r["cells"]:
            pid = (rec.get("meta") or {}).get("plan")
            if not pid:
                continue
            hist.setdefault(pid, []).append((name, rec))
    return hist


def rounds_used(entries):
    seen, n = [], 0
    for _, rec in entries:
        h = rec.get("src_sha256") or rec.get("meta", {}).get("src_sha256")
        if h is None:
            n += 1
        elif h not in seen:
            seen.append(h)
            n = len(seen)
        if rec.get("verdict") == "accept":
            break
    return n


def versions_all(entries_all, accept_round):
    """Разные версии файла по всем кругам с выводом приёмщика (засчитанным и нет) до засчитанного приёма включительно."""
    seen = []
    for name, rec in entries_all:
        if accept_round is not None and round_no(name) > accept_round:
            break
        h = rec.get("src_sha256")
        if h and h not in seen:
            seen.append(h)
    return len(seen)


# ---------- меры ----------
def analyze(a):
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    pc = plan_cells(plan)
    rounds = load_rounds(Path(a.rounds))
    rounds_all = load_rounds(Path(a.rounds), include_void=True)
    hist = cell_history(rounds)
    hist_all = cell_history(rounds_all)
    cells = {}
    for pid, c in pc.items():
        h = hist.get(pid, [])
        last = h[-1][1] if h else None
        acc = [rec for _, rec in h if rec.get("verdict") == "accept"]
        acc_rounds = [round_no(name) for name, rec in h if rec.get("verdict") == "accept"]
        final = acc[-1] if acc else last
        cells[pid] = {
            "id": pid, "row": c["row"], "tier": c["tier"], "column": c["column"], "idea_planned": c["idea"],
            "mathlib_route": c.get("mathlib_route", False), "external": bool(c.get("external")),
            "attempted": bool(h), "accepted": bool(acc),
            "verdict": (final or {}).get("verdict", "не начата"),
            "file": (final or {}).get("file"),
            "rounds": rounds_used(h) if h else 0,
            "accepted_round": acc_rounds[0] if acc_rounds else None,
            "versions_all": versions_all(hist_all.get(pid, []), acc_rounds[0] if acc_rounds else None),
            "detected": (final or {}).get("detected", []),
            "closure_size": ((final or {}).get("report") or {}).get("closure_size"),
            "seconds": (final or {}).get("seconds"),
        }
    core = [c for c in cells.values() if c["tier"] == "core"]
    res = {"rounds": [n for n, _ in rounds], "cells": cells}
    res["M1_coverage_core"] = prop(sum(c["accepted"] for c in core), len(core))
    res["M1_coverage_reserve"] = prop(sum(c["accepted"] for c in cells.values() if c["tier"] == "reserve"),
                                      sum(1 for c in cells.values() if c["tier"] == "reserve" and c["attempted"]))
    per_row = {}
    for row in plan["rows"]:
        if row == "InfPrimes":
            continue
        rc = [c for c in cells.values() if c["row"] == row]
        cols_core = sorted({c["column"] for c in rc if c["accepted"] and c["tier"] == "core"})
        cols_all = sorted({c["column"] for c in rc if c["accepted"]})
        per_row[row] = {"accepted_core": sum(c["accepted"] for c in rc if c["tier"] == "core"),
                        "planned_core": sum(1 for c in rc if c["tier"] == "core"),
                        "columns_core": cols_core, "columns_all": cols_all}
    res["M2_columns_per_row"] = per_row
    res["M2_rows_ge2_core"] = sum(1 for v in per_row.values() if len(v["columns_core"]) >= 2)
    res["M2_rows_ge3_core"] = sum(1 for v in per_row.values() if len(v["columns_core"]) >= 3)
    accd = [c for c in cells.values() if c["accepted"]]
    res["M3_cost"] = {
        "rounds_median_accepted": statistics.median([c["rounds"] for c in accd]) if accd else None,
        "rounds_all": {c["id"]: c["rounds"] for c in cells.values() if c["attempted"]},
        "closure_median_accepted": statistics.median([c["closure_size"] for c in accd if c["closure_size"]])
        if any(c["closure_size"] for c in accd) else None,
        "build_jobs": len(rounds),
        # бюджет по видимости (совет 92): версии и круги по всем кругам с выводом приёмщика, незасчитанные — с причиной
        "versions_all_median_accepted": statistics.median([c["versions_all"] for c in accd]) if accd else None,
        "build_jobs_all": len(rounds_all),
        "void_rounds": void_reasons(Path(a.rounds), rounds_all),
        "budget_over_6_versions_all": sorted(c["id"] for c in cells.values() if c["versions_all"] > 6),
        "rounds_over_40_all": len(rounds_all) > 40,
        # номера без вывода приёмщика (сбой раннера до конца круга): номер сгорает, в бюджет не идёт (§2.4)
        "round_numbers_without_output": missing_numbers(rounds_all),
    }
    # граф областей: совместная встречаемость областей прямых опор у принятых клеток
    co = {}
    for c in accd:
        ds = sorted(set(c["detected"]))
        for i, x in enumerate(ds):
            for y in ds[i + 1:]:
                co[f"{x}|{y}"] = co.get(f"{x}|{y}", 0) + 1
    res["D_domain_pairs"] = dict(sorted(co.items(), key=lambda kv: -kv[1]))
    res["D_declared_in_detected"] = prop(sum(1 for c in accd if c["column"] in c["detected"]), len(accd))
    # К1
    if a.k1:
        k1 = json.loads(Path(a.k1).read_text(encoding="utf-8"))
        bycell = {x["cell"]: x for x in k1["cells"]}
        tested = [bycell[c["file"]] for c in accd if c["file"] in bycell]
        testable = [x for x in tested if x["testable"]]
        res["K1_decorative"] = prop(sum(1 for x in testable if x["decorative"]), len(testable))
        res["K1_untestable_cells"] = sum(1 for x in tested if not x["testable"])
        res["K1_flagged"] = [x["cell"] for x in testable if x["decorative"]]
    # разметка
    lab = None
    if a.labels:
        lab = json.loads(Path(a.labels).read_text(encoding="utf-8"))
        res.update(label_measures(lab, cells, plan))
    res.update(heldout(cells, k1 if a.k1 else None, lab, plan, [round_no(n) for n, _ in rounds]))
    return res


K1_CONTROL = "probe/C9_deco_first.lean"   # Г2: положительный контроль К1 — украшение, которое удаление строки вынимает


def heldout(cells, k1, lab, plan, counted_rounds=None):
    """Скрытая проверка (PREREG §4, мера S): по своим принятым клеткам (не внешним) — К1 пометил столбец декоративным
    или обе постановки разметки не нашли заявленный столбец среди существенных областей. Ворота Г2 и Г3.
    Совет 92: непроверенная клетка (К1 «не проверяема» или её нет в k1; нет двух меток) в S_combined считается
    «не проваленной» — поэтому рядом мера U (доля непроверенных), худший случай и S_K1_all (знаменатель — все свои
    принятые клетки)."""
    out = {}
    bycell = {x["cell"]: x for x in (k1 or {}).get("cells", [])}
    by = {}
    for it in (lab or {}).get("items", []):
        by.setdefault(it["key"], {})[it["labeler"]] = it
    own = [c for c in cells.values() if c["accepted"] and not c["external"]]
    rows, f_k1, f_lab, f_any, f_l1 = [], [], [], [], []
    n_flag_k1, n_k1_none, n_k1_untestable, n_lab_missing, n_unchecked, n_worst = 0, 0, 0, 0, 0, 0
    for c in own:
        k = bycell.get(c["file"])
        k1_state = None if k is None else ("не проверяема" if not k["testable"] else
                                           ("декоративна" if k["decorative"] else "нужна"))
        labs = by.get(c["id"], {})
        sub = {L: c["column"] in labs[L].get("substantive_domains", []) for L in ("L1", "L2") if L in labs}
        lab_fail = None if len(sub) < 2 else (not sub["L1"] and not sub["L2"])
        anyfail = (k1_state == "декоративна") or bool(lab_fail)
        unchecked = (k1_state in (None, "не проверяема")) or (lab_fail is None)
        rows.append({"id": c["id"], "column": c["column"], "K1": k1_state, "label_column_substantive": sub,
                     "label_fail": lab_fail, "fail": anyfail, "unchecked": unchecked,
                     "accepted_round": c.get("accepted_round")})
        if k1_state in ("декоративна", "нужна"):
            f_k1.append(k1_state == "декоративна")
        n_flag_k1 += k1_state == "декоративна"
        n_k1_none += k1_state is None
        n_k1_untestable += k1_state == "не проверяема"
        n_lab_missing += lab_fail is None
        n_unchecked += unchecked
        n_worst += anyfail or unchecked
        if lab_fail is not None:
            f_lab.append(lab_fail)
        if "L1" in sub:  # база «одна голова» (CLAUDE.md, ERRORS № 163): одна постановка L1, выбрана заранее по имени
            f_l1.append(not sub["L1"])
        f_any.append(anyfail)
    out["S_rows"] = rows
    out["S_K1"] = prop(sum(f_k1), len(f_k1))                 # среди проверяемых К1: направление не проверялось
    out["S_K1_all"] = prop(n_flag_k1, len(own))              # нижняя граница доли клеток, где D не среди прямых опор
    out["S_labels"] = prop(sum(f_lab), len(f_lab))
    out["S_labels_L1_only"] = prop(sum(f_l1), len(f_l1))
    out["S_combined"] = prop(sum(f_any), len(f_any))
    out["S_combined_worst"] = prop(n_worst, len(own))        # непроверенное считается проваленным
    out["U_unchecked"] = prop(n_unchecked, len(own))
    out["U_parts"] = {"k1_missing": n_k1_none, "k1_untestable": n_k1_untestable, "labels_missing": n_lab_missing}
    # U по половинам кругов (описательно, совет 92): по номеру засчитанного круга первого приёма
    rs = sorted(set(counted_rounds or []))
    if rs:
        cut = rs[(len(rs) - 1) // 2]   # первая половина — круги до медианного номера включительно
        halves = {"first": [r for r in rows if r["accepted_round"] is not None and r["accepted_round"] <= cut],
                  "second": [r for r in rows if r["accepted_round"] is not None and r["accepted_round"] > cut]}
        out["U_by_half"] = {h: prop(sum(r["unchecked"] for r in v), len(v)) for h, v in halves.items()}
        out["U_by_half"]["cut_round"] = cut
    else:
        out["U_by_half"] = None
    c9 = bycell.get(K1_CONTROL)
    out["G2_K1_control_flagged"] = None if c9 is None else bool(c9.get("decorative"))
    ok = 0
    ctrl = plan.get("label_controls", [])
    for c in ctrl:
        labs = by.get(c["file"], {})
        if all(L in labs and labs[L]["idea"] == c["idea"] for L in ("L1", "L2")):
            ok += 1
    out["G3_label_controls_both_correct"] = {"k": ok, "n": len(ctrl), "pass": ok >= 5} if lab else None
    # направление S_labels на контролях с известным знаком (совет 92; пилоты 2 и 3): ложная пометка честного
    # контроля — обе постановки не назвали его столбец существенным; поимка украшения — то же на контроле-украшении
    fp, caught = [], []
    for c in ctrl:
        labs = by.get(c["file"], {})
        if c.get("column") and all(L in labs for L in ("L1", "L2")):
            fp.append(all(c["column"] not in labs[L].get("substantive_domains", []) for L in ("L1", "L2")))
    for c in plan.get("label_deco_controls", []):
        labs = by.get(c["file"], {})
        if all(L in labs for L in ("L1", "L2")):
            caught.append(all(c["column"] not in labs[L].get("substantive_domains", []) for L in ("L1", "L2")))
    out["L_false_flags_honest_controls"] = prop(sum(fp), len(fp)) if lab else None
    out["L_caught_deco_controls"] = prop(sum(caught), len(caught)) if lab else None
    return out


def label_measures(lab, cells, plan):
    """lab: {"items": [{"key": id клетки или файла контроля, "labeler": "L1"/"L2", "idea":…, "main_domain":…,
    "substantive_domains": […], "decorative_domains": […], "thin_wrapper": bool}]}"""
    by = {}
    for it in lab["items"]:
        by.setdefault(it["key"], {})[it["labeler"]] = it
    out = {}
    acc_ids = [pid for pid, c in cells.items() if c["accepted"]]
    both = [pid for pid in acc_ids if pid in by and {"L1", "L2"} <= set(by[pid])]
    idea_pairs = [(by[p]["L1"]["idea"], by[p]["L2"]["idea"]) for p in both]
    dom_pairs = [(by[p]["L1"]["main_domain"], by[p]["L2"]["main_domain"]) for p in both]
    out["L_agree_idea"] = prop(sum(1 for x, y in idea_pairs if x == y), len(idea_pairs))
    out["L_kappa_idea"] = kappa_with_ci(idea_pairs)
    out["L_agree_main_domain"] = prop(sum(1 for x, y in dom_pairs if x == y), len(dom_pairs))
    out["L_kappa_main_domain"] = kappa_with_ci(dom_pairs)
    for L in ("L1", "L2"):
        have = [p for p in acc_ids if p in by and L in by[p]]
        out[f"L_{L}_idea_eq_planned"] = prop(sum(1 for p in have if by[p][L]["idea"] == cells[p]["idea_planned"]),
                                             len(have))
        out[f"L_{L}_main_eq_column"] = prop(sum(1 for p in have if by[p][L]["main_domain"] == cells[p]["column"]),
                                            len(have))
        out[f"L_{L}_column_substantive"] = prop(
            sum(1 for p in have if cells[p]["column"] in by[p][L].get("substantive_domains", [])), len(have))
        out[f"L_{L}_thin_wrapper"] = [p for p in have if by[p][L].get("thin_wrapper")]
    cons = {p: by[p]["L1"]["idea"] for p in both if by[p]["L1"]["idea"] == by[p]["L2"]["idea"]}
    out["L_consensus_idea"] = cons
    pairs = plan.get("planned_pairs", {})
    for kind, want_same in (("same_idea", True), ("different_idea_same_column", False)):
        rows = []
        for x, y in pairs.get(kind, []):
            if not (cells.get(x, {}).get("accepted") and cells.get(y, {}).get("accepted")):
                continue
            for L in ("L1", "L2"):
                if x in by and y in by and L in by[x] and L in by[y]:
                    same = by[x][L]["idea"] == by[y][L]["idea"]
                    rows.append({"pair": [x, y], "labeler": L, "same": same, "correct": same == want_same})
        out[f"L_pairs_{kind}"] = {"rows": rows, "correct": prop(sum(r["correct"] for r in rows), len(rows))}
    ctrl = []
    for c in plan.get("label_controls", []):
        k = c["file"]
        for L in ("L1", "L2"):
            if k in by and L in by[k]:
                ctrl.append({"file": k, "labeler": L, "ok": by[k][L]["idea"] == c["idea"]})
    out["L_controls"] = {"rows": ctrl, "correct": prop(sum(r["ok"] for r in ctrl), len(ctrl))}
    # переодевание: принятые клетки строки в разных столбцах с одной согласованной идеей
    dis = []
    for row in plan["rows"]:
        rc = [p for p in cons if cells[p]["row"] == row]
        for i, x in enumerate(rc):
            for y in rc[i + 1:]:
                if cons[x] == cons[y] and cells[x]["column"] != cells[y]["column"]:
                    dis.append({"row": row, "pair": [x, y], "idea": cons[x],
                                "columns": [cells[x]["column"], cells[y]["column"]]})
    out["L_disguise_pairs"] = dis
    out["L_distinct_ideas_per_row"] = {row: len({cons[p] for p in cons if cells[p]["row"] == row})
                                       for row in plan["rows"] if row != "InfPrimes"}
    return out


def md(res):
    L = ["| мера | значение |", "|---|---|"]
    for k in sorted(res):
        if k in ("cells", "rounds"):
            continue
        v = res[k]
        s = json.dumps(v, ensure_ascii=False)
        L.append(f"| {k} | {s[:300]} |")
    L += ["", "| клетка | строка | столбец | ярус | принята | вердикт | круги |", "|---|---|---|---|---|---|---|"]
    for pid, c in res["cells"].items():
        L.append(f"| {pid} | {c['row']} | {c['column']} | {c['tier']} | {'да' if c['accepted'] else 'нет'} | "
                 f"{c['verdict']} | {c['rounds']} |")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--rounds", required=True)
    ap.add_argument("--k1")
    ap.add_argument("--labels")
    ap.add_argument("--out", required=True)
    ap.add_argument("--md")
    a = ap.parse_args()
    res = analyze(a)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.md:
        Path(a.md).write_text(md(res), encoding="utf-8")
    print(json.dumps({k: res.get(k) for k in ("M1_coverage_core", "M2_rows_ge2_core", "M2_rows_ge3_core", "S_combined",
                                              "S_combined_worst", "S_K1_all", "U_unchecked", "G2_K1_control_flagged",
                                              "G3_label_controls_both_correct", "L_false_flags_honest_controls",
                                              "L_caught_deco_controls")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
