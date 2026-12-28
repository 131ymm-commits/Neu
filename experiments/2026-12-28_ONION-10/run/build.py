"""ONION-10: сборка (внутри контейнера, с сетью).
  python3 -B build.py one КЛОН            ветвь Р: программа в своей папке, со своим списком версий; и её собственные проверки в архиве nextest
  python3 -B build.py tree КЛОН           только дерево программы — судье: её собственные проверки читают из него образцы
  python3 -B build.py cause КЛОН ПЕРЕМЕНА… проверка причины: та же раздельная программа, но в её списке чужой пакет другой версии («пакет=версия») или с лишним признаком («пакет+признак+признак»)
  python3 -B build.py many КЛОН… [+lto]   ветви Х и О: химера и те же программы по одной из общей базы; ещё два вида последнего шага — закреплённые адреса и слияние одинакового кода;
                                          +lto — вместо этого одна сборка со сквозной оптимизацией, как у издателя; +list — только общий список версий, без сборки;
                                          +check — список и одна проверка компилятором, без сборки: все ошибки сразу и быстрее;
                                          +text — список и вес исходного текста (texts.py), без сборки;
                                          +common — в общем списке не самая новая версия пакета, а та, с которой собрано больше всего программ
                                          +own    — программам из own.json — свои копии спорных пакетов (own.py)
Рабочая папка /work, вывод /out, кеш /cache (в кеш — готовые файлы без таблицы имён)."""
import json, os, shutil, subprocess, sys, time, tomllib
from pathlib import Path
import tree as T
WORK, OUT, CACHE = (Path(os.environ.get(k, v)) for k, v in (("WORK", "/work"), ("OUT", "/out"), ("CACHE", "/cache")))
start, answer = time.time(), {}
def save(name): answer["минут всего"] = round((time.time() - start) / 60, 1); (OUT / f"{name}.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n")

def make(cwd, *args, env=None, minutes=320, cmd=("build",)):
    """cargo build --release; ошибки — целиком. Ответ: код, минуты, сколько кусков собрано, ошибки (место → текст), конец вывода."""
    began = time.time(); log = open(WORK / "cargo.log", "w")
    try: p = subprocess.run(["cargo", *cmd, "--release", "--message-format", "json", *args], cwd=cwd, env={**T.ENV, **(env or {})}, stdout=subprocess.PIPE, stderr=log, text=True, errors="replace", timeout=minutes * 60); code, text = p.returncode, p.stdout
    except subprocess.TimeoutExpired as e: code, text = -1, e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
    bad, built = {}, 0
    for line in text.splitlines():
        if line.startswith('{"reason":"compiler-artifact"'): built += '"fresh":false' in line
        if line.startswith('{"reason":"compiler-message"') and '"level":"error"' in line:
            it = json.loads(line); m = it["message"]; at = next((s for s in m["spans"] if s["is_primary"]), None)
            if m["level"] == "error" and not m["message"].startswith("aborting due"): bad.setdefault(f'{it["package_id"].split("/")[-1]}: ' + (f'{at["file_name"]}:{at["line_start"]}' if at else "без места"), m["rendered"][:4000])
    tail = [l for l in (WORK / "cargo.log").read_text(errors="replace").splitlines() if l.strip()][-12:]
    return {"код": code, "минут": round((time.time() - began) / 60, 1), "кусков собрано": built, "ошибок": len(bad), **({"конец": [l[:300] for l in tail]} if code else {})}, bad
def errors(bad, name): (OUT / f"{name}.txt").write_text("".join(f"##### {k}\n{v}\n" for k, v in bad.items())) if bad else None
def bare(a, b): b.parent.mkdir(parents=True, exist_ok=True); T.run("strip", "-s", "-o", b, a); return b.stat().st_size

def one(name):
    trees = T.Trees(WORK); d = trees.tree(name); app = f"{name}-cli"; answer.update({"программа": name, "дерево": trees.notes}); (CACHE / "p").mkdir(parents=True, exist_ok=True); save("one")
    trees.settle(name); (OUT / "pieces.json").write_text(json.dumps(trees.pieces(d, "-p", app), ensure_ascii=False, indent=0) + "\n"); answer["пакетов в списке"] = (d / "Cargo.lock").read_text().count("[[package]]")
    answer["сборка"], bad = make(d, "-p", app); errors(bad, "errors"); save("one")
    if answer["сборка"]["код"]: return 1
    file = d / f"target/release/{app}"; answer["размер"] = {"с таблицей имён": file.stat().st_size, "без неё": bare(file, CACHE / "p" / app)}; save("one")
    began = time.time(); code, text = T.run("cargo", "nextest", "archive", "--release", "-p", app, "--archive-file", CACHE / "tests.tar.zst", cwd=d, minutes=250, ok=False)
    answer["проверки"] = {"код": code, "минут": round((time.time() - began) / 60, 1), "архив, байт": (CACHE / "tests.tar.zst").stat().st_size if not code else None, **({"конец": text.splitlines()[-15:]} if code else {})}; save("one"); (CACHE / ".save").touch()
    return 0

def cause(name, *moves):
    """Ответит как химера — причина названа верно. Готовый файл кладётся как ещё один вид химеры — «причина». Лишний признак включает пустой пакет-посредник: дважды один пакет под разными именами cargo не берёт."""
    trees = T.Trees(WORK); d = trees.tree(name); app = f"{name}-cli"; trees.settle(name); lock = d / "Cargo.lock"; packs = lambda: tomllib.loads(lock.read_text())["package"]; short = lambda: {(p["name"], p["version"]) for p in packs()}; before, more = short(), ""
    for move in moves:
        if "=" in move:
            n, v = move.split("="); (old,) = [p for p in packs() if p["name"] == n and T.L.room(T.L.number(p["version"])) == T.L.room(T.L.number(v))]; T.run("cargo", "update", "-p", f"{n}@{old['version']}", "--precise", v, cwd=d)
        else:
            n, *signs = move.split("+"); p = max((p for p in packs() if p["name"] == n), key=lambda p: T.L.number(p["version"])); src = p["source"]
            more += f'{n} = {{ ' + (f'version = "={p["version"]}"' if src.startswith("registry") else 'git = "{}", rev = "{}"'.format(*src.removeprefix("git+").split("#")[0].split("?rev="))) + f", features = {json.dumps(signs)} }}\n"
    if more:
        (d / "cause/src").mkdir(parents=True); (d / "cause/src/lib.rs").write_text(""); (d / "cause/Cargo.toml").write_text('[package]\nname = "cause"\nversion = "0.0.0"\nedition = "2021"\npublish = false\n[dependencies]\n' + more)
        f = d / f"apps/{app}/Cargo.toml"; f.write_text(f.read_text().rstrip("\n") + "\n[target.'cfg(all())'.dependencies]\ncause = { path = \"../../cause\" }\n")
    trees.settle(name); after = short(); answer.update({"программа": name, "перемены": moves, "ушло из списка": sorted(map(" ".join, before - after)), "пришло в список": sorted(map(" ".join, after - before))}); save("cause")
    answer["сборка"], bad = make(d, "-p", app); errors(bad, "errors"); save("cause")
    if answer["сборка"]["код"]: return 1
    answer["размер"] = bare(d / f"target/release/{app}", CACHE / "x/причина/chimera"); save("cause"); (CACHE / ".save").touch(); return 0

def many(names, lto, only=False, check=False, common=False, text=False, apart=False):
    trees = T.Trees(WORK); home, answer["химера"] = T.chimera(trees, names, common); answer["дерево"] = trees.notes; save("many")
    if apart: import own; answer["свои копии"] = own.lay(trees, home); T.ENV["RUSTC_WRAPPER"] = own.quiet(WORK); save("many")
    (OUT / "pieces.json").write_text(json.dumps(trees.pieces(home, "--workspace"), ensure_ascii=False, indent=0) + "\n")
    shutil.copy(home / "Cargo.lock", OUT / "chimera.lock")
    if text:
        import texts; packages = json.loads(T.run("cargo", "metadata", "--format-version", "1", "--quiet", "--filter-platform", "x86_64-unknown-linux-gnu", cwd=home, minutes=60)[1])["packages"]; (OUT / "texts.json").write_text(json.dumps(texts.count(packages, {k for k in json.loads((OUT / "pieces.json").read_text()) if k.strip()}, WORK / "texts.xz", texts.language(T.run)), ensure_ascii=False, indent=1) + "\n")
    if only or text: return 0
    if check: shutil.copy(home / "Cargo.toml", OUT / "chimera.toml"); answer["проверка компилятором"], bad = make(home, "--workspace", "--keep-going", cmd=("check",)); errors(bad, "errors"); save("many"); return 0
    slow = {"CARGO_PROFILE_RELEASE_LTO": "thin", "CARGO_PROFILE_RELEASE_CODEGEN_UNITS": "1"} if lto else {}
    shutil.copy(home / "Cargo.toml", OUT / "chimera.toml"); answer["сборка"], bad = make(home, "--workspace", "--keep-going", env=slow); errors(bad, "errors"); save("many")
    if answer["сборка"]["код"]: return 1
    names = [f"{n}-cli" for n in names]
    def keep(kind): return {f: {"с таблицей имён": shutil.copy2(home / "target/release" / f, (WORK / "bin" / kind).joinpath(f)).stat().st_size, "без неё": bare(home / "target/release" / f, CACHE / "x" / kind / f)} for f in ["chimera", *names]}
    answer["размер"] = {}
    for kind, link in ((("lto", ""),) if lto else (("обычная", ""), ("закреплённая", "-no-pie"), ("слитая", "-Wl,--icf=all"))):
        (WORK / "bin" / kind).mkdir(parents=True); it, bad = ({}, {}) if not link else make(home, "--workspace", env={"CHIMERA_LINK": link}); errors(bad, f"errors_{kind}")
        if it.get("код"): answer.setdefault("не собралось", {})[kind] = it; continue
        answer["размер"][kind] = keep(kind); answer.setdefault("пересборка", {})[kind] = it; save("many")
    (CACHE / ".save").touch()
    (WORK / "crates.json").write_text(T.run("cargo", "metadata", "--format-version", "1", "--quiet", "--offline", cwd=home)[1]); save("many"); return 0

if __name__ == "__main__":
    for d in (WORK, OUT, CACHE): d.mkdir(parents=True, exist_ok=True)
    (WORK / "began").write_text(str(start))
    what, *rest = sys.argv[1:]; sys.exit(one(rest[0]) if what == "one" else cause(*rest) if what == "cause" else bool(T.Trees(WORK).tree(rest[0])) - 1 if what == "tree" else many([n for n in rest if n[0] != "+"] or T.ORDER, "+lto" in rest, "+list" in rest, "+check" in rest, "+common" in rest, "+text" in rest, "+own" in rest))
