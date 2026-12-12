#!/usr/bin/env python3
"""ТЕНЗОР-01: мутанты удаления — проверка существенности заявленной области клетки (К1).

Для каждой принятой клетки с заявленной областью D берутся прямые опоры-теоремы области D (поле `direct`
в results.json run_cells.py: k == "thm", d == D, без служебных имён). Строка исходника, где встречается
короткое имя такой опоры (последняя компонента имени, целым словом, вне заголовка и строк-комментариев), —
кандидат. Мутант = клетка без одной строки-кандидата; при двух и более кандидатах — ещё мутант без всех
сразу. Мутанты прогоняет run_cells.py; вердикт мутанта читается так:
  accept          — строка лишняя, область D осталась в других строках;
  domain_missing  — без строки клетка верна и области D нет: опора D в этой клетке вынимается (декоративна);
  иное            — строка нужна или её удаление ломает синтаксис.
Направление: проверка находит только опоры, стоящие на своих строках, которые можно вынуть без поломки
синтаксиса; опоры из наборов simp и опоры внутри многострочных термов не проверяются (список «untestable»).
Поэтому доля «декоративных» — нижняя граница (контроли C3c и C9 пилота — попытка 8, PROBE.md).

  python3 mutants.py make --results R.json --proj W --out DIR      # мутанты и DIR/manifest.json
  python3 mutants.py classify --manifest DIR/manifest.json --results M.json --out K1.json
Запуск make и прогон мутантов — на раннере (в сессии нет Lean); classify — где угодно.
"""
import argparse
import json
import re
import sys
from pathlib import Path

AUX_RE = re.compile(r"\._simp_\d+$|_auxLemma|\._proof_\d+$")
HEADER_RE = re.compile(r"/-!\s*TENSOR\s*\n.*?-/", re.S)


def header_span(src: str):
    m = HEADER_RE.search(src)
    if not m:
        return (0, 0)
    first = src[:m.start()].count("\n") + 1
    last = src[:m.end()].count("\n") + 1
    return (first, last)


def candidate_lines(src: str, short: str):
    h0, h1 = header_span(src)
    # имя с квалификатором (`Nat.minFac_prime`) и через точку (`hp.one_lt`) тоже считается (попытка 8: с точкой в
    # запрете слева клетки, где все опоры записаны полными именами, выходили «непроверяемыми»); лишняя строка-кандидат
    # ложной пометки не даёт: пометка требует принятой клетки без опоры области
    pat = re.compile(r"(?<![\w'])" + re.escape(short) + r"(?![\w'])")
    out = []
    for i, line in enumerate(src.splitlines(), start=1):
        if h0 <= i <= h1:
            continue
        if line.strip().startswith("--"):
            continue
        if pat.search(line):
            out.append(i)
    return out


def make(a) -> int:
    res = json.loads(Path(a.results).read_text(encoding="utf-8"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"cells": [], "mutants": []}
    for rec in res["cells"]:
        if rec.get("verdict") != "accept":
            continue
        f = Path(a.proj) / rec["file"]
        src = f.read_text(encoding="utf-8")
        dom = rec["meta"]["domain"]
        refs = sorted({d["c"] for d in rec.get("direct", [])
                       if d.get("k") == "thm" and d.get("d") == dom and not AUX_RE.search(d["c"])})
        lines, untestable = {}, []
        for c in refs:
            short = c.split(".")[-1]
            ls = candidate_lines(src, short)
            if ls:
                for ln in ls:
                    lines.setdefault(ln, []).append(c)
            else:
                untestable.append(c)
        stem = rec["file"].replace("/", "__").removesuffix(".lean")
        cell = {"cell": rec["file"], "domain": dom, "refs": refs, "untestable": untestable,
                "lines": sorted(lines), "mutants": []}
        src_lines = src.splitlines(keepends=True)
        variants = [([ln], f"del{ln}") for ln in sorted(lines)]
        if len(lines) >= 2:
            variants.append((sorted(lines), "delall"))
        for drop, tag in variants:
            body = "".join(l for i, l in enumerate(src_lines, start=1) if i not in drop)
            name = f"{stem}__{tag}.lean"
            (out / name).write_text(body, encoding="utf-8")
            m = {"mutant": str(out / name), "cell": rec["file"], "domain": dom, "drop": drop,
                 "refs": sorted({c for ln in drop for c in lines[ln]})}
            manifest["mutants"].append(m)
            cell["mutants"].append(name)
        manifest["cells"].append(cell)
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"принятых клеток: {len(manifest['cells'])}, мутантов: {len(manifest['mutants'])}, "
          f"клеток без проверяемых строк: {sum(1 for c in manifest['cells'] if not c['lines'])}")
    return 0


def classify(a) -> int:
    man = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    res = json.loads(Path(a.results).read_text(encoding="utf-8"))
    by_name = {Path(r["file"]).name: r for r in res["cells"]}
    cells = []
    for c in man["cells"]:
        rows = []
        for name in c["mutants"]:
            r = by_name.get(name)
            v = r["verdict"] if r else "нет_результата"
            kind = {"accept": "лишняя_строка", "domain_missing": "декоративна"}.get(v, "нужна_или_синтаксис")
            if v == "нет_результата":
                kind = "нет_результата"
            rows.append({"mutant": name, "verdict": v, "kind": kind,
                         "detected": r.get("detected", []) if r else []})
        flag = any(x["kind"] == "декоративна" for x in rows)
        cells.append({"cell": c["cell"], "domain": c["domain"], "testable_lines": len(c["lines"]),
                      "untestable_refs": c["untestable"], "mutants": rows, "decorative": flag,
                      "testable": bool(c["lines"])})
    summary = {"accepted_cells": len(cells),
               "testable_cells": sum(1 for c in cells if c["testable"]),
               "decorative_cells": sum(1 for c in cells if c["decorative"]),
               "mutants": sum(len(c["mutants"]) for c in cells),
               "missing_results": sum(1 for c in cells for m in c["mutants"] if m["kind"] == "нет_результата")}
    Path(a.out).write_text(json.dumps({"summary": summary, "cells": cells}, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--results", required=True)
    m.add_argument("--proj", required=True)
    m.add_argument("--out", required=True)
    c = sub.add_parser("classify")
    c.add_argument("--manifest", required=True)
    c.add_argument("--results", required=True)
    c.add_argument("--out", required=True)
    a = ap.parse_args()
    return make(a) if a.cmd == "make" else classify(a)


if __name__ == "__main__":
    sys.exit(main())
