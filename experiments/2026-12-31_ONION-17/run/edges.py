"""Полнота графа Assay на настоящих программах: какую долю связей между пакетами он видит.

edges.py ПАПКА_С_ПРОГРАММАМИ ИТОГ.json
Правда — Cargo: опоры внутри рабочей папки, которые хоть раз названы в исходниках того, кто на них опирается (`имя::`, `use имя;`).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def crates_of(root: Path) -> dict[str, dict]:
    """Папка пакета → имя, имя в коде, опоры внутри программы: (папка опоры, имя в коде)."""
    run = subprocess.run(["cargo", "metadata", "--no-deps", "--offline", "--format-version", "1"], cwd=root, capture_output=True, text=True)
    if run.returncode:
        raise ValueError(run.stderr.strip().splitlines()[-1][:300])
    crates = {}
    for package in json.loads(run.stdout)["packages"]:
        lib = next((t["name"] for t in package["targets"] if {"lib", "rlib", "proc-macro", "cdylib", "staticlib", "dylib"} & set(t["kind"])), "")
        crates[folder(root, package["manifest_path"])] = {"name": package["name"], "lib": lib.replace("-", "_"), "deps": package["dependencies"]}
    for crate in crates.values():
        crate["needs"] = {folder(root, dep["path"] + "/Cargo.toml"): (dep["rename"] or "").replace("-", "_") for dep in crate["deps"] if dep.get("path")}
        crate["needs"] = {place: rename or crates[place]["lib"] for place, rename in crate["needs"].items() if place in crates and crates[place]["lib"]}
    return crates


def folder(root: Path, manifest: str) -> str:
    return os.path.relpath(os.path.dirname(os.path.realpath(manifest)), os.path.realpath(root))


def owner(path: str, crates: dict) -> str | None:
    """Самый глубокий пакет, в папке которого лежит файл."""
    parts = path.split("/")[:-1]
    while parts:
        if "/".join(parts) in crates:
            return "/".join(parts)
        parts.pop()
    return "." if "." in crates else None


def dependents(edges: set[tuple[str, str]], crate: str) -> set[str]:
    """Все, кто стоит на куске, с дальними."""
    found, ask = set(), [crate]
    while ask:
        low = ask.pop()
        for high, need in edges:
            if need == low and high not in found and high != crate:
                found.add(high)
                ask.append(high)
    return found


def measure(root: Path) -> dict:
    crates = crates_of(root)
    subprocess.run(["assay", "init", "--depth", "4"], cwd=root, capture_output=True, text=True, check=True, timeout=1200)
    files = json.loads((root / "assay.json").read_text())["files"]
    text: dict[str, str] = {}
    listed = subprocess.run(["git", "ls-files", "-z", "*.rs"], cwd=root, capture_output=True, text=True, check=True).stdout  # Assay часть папок пропускает
    for path in listed.split("\0"):
        if (root / path).is_file() and (crate := owner(path, crates)):
            text[crate] = text.get(crate, "") + re.sub(r"//[^\n]*", "", (root / path).read_text(errors="replace"))
    declared = {(high, low, name) for high, crate in crates.items() for low, name in crate["needs"].items() if low != high}
    used = {(high, low) for high, low, name in declared if re.search(rf"\b{re.escape(name)}\s*(::|;|as\b)", text.get(high, ""))}
    seen = {(owner(path, crates), owner(target, crates)) for path, about in files.items() if about["lang"] == "rust" for target in about["imports"]}
    seen = {(high, low) for high, low in seen if high and low and high != low}
    alike = {place for place, crate in crates.items() if os.path.basename(place).replace("-", "_") == crate["lib"]}
    lost = [low for low in crates if dependents(used, low) - dependents(seen, low)]
    leaned = [low for low in crates if dependents(used, low)]
    return {
        "пакетов": len(crates), "связей записано": len(declared), "связей в деле": len(used), "Assay видит": len(used & seen),
        "полнота, %": round(100 * len(used & seen) / len(used), 1),
        "папка названа как пакет": [len({e for e in used if e[1] in alike}), len({e for e in used & seen if e[1] in alike})],
        "папка названа иначе": [len({e for e in used if e[1] not in alike}), len({e for e in used & seen if e[1] not in alike})],
        "лишние связи": len(seen - {(high, low) for high, low, _ in declared}),
        "опорных пакетов": len(leaned), "у скольких потерян хоть один, кого надо перепроверить": len(lost),
        "потерянные": sorted(f"{high} → {low}" for high, low in used - seen)[:400],
    }


def attempt(root: Path) -> dict:
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()
    try:
        return {"ревизия": commit, **measure(root)}
    except (ValueError, subprocess.SubprocessError) as error:
        return {"ревизия": commit, "не вышло": str(error)}


def main() -> None:
    folder_, out = Path(sys.argv[1]), Path(sys.argv[2])
    roots, result = sorted(path for path in folder_.iterdir() if path.is_dir()), {}
    with ThreadPoolExecutor(4) as pool:
        for root, said in zip(roots, pool.map(attempt, roots)):
            result[root.name] = said
            out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
            print(root.name, {key: value for key, value in said.items() if key != "потерянные"}, flush=True)


if __name__ == "__main__":
    main()
