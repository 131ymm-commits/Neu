"""Перемены из changes.py: полный прогон — правда, затем каждый инструмент запускается по-настоящему и говорит, всё ли в порядке.

situations.py ПРОГРАММА ДОГОВОРЫ-ПО-ОПРЕДЕЛЕНИЯМ ИТОГ.jsonl ЧАСТЬ ВСЕГО
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from changes import CHANGES, Change, make
from checks import RULES, check_name, ended, piece_of, report
from stand import Stand, must, sh


def nextest(stand: Stand, chosen: list[str] | None) -> dict:
    """Прогнать выбранное; пустой список слов — всё, None — ничего."""
    if chosen is None:
        return {"ok": True, "ran": [], "why": ""}
    report(stand.home).unlink(missing_ok=True)
    return judged(stand, sh("cargo", "nextest", "run", "--color", "never", *chosen, cwd=stand.home))


def judged(stand: Stand, run) -> dict:
    ends = ended(stand.home) or {}
    lines = (run.stdout + run.stderr).splitlines()
    why = [line.strip() for line in lines if re.search(r"^error|could not compile|FAIL \[|TIMEOUT|no tests to run", line.strip())]
    return {"ok": run.returncode == 0, "ran": sorted(ends), "why": "" if run.returncode == 0 else "; ".join(why)[:600]}


def affected(stand: Stand) -> dict:
    report(stand.home).unlink(missing_ok=True)
    return judged(stand, sh("cargo", "affected", "run", cwd=stand.home))


def impact(stand: Stand) -> dict:
    chosen = stand.impact()
    return nextest(stand, ["-E", chosen] if chosen else None)


def assay(stand: Stand) -> dict:
    """Устаревшие свидетельства получить заново, затем спросить ворота. Смотрим только на строки о проверках."""
    stale = stand.stale()
    failed = [piece for piece, modules in stale.items() if not stand.attest(piece, modules)]
    gate = json.loads(sh("assay", "gate", "--json", cwd=stand.home).stdout)
    bad = [row for row in gate["rows"] if row["predicate"] == "tests-pass" and row["status"] != "ok"]
    why = [f"не прошли: {' '.join(failed)}"] * bool(failed) + sorted({f"{row['status']}: {row['note']}" for row in bad})
    also = sorted({row["predicate"] for row in gate["rows"] if row["predicate"] != "tests-pass" and row["status"] != "ok"})
    return {"ok": not failed and not bad, "ran": sorted(c for c in stand.checks if piece_of(c) in stale), "why": "; ".join(why)[:600], "also": also}


def hashloom(stand: Stand, mode: str) -> dict:
    root = stand.items if mode == "items" else stand.home
    indexed = stand.hashloom(mode, "index")
    run = stand.hashloom(mode, "verify", *stand.contracts(root))
    if not run.stdout:
        return {"ok": False, "ran": [], "why": (indexed.stderr + run.stderr).strip()[:600]}
    results = json.loads(run.stdout)["results"]
    ran = {check for one in results if one.get("status") in ("pass", "fail") for check in checks_of(stand, mode, one["name"])}
    why = [f"{one['name']}: {one.get('status')} {one.get('error') or one.get('summary')}" for one in results if one.get("status") not in ("pass", "cached-pass")]
    return {"ok": run.returncode == 0, "ran": sorted(ran), "why": "; ".join(why)[:600]}


def checks_of(stand: Stand, mode: str, name: str) -> set[str]:
    if mode == "pieces":
        return {check for check in stand.checks if piece_of(check) == name}
    return {check_name(node) for node in stand.promise(stand.items, name)["tests"]}


def signature(stand: Stand) -> dict:
    """cargo-public-api: та же ли подпись у каждого куска. Проверок не выбирает, это сторож обещания."""
    now = signatures(stand)
    other = sorted(piece for piece, text in stand.signatures.items() if now.get(piece) != text)
    return {"ok": not other, "ran": [], "why": f"другая подпись: {' '.join(other)}" if other else ""}


def signatures(stand: Stand) -> dict[str, str]:
    """Подпись каждого куска словами cargo-public-api; кусок, который не собирается, — пустая."""
    said = {}
    for piece in (path.name for path in sorted((stand.home / "pieces").iterdir())):
        built = sh("env", "RUSTC_BOOTSTRAP=1", "cargo", "rustdoc", "-q", "-p", piece, "--lib", "--target-dir", "target/signature",
                   "--", "-Zunstable-options", "--output-format", "json", cwd=stand.home)
        run = sh("cargo", "public-api", "--rustdoc-json", f"target/signature/doc/{piece}.json", cwd=stand.home)
        said[piece] = run.stdout if built.returncode == 0 and run.returncode == 0 else ""
    return said


TOOLS = {**{who: lambda stand, who=who: nextest(stand, stand.rule(who)) for who in RULES}, "affected": affected, "impact": impact, "assay": assay,
         "items": lambda stand: hashloom(stand, "items"), "pieces": lambda stand: hashloom(stand, "pieces"), "signature": signature}


def unbuilt(stand: Stand) -> list[str]:
    said = sh("cargo", "check", "--workspace", "--tests", "--keep-going", cwd=stand.home).stderr
    return sorted(set(re.findall(r"could not compile `(\w+)`", said)))


def prepare(program: Path, items: Path) -> Stand:
    stand = Stand(program, items, Path("/scratch"))
    print("подготовка, с:", stand.prepare(), flush=True)
    stand.signatures = signatures(stand)
    print("строк в подписях:", {piece: text.count("\n") for piece, text in stand.signatures.items()}, flush=True)
    if not all(stand.signatures.values()):
        raise SystemExit("cargo-public-api не снял подпись")
    return stand


def attempt(stand: Stand, change: Change) -> dict:
    """Внести перемену, узнать правду, запустить каждый инструмент, вернуть всё как было."""
    make(change, stand.home, stand.items)
    ends, shaky = stand.truth_twice()
    row = {"name": change.name, "kind": change.kind, "what": change.what, "changed": stand.changed(), "built": ends is not None, "shaky": shaky,
           "failed": sorted(name for name, good in (ends or {}).items() if not good),
           "lost": sorted(set(stand.checks) - set(ends or stand.checks)), "new": sorted(set(ends or ()) - set(stand.checks)),
           "broken": [] if ends is not None else unbuilt(stand), "says": {}}
    for who, tool in TOOLS.items():
        start = time.time()
        row["says"][who] = {**tool(stand), "seconds": round(time.time() - start, 1)}
    print(f"{change.kind:10} {change.name:30}", "не собирается" if not row["built"] else f"упало {len(row['failed'])}",
          {who: ("в порядке" if said["ok"] else "ЗАМЕТИЛ") + f" {len(said['ran'])}" for who, said in row["says"].items()}, flush=True)
    stand.reset()
    return row


def main() -> None:
    program, items, out, part, parts = sys.argv[1:]
    stand = prepare(Path(program), Path(items))
    Path(out).with_name("signatures.json").write_text(json.dumps(stand.signatures, ensure_ascii=False, indent=1))
    with open(out, "w") as file:
        for number, change in enumerate(CHANGES):
            if number % int(parts) == int(part) - 1:
                print(json.dumps(attempt(stand, change), ensure_ascii=False), file=file, flush=True)
    must(sh("git", "diff", "--quiet", cwd=stand.home))
    print("готово", flush=True)


if __name__ == "__main__":
    main()
