#!/usr/bin/env python3
"""ТЕНЗОР-01: второй способ счёта для отчёта (PREREG §2.6, п. 6) — покрытие, ширина, цена и S заново из
round_*.json, k1.json и labels.json. Отдельный код: analyze.py не импортируется и не читается им; определения —
по тексту PREREG §4. С --tensor сверяет свои числа с tensor.json и печатает расхождения.

  python3 recount.py --plan plan.json --rounds DIR --k1 k1.json --labels labels.json [--tensor tensor.json] [--out F]
"""
import argparse
import glob
import json
import math
import os
import re
import statistics

TEST_ROWS = ["Sqrt2", "FermatLittle", "Wilson", "TwoSquares", "CRT", "FTA", "Vandermonde"]


def binom_tail(n, k, p, upper):
    rng = range(k, n + 1) if upper else range(0, k + 1)
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in rng)


def root(f, lo=0.0, hi=1.0):
    flo = f(lo)
    for _ in range(200):
        mid = (lo + hi) / 2
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k, n, alpha=0.05):
    """Интервал Клоппера — Пирсона: хвосты биномиального распределения, корень делением пополам."""
    if n == 0:
        return None
    lo = 0.0 if k == 0 else root(lambda p: binom_tail(n, k, p, True) - alpha / 2)
    hi = 1.0 if k == n else root(lambda p: binom_tail(n, k, p, False) - alpha / 2)
    return [round(lo, 4), round(hi, 4)]


def prop(k, n):
    return {"k": k, "n": n, "p": round(k / n, 4) if n else None, "ci95": clopper_pearson(k, n)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--rounds", required=True)
    ap.add_argument("--k1", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--tensor")
    ap.add_argument("--out")
    a = ap.parse_args()

    plan = json.load(open(a.plan, encoding="utf-8"))
    pcells = {}
    for row in TEST_ROWS:
        for c in plan["rows"][row]["cells"]:
            pcells[c["id"]] = dict(c, row=row)

    # круги: засчитанные — round_NN.json; незасчитанные — void_round_NN.json (в бюджет версий идут оба)
    counted, void = {}, {}
    for f in glob.glob(os.path.join(a.rounds, "*round_*.json")):
        m = re.search(r"(void_)?round_(\d+)\.json$", f)
        if not m:
            continue
        (void if m.group(1) else counted)[int(m.group(2))] = json.load(open(f, encoding="utf-8"))
    hist = {}  # id плана -> [(круг, sha, вердикт, засчитан)]
    file_of = {}
    for n in sorted(set(counted) | set(void)):
        for src, ok in ((counted.get(n), True), (void.get(n), False)):
            if not src:
                continue
            for c in src["cells"]:
                pid = (c.get("meta") or {}).get("plan")
                if pid not in pcells:
                    continue
                file_of[pid] = c["file"]
                hist.setdefault(pid, []).append((n, c["src_sha256"], c["verdict"], ok))

    accepted, versions_before, first_round = {}, {}, {}
    for pid, h in hist.items():
        seen = []
        for n, sha, v, ok in h:
            if sha not in seen:
                seen.append(sha)
            if v == "accept" and ok and pid not in accepted:
                accepted[pid] = True
                versions_before[pid] = len(seen)
                first_round[pid] = n
        versions_all = len(set(s for _, s, _, _ in h))
        if versions_all > 6:
            versions_before.setdefault(pid, versions_all)

    core = [p for p, c in pcells.items() if c["tier"] == "core"]
    reserve = [p for p, c in pcells.items() if c["tier"] == "reserve"]
    started_reserve = [p for p in reserve if p in hist]
    out = {}
    out["M1_coverage_core"] = prop(sum(1 for p in core if p in accepted), len(core))
    out["M1_coverage_reserve"] = prop(sum(1 for p in started_reserve if p in accepted), len(started_reserve))
    cols = {}
    for row in TEST_ROWS:
        cc = sorted({pcells[p]["column"] for p in core if pcells[p]["row"] == row and p in accepted})
        ca = sorted({pcells[p]["column"] for p in pcells if pcells[p]["row"] == row and p in accepted})
        cols[row] = {"columns_core": cc, "columns_all": ca}
    out["M2_columns_per_row"] = cols
    out["M2_rows_ge2_core"] = sum(1 for r in cols.values() if len(r["columns_core"]) >= 2)
    out["M2_rows_ge3_core"] = sum(1 for r in cols.values() if len(r["columns_core"]) >= 3)
    out["M3_versions_median_accepted"] = statistics.median(versions_before[p] for p in accepted)
    out["M3_rounds_counted"] = len(counted)
    out["M3_rounds_void"] = len(void)
    all_n = sorted(set(counted) | set(void))
    out["M3_round_numbers_missing"] = [n for n in range(1, max(all_n) + 1) if n not in all_n] if all_n else []

    # S: только мои принятые клетки (без внешней T3)
    mine = [p for p in accepted if not pcells[p].get("external")]
    k1 = json.load(open(a.k1, encoding="utf-8"))
    k1_by_file = {c["cell"]: c for c in k1["cells"]}
    lab = json.load(open(a.labels, encoding="utf-8"))
    ans = {}
    for it in lab["items"]:
        ans.setdefault(it["key"], {})[it["labeler"]] = it

    def lab_flag(key, column):
        a1, a2 = ans.get(key, {}).get("L1"), ans.get(key, {}).get("L2")
        if not (a1 and a2):
            return None
        return column not in a1["substantive_domains"] and column not in a2["substantive_domains"]

    rows, flag_k1, flag_lab, flag_l1, testable, unchecked = {}, [], [], [], [], []
    for p in sorted(mine):
        col = pcells[p]["column"]
        kc = k1_by_file.get(file_of[p])
        k1_test = bool(kc and kc.get("testable"))
        k1_flag = bool(kc and kc.get("decorative"))
        lf = lab_flag(p, col)
        a1 = ans.get(p, {}).get("L1")
        l1f = (col not in a1["substantive_domains"]) if a1 else None
        if k1_test:
            testable.append(p)
        if k1_flag:
            flag_k1.append(p)
        if lf:
            flag_lab.append(p)
        if l1f:
            flag_l1.append(p)
        if kc is None or not k1_test or lf is None:
            unchecked.append(p)
        rows[p] = {"column": col, "k1_testable": k1_test, "k1_decorative": k1_flag, "labels_flag": lf,
                   "L1_flag": l1f}
    n_mine = len(mine)
    n_lab = sum(1 for p in mine if rows[p]["labels_flag"] is not None)
    n_l1 = sum(1 for p in mine if rows[p]["L1_flag"] is not None)
    out["S_K1_all"] = prop(len(flag_k1), n_mine)
    out["S_K1"] = prop(sum(1 for p in flag_k1 if p in testable), len(testable))
    out["S_labels"] = prop(len(flag_lab), n_lab)
    out["S_labels_L1_only"] = prop(len(flag_l1), n_l1)
    comb = sorted(set(flag_k1) | set(flag_lab))
    out["S_combined"] = prop(len(comb), n_mine)
    out["S_combined_worst"] = prop(len(set(comb) | set(unchecked)), n_mine)
    out["U_unchecked"] = prop(len(unchecked), n_mine)
    out["S_rows"] = rows
    out["mine_accepted"] = sorted(mine)

    # ворота и контроли разметки
    out["G2_K1_control_flagged"] = bool((k1_by_file.get("probe/C9_deco_first.lean") or {}).get("decorative"))
    both = 0
    for c in plan["label_controls"]:
        x = ans.get(c["file"], {})
        if x.get("L1", {}).get("idea") == c["idea"] and x.get("L2", {}).get("idea") == c["idea"]:
            both += 1
    out["G3_label_controls_both_correct"] = {"k": both, "n": len(plan["label_controls"]),
                                             "pass": both >= 5}
    out["L_false_flags_honest_controls"] = prop(
        sum(1 for c in plan["label_controls"] if lab_flag(c["file"], c["column"])), len(plan["label_controls"]))
    out["L_caught_deco_controls"] = prop(
        sum(1 for c in plan["label_deco_controls"] if lab_flag(c["file"], c["column"])),
        len(plan["label_deco_controls"]))
    out["labels_lost"] = len(lab.get("lost", []))

    if a.out:
        json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    keys = ["M1_coverage_core", "M1_coverage_reserve", "M2_rows_ge2_core", "M2_rows_ge3_core", "S_K1_all", "S_K1",
            "S_labels", "S_labels_L1_only", "S_combined", "S_combined_worst", "U_unchecked",
            "G2_K1_control_flagged", "G3_label_controls_both_correct", "L_false_flags_honest_controls",
            "L_caught_deco_controls"]
    for k in keys:
        print(k, json.dumps(out[k], ensure_ascii=False))
    if a.tensor:
        t = json.load(open(a.tensor, encoding="utf-8"))
        diff = []
        for k in keys:
            mv, tv = out[k], t.get(k)
            if isinstance(mv, dict) and isinstance(tv, dict):
                sub = [f for f in ("k", "n", "pass") if f in mv and mv.get(f) != tv.get(f)]
                if sub:
                    diff.append((k, mv, tv))
            elif mv != tv:
                diff.append((k, mv, tv))
        for k in ("columns_core",):
            for row in TEST_ROWS:
                tv = (t.get("M2_columns_per_row") or {}).get(row, {}).get(k)
                if tv is not None and sorted(tv) != out["M2_columns_per_row"][row][k]:
                    diff.append((f"M2 {row}", out["M2_columns_per_row"][row][k], tv))
        print("сверка с tensor.json:", "расхождений нет" if not diff else f"расхождений {len(diff)}")
        for d in diff:
            print("  ", d[0], "| пересчёт:", json.dumps(d[1], ensure_ascii=False), "| tensor.json:",
                  json.dumps(d[2], ensure_ascii=False))


if __name__ == "__main__":
    main()
