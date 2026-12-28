"""ONION-10, † сверх плана: сколько весит та же база до «печати» — исходный текст пакетов, из которых собрана химера. Вызывается из build.py many … +text (исходники скачивает cargo, нужна сеть).
Пакеты — только из списка сборки под Linux. У пакета берётся всё, кроме папок с проверками, примерами и описаниями и кроме других пакетов внутри него; проверки внутри src остаются, а из библиотеки языка взято и то, что не понадобилось. Так что текста здесь скорее больше, чем нужно."""
import json, os, subprocess
from pathlib import Path
from measure import belongs
ASIDE = {"tests", "benches", "examples", "docs", "doc", "fuzz", "target"}; NATIVE = {".c", ".h", ".cc", ".cpp", ".hpp", ".s", ".S", ".asm", ".inc", ".pl"}; LANGUAGE = ("core", "alloc", "std", "stdarch", "portable-simd", "panic_unwind", "unwind", "backtrace", "compiler-builtins")

def files(root, every=frozenset()):
    """Файлы пакета; every — папки всех пакетов."""
    for at, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d[0] != "." and d not in ASIDE and Path(at, d) not in every); yield from (f for n in sorted(names) if not (f := Path(at, n)).is_symlink())
def kind(f): return "Rust" if f.suffix == ".rs" else "C и ассемблер" if f.suffix in NATIVE else "прочее"
def packed(some, spot):
    """Сжатый размер файлов, сложенных подряд."""
    with open(spot, "wb") as out:
        p = subprocess.Popen(["xz", "-9", "-T4", "-c"], stdin=subprocess.PIPE, stdout=out)
        for f in some: p.stdin.write(f.read_bytes())
        p.stdin.close(); assert p.wait() == 0
    return spot.stat().st_size
def count(packages, wanted, spot, library=None):
    """packages — ответ cargo metadata; wanted — «имя версия» собранных; library — исходники самого языка."""
    dirs = {p["id"]: Path(p["manifest_path"]).parent for p in packages}; every = set(dirs.values()); mine = [p for p in packages if f'{p["name"]} {p["version"]}' in wanted]; whose = [(belongs(p), f'{p["name"]} {p["version"]}', files(dirs[p["id"]], every)) for p in mine]
    if library: whose += [("сам язык", "сам язык", files(library / n)) for n in LANGUAGE]
    size, each, lists = {}, {}, {}
    for who, which, some in whose:
        for f in some: k, b = kind(f), f.stat().st_size; size.setdefault(who, {}).setdefault(k, [0, 0]); size[who][k][0] += 1; size[who][k][1] += b; each.setdefault(which, {}).setdefault(k, 0); each[which][k] += b; lists.setdefault(k, []).append(f)
    text = lists.get("Rust", []) + lists.get("C и ассемблер", [])
    return {"пакетов": len(mine), "не нашлось": sorted(wanted - {f'{p["name"]} {p["version"]}' for p in mine}), "чей → вид → [файлов, байт]": size, "исходники языка": bool(library), "пакет → вид → байт": each,
            "сжато xz -9, байт": {"Rust": packed(lists.get("Rust", []), spot), "Rust, C и ассемблер": packed(text, spot), "всё": packed(text + lists.get("прочее", []), spot)}}
def language(run):
    """Исходники самого языка; нет — None."""
    run("rustup", "component", "add", "rust-src", ok=False); at = Path(run("rustc", "--print", "sysroot")[1].strip()) / "lib/rustlib/src/rust/library"; return at if (at / "core/src").exists() else None
