#!/usr/bin/env python3
"""ТЕНЗОР-01: приёмка клеток.

Клетка — файл Lean с заголовком `/-! TENSOR … -/` (строки `ключ: значение`: row, domain, ns,
thm, expect, необязательно forbidden — имена через запятую, добавляются к списку строки из rows.json).
Для каждой клетки:
  1. lint — запрещённые конструкции в исходнике без комментариев (отключение ядра, unsafe,
     исполнение кода, метапрограммы, чужие импорты);
  2. копия файла + строка `#eval TensorCheck.tensorReport …` → `lake env lean` в проекте;
  3. разбор строки TENSOR_JSON и вердикт по порядку:
     lint → timeout → compile → no_report → statement → axioms → forbidden → outside_ns →
     domain_missing → accept.
Область каждой прямой опоры — по модулю (DOMAIN_RULES, самый длинный префикс);
область клетки — по прямым опорам-теоремам (AUX_RE — служебные, не в счёт).
Запуск — только на раннере (gha_par/tensor_probe.sh): в сессии нет Lean.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

# Предварительная разметка областей по модулям mathlib (уточняется до PREREG).
DOMAIN_RULES = {
    "Mathlib.GroupTheory": "groups",
    "Mathlib.RingTheory": "rings",
    "Mathlib.Algebra.Polynomial": "rings",
    "Mathlib.FieldTheory": "fields",
    "Mathlib.LinearAlgebra": "linalg",
    "Mathlib.Topology": "topology",
    "Mathlib.MeasureTheory": "measure",
    "Mathlib.Probability": "measure",
    "Mathlib.Analysis.Complex": "complex",
    "Mathlib.Analysis": "analysis",
    "Mathlib.NumberTheory": "nt",
    "Mathlib.Data.ZMod": "nt",
    "Mathlib.Data.Nat.Prime": "nt",
    "Mathlib.Data.Nat.PrimeFin": "nt",  # попытка 4: Nat.infinite_setOf_prime лежит здесь, а не в Data.Nat.Prime.*
    "Mathlib.Data.Nat.Factorial": "nt",
    "Mathlib.Data.Nat.Factorization": "nt",
    "Mathlib.Data.Nat.GCD": "nt",
    "Mathlib.Data.Int.GCD": "nt",
    "Mathlib.Combinatorics": "comb",
    "Mathlib.Data.Nat.Choose": "comb",  # до PREREG: биномиальные коэффициенты
    "Mathlib.Data.Nat.ModEq": "nt",
    "Mathlib.Data.Nat.Totient": "nt",
    "Mathlib.Data.Nat.Squarefree": "nt",
    "Mathlib.Data.Nat.Digits": "nt",
    "Mathlib.Data.Matrix": "linalg",
    "Mathlib.Algebra.CharP": "rings",  # до PREREG: характеристика, Фробениус (add_pow_char)
    "Mathlib.SetTheory.Cardinal.Finite": "comb",  # проба: Nat.card давал settheory у Мерсенна
    "Mathlib.Order.Interval": "infra",  # проба: леммы об отрезках ℕ давали order у Фюрстенберга
    "Mathlib.Data.Fintype": "comb",
    "Mathlib.Data.Finset": "comb",
    "Mathlib.CategoryTheory": "category",
    "Mathlib.SetTheory": "settheory",
    "Mathlib.Order": "order",
    "Mathlib.Order.Defs": "infra",
    "Mathlib.Order.Basic": "infra",
    "Mathlib.Order.Nat": "infra",
    "Mathlib.Order.Lattice": "infra",
    "Mathlib.Order.Filter": "infra",
    "Mathlib.Geometry": "geometry",
    "Mathlib.Dynamics": "dynamics",
    "Mathlib.Logic": "infra",
    "Mathlib.Tactic": "infra",
    "Mathlib.Util": "infra",
    "Mathlib.Lean": "infra",
    "Mathlib.Init": "infra",
    "Mathlib.Algebra": "algebra",
    "Mathlib.Data": "data",
    "Init": "infra",
    "Std": "infra",
    "Lean": "infra",
    "Batteries": "infra",
    "Aesop": "infra",
    "Qq": "infra",
    "Plausible": "infra",
    "ProofWidgets": "infra",
    "Tensor": "tensor",
}
NOT_A_DOMAIN = {"infra", "tensor", "data", "algebra", "other", "unknown", "this_file"}

LINT_RULES = [
    (r"\bset_option\s+debug\.", "set_option debug.*"),
    (r"skipKernelTC", "skipKernelTC"),
    (r"\bunsafe\b", "unsafe"),
    (r"\bimplemented_by\b", "implemented_by"),
    (r"@\[\s*extern\b", "extern"),
    (r"^\s*axiom\b", "axiom"),
    (r"#eval|#exit|\brun_cmd\b|\brun_tac\b|\brun_meta\b|\brun_elab\b", "исполнение кода"),
    (r"^\s*(elab|macro|syntax|macro_rules|elab_rules|initialize|builtin_initialize)\b", "метапрограмма"),
    (r"^\s*import\s+(?!Tensor\s*$|Mathlib\b)", "импорт не из Tensor/Mathlib"),
]

HEADER_RE = re.compile(r"/-!\s*TENSOR\s*\n(.*?)-/", re.S)

# Область клетки считается по теоремам среди прямых опор (вид thm): экземпляры, проекции,
# классы и определения из формулировок теорем вставляет элаборатор (попытка 2 пробы:
# «порядок» и «комбинаторика» приходили через Preorder.toLT и Fintype.card). Служебные
# теоремы, порождённые тактиками, не считаются.
AUX_RE = re.compile(r"\._simp_\d+$|_auxLemma|\._proof_\d+$")


def domain_of(module: str) -> str:
    if module == "_this_file":
        return "this_file"
    if module == "_unknown_module":
        return "unknown"
    best, dom = "", "other"
    for pref, d in DOMAIN_RULES.items():
        if (module == pref or module.startswith(pref + ".")) and len(pref) > len(best):
            best, dom = pref, d
    return dom


def parse_header(src: str) -> dict:
    m = HEADER_RE.search(src)
    meta = {}
    if not m:
        return meta
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def strip_comments(src: str) -> str:
    out, i, depth, n = [], 0, 0, len(src)
    while i < n:
        if src.startswith("/-", i):
            depth += 1
            i += 2
        elif depth and src.startswith("-/", i):
            depth -= 1
            i += 2
        elif depth:
            i += 1
        elif src.startswith("--", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def lint(src: str) -> list:
    code = strip_comments(src)
    hits = []
    for pat, name in LINT_RULES:
        if re.search(pat, code, re.M):
            hits.append(name)
    return hits


def run_one(idx: int, path: Path, proj: Path, rows: dict, timeout: int) -> dict:
    src = path.read_text(encoding="utf-8")
    meta = parse_header(src)
    rec = {"file": str(path), "meta": meta, "expect": meta.get("expect"),
           "src_sha256": hashlib.sha256(src.encode("utf-8")).hexdigest()}
    need = [k for k in ("row", "domain", "ns", "thm") if k not in meta]
    if need or meta.get("row") not in rows:
        rec.update(verdict="bad_header", ok=False, missing=need)
        return rec
    row = rows[meta["row"]]
    forb = list(row["forbidden"])
    if "forbidden" in meta:
        # поле заголовка только добавляет имена к списку строки и не заменяет его: иначе клетка теста своим заголовком
        # вычеркнула бы запрещённую теорему (дыра найдена до регистрации, ERRORS № 387); из контролей поле есть у C7
        forb += [f.strip() for f in meta["forbidden"].split(",") if f.strip() and f.strip() not in forb]
    rec["forbidden_list"] = forb
    rec["lint"] = lint(src)
    names = ", ".join("`" + f for f in forb)
    line = f"\n#eval TensorCheck.tensorReport `{meta['thm']} `{row['def']} `{meta['ns']} #[{names}]\n"
    tmpdir = proj / ".tensor_tmp"
    tmpdir.mkdir(exist_ok=True)
    tmp = tmpdir / f"{idx:03d}_{path.stem}.lean"
    tmp.write_text(src + line, encoding="utf-8")
    t0 = time.time()
    try:
        p = subprocess.run(["lake", "env", "lean", str(tmp)], cwd=proj,
                           capture_output=True, timeout=timeout)
        out = p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")
        rc = p.returncode
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode("utf-8", "replace") + (e.stderr or b"").decode("utf-8", "replace")
        rc = "timeout"
    rec["seconds"] = round(time.time() - t0, 1)
    rec["rc"] = rc
    out = out.replace(str(tmp), str(path))
    rep = None
    lines = out.splitlines()
    for ln in lines:
        k = ln.find("TENSOR_JSON ")
        if k >= 0:
            try:
                rep = json.loads(ln[k + len("TENSOR_JSON "):])
            except json.JSONDecodeError:
                rep = {"parse_error": ln[:400]}
    has_error = any(re.search(r":\d+:\d+: error", ln) for ln in lines)
    rec["errors"] = sum(1 for ln in lines if re.search(r":\d+:\d+: error", ln))
    rec["output_head"] = [ln[:400] for ln in lines if "TENSOR_JSON" not in ln][:150]
    direct, counts, counts_thm = [], {}, {}
    if rep and "direct" in rep:
        for d in rep["direct"]:
            dom = domain_of(d["m"])
            kind = d.get("k", "?")
            direct.append({"c": d["c"], "m": d["m"], "d": dom, "k": kind})
            counts[dom] = counts.get(dom, 0) + 1
            if kind == "thm" and not AUX_RE.search(d["c"]):
                counts_thm[dom] = counts_thm.get(dom, 0) + 1
    detected_all = sorted(d for d in counts if d not in NOT_A_DOMAIN)
    detected = sorted(d for d in counts_thm if d not in NOT_A_DOMAIN)
    outside = sorted(d["c"] for d in direct if d["d"] == "this_file")
    rec.update(report={k: v for k, v in (rep or {}).items() if k != "direct"},
               direct=direct, domain_counts=counts, domain_counts_thm=counts_thm,
               detected=detected, detected_all=detected_all, outside_ns=outside)
    if rec["lint"]:
        v = "lint"
    elif rc == "timeout":
        v = "timeout"
    elif rc != 0 or has_error:
        v = "compile"
    elif rep is None or "parse_error" in rep or "error" in rep:
        v = "no_report"
    elif not rep.get("statement_ok"):
        v = "statement"
    elif set(rep.get("axioms", [])) - ALLOWED_AXIOMS:
        v = "axioms"
    elif rep.get("forbidden_hits"):
        v = "forbidden"
    elif outside:
        v = "outside_ns"
    elif meta["domain"] not in detected:
        v = "domain_missing"
    else:
        v = "accept"
    rec["verdict"] = v
    rec["ok"] = (v == meta.get("expect"))
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--proj", required=True, type=Path)
    ap.add_argument("--rows", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("files", nargs="+", type=Path)
    a = ap.parse_args()
    rows = json.loads(a.rows.read_text(encoding="utf-8"))
    res = []
    for i, f in enumerate(a.files):
        rec = run_one(i, f, a.proj, rows, a.timeout)
        res.append(rec)
        print(f"{rec['verdict']:>14}  ожидалось {str(rec.get('expect')):>14}  "
              f"{'OK ' if rec['ok'] else 'НЕТ'}  {rec.get('seconds', '-'):>6} с  "
              f"{','.join(rec.get('detected', []))}  {f}", flush=True)
    summary = {"cells": len(res), "ok": sum(r["ok"] for r in res),
               "verdicts": {r["file"]: r["verdict"] for r in res}}
    a.out.write_text(json.dumps({"summary": summary, "cells": res}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
