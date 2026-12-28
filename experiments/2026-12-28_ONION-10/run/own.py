"""ONION-10, второй круг: «нужен другой — ложится рядом». Программе, у которой спорный пакет настроен не так, как у соседей, кладётся своя копия: его самого и всех пакетов между ним и ею — иначе cargo снова сложит
все просьбы в одну. Остальное программа берёт общее. Исходный текст копий до байта тот же; переписаны только адреса зависимостей в Cargo.toml копий и самой программы. Кому что — own.json: программа → спорные пакеты."""
import json, os, re, shutil, tomllib
from pathlib import Path
from urllib.parse import unquote
import tree as T
ASKS = Path(os.environ.get("OWN", T.HERE / "own.json")); PLACE = ("version", "git", "rev", "branch", "tag", "path", "registry", "registry-index", "workspace")      # эти поля говорят, откуда взять пакет; остальные — каким

def toml(v):
    """Значение TOML одной строкой."""
    if isinstance(v, bool): return str(v).lower()
    if isinstance(v, str): return json.dumps(v, ensure_ascii=False).replace("\x7f", "\\u007f")
    if isinstance(v, list): return "[" + ", ".join(map(toml, v)) + "]"
    if isinstance(v, dict): return "{ " + ", ".join(f"{json.dumps(k, ensure_ascii=False)} = {toml(x)}" for k, x in v.items()) + " }"
    return str(v)
def tables(doc): return [t for box in (doc, *doc.get("target", {}).values(), doc.get("workspace", {})) for k in ("dependencies", "build-dependencies") if (t := box.get(k))]
def origin(source):
    """«git+адрес?rev=…#…» → поля git и rev: по ним cargo узнаёт тот же самый общий пакет."""
    url, _, how = source.removeprefix("git+").split("#")[0].partition("?"); return {"git": url, **({how.split("=", 1)[0]: unquote(how.split("=", 1)[1])} if how else {})}
def store(source): return re.sub(r"\.git(?=[?#)]|$)", "", source)                                                                      # «…/x» и «…/x.git» для cargo одно хранилище, а в список версий он пишет, как попросили первым
def line(text): n = [*map(int, re.findall(r"\d+", text)[:2]), 0, 0]; return (n[0],) if n[0] else (0, n[1])                                      # совместимая линия версий: «^0.17.1» → (0, 17), «1.2» → (1,)
def graph(home):
    meta = json.loads(T.run("cargo", "metadata", "--format-version", "1", "--quiet", cwd=home, minutes=60)[1]); return {p["id"]: p for p in meta["packages"]}, {n["id"]: [d["pkg"] for d in n["deps"]] for n in meta["resolve"]["nodes"]}
def way(home, name, target, packs):
    """Пакеты на всех путях от программы к спорному (target — его опознавательный знак в cargo), оба конца включительно; и как спорный настроен у неё."""
    found, signs = {}, None
    for l in T.run("cargo", "tree", "-p", f"one-{name}", "-i", target, "-e", "normal,build", "--target", "x86_64-unknown-linux-gnu", "--prefix", "none", "-f", "ПАКЕТ {p}|{f}", cwd=home, minutes=30)[1].splitlines():
        if not l.startswith("ПАКЕТ "): continue                                                                                        # рядом cargo печатает предупреждения, и в них тоже бывает «|»
        p, f = l.removeprefix("ПАКЕТ ").rsplit("|", 1); n, v, *at = p.split(" "); at = at[-1].strip("()") if at and at[-1] != "(proc-macro)" else ""; signs = signs if signs is not None else sorted(filter(None, f.replace(" (*)", "").split(",")))
        same = [i for i, q in packs.items() if (q["name"], "v" + q["version"]) == (n, v) and (at == str(Path(q["manifest_path"]).parent) if at.startswith("/") else store((q["source"] or "").removeprefix("git+")).split("#")[0] == store(at).split("#")[0] if at else (q["source"] or "").startswith("registry"))]
        if len(same) != 1: raise RuntimeError(f"не узнал пакет: {l}: {same}")
        found[same[0]] = p.replace(" (proc-macro)", "")
    return found, signs

def quiet(work):
    """Обёртка компилятора. Библиотекам из хранилища cargo прощает придирки (--cap-lints allow), а папкам — нет, и «deny» внутри чужого пакета остановил бы сборку его копии. Копиям возвращается то же; готовый код от придирок не зависит."""
    file = work / "own/quiet.sh"; file.parent.mkdir(parents=True, exist_ok=True); file.write_text(f'#!/bin/sh\ncase "$CARGO_MANIFEST_DIR" in "{work}"/own/*) exec "$@" --cap-lints allow;; esac\nexec "$@"\n'); file.chmod(0o755); return str(file)
def lay(trees, home):
    """Кладёт копии всем из own.json. Ответ: что скопировано, как настроены общий и свой."""
    note = {}; listed = lambda: {(p["name"], p["version"], store(p["source"])) for p in tomllib.loads((home / "Cargo.lock").read_text())["package"] if "source" in p}; before = listed()
    for name, targets in json.loads(ASKS.read_text()).items():
        packs, into = graph(home); folder = lambda i: Path(packs[i]["manifest_path"]).parent; clone = trees.tree(name); base = trees.work / "own" / name; aim = {t: [i for i, p in packs.items() if p["name"] == t] for t in targets}
        if any(len(v) != 1 for v in aim.values()): raise RuntimeError(f"{name}: спорный пакет должен быть один: {aim}")
        ways = {t: way(home, name, aim[t][0], packs) for t in targets}
        called = {i: f'{p["name"]} {p["version"]}' for i, p in packs.items()}; cone = {i for ids, _ in ways.values() for i in ids if packs[i]["name"] != f"one-{name}"}; mine = {i for i in cone if folder(i).is_relative_to(clone)}; place, roots = {}, {}
        for i in sorted(cone - mine):
            src, kind = folder(i), packs[i]["source"] or ""                                                                                # без источника — папка с подменой у другой программы: копируется как есть
            root = Path(*src.parts[:src.parts.index("checkouts") + 3]) if kind.startswith("git+") else src; at = base / (f"{root.parent.name}-{root.name}" if kind.startswith("git+") else root.name)
            if not at.exists(): shutil.copytree(root, at, symlinks=True, ignore=shutil.ignore_patterns(".git"))
            place[i] = at / src.relative_to(root); roots.setdefault((at, root), set()).add(i)
        def turn(file, old, users):
            """Один Cargo.toml: зависимость со своей копией получает её адрес; сосед по скопированному хранилищу, которому копия не нужна, — адрес общего. users — чьи это просьбы."""
            doc, n = tomllib.loads(file.read_text()), 0
            for table in tables(doc):
                for key, spec in table.items():
                    spec = {"version": spec} if isinstance(spec, str) else spec; same = {d for u in users for d in into[u] if packs[d]["name"] == spec.get("package", key)}
                    if spec.get("workspace") or not same: continue
                    if "path" in spec: same = {d for d in same if folder(d) == (old / spec["path"]).resolve()} or same
                    if len(same) > 1 and "git" in spec: same = {d for d in same if origin(packs[d]["source"] or "").get("rev") == spec.get("rev")}
                    if len(same) > 1: same = {d for d in same if line(packs[d]["version"]) == line(spec.get("version", ""))}
                    if len(same) != 1: raise RuntimeError(f"{file}: {key} = {spec}: {same}")
                    d = same.pop()
                    if d in place: new = {"path": str(place[d])}
                    elif "path" in spec and old != file.parent: s = packs[d]["source"]; new = {"path": str(folder(d))} if not s else origin(s) if s.startswith("git+") else {"version": "=" + packs[d]["version"]}
                    else: continue
                    table[key] = {**{k: v for k, v in spec.items() if k not in PLACE}, **new}; n += 1
            if n: file.unlink(); file.write_text("".join(f"{json.dumps(k)} = {toml(v)}\n" for k, v in doc.items()))
            return n
        for i, at in place.items(): turn(at / "Cargo.toml", folder(i), {i})
        for (at, root), ids in roots.items():
            if at not in place.values() and (at / "Cargo.toml").exists(): turn(at / "Cargo.toml", root, ids)
        lines = sum(turn(folder(i) / "Cargo.toml", folder(i), {i}) for i in mine if folder(i) != clone) + turn(clone / "Cargo.toml", clone, mine)
        fresh, _ = graph(home); again = {t: way(home, name, next(i for i, p in fresh.items() if Path(p["manifest_path"]).parent == place[aim[t][0]]), fresh) for t in targets}
        seen = {store(s.replace(" (*)", "").replace(" (proc-macro)", "")) for s in T.run("cargo", "tree", "-p", f"one-{name}", "-e", "normal,build", "--target", "x86_64-unknown-linux-gnu", "--prefix", "none", "-f", "{p}", cwd=home, minutes=30)[1].splitlines()}
        left = sorted({store(p) for ids, _ in ways.values() for i, p in ids.items() if i in place} & seen)                                                 # общий, которого у программы больше быть не должно
        odd = sorted(str(f) for p in fresh.values() if (f := Path(p["manifest_path"]).parent).is_relative_to(base) and f not in place.values())      # сосед, взятый из скопированного хранилища вместо общего
        if left or odd: raise RuntimeError(f"{name}: копии не отделились: {left[:5]}, лишние: {odd[:5]}")
        note[name] = {"спорные": {t: {"настроен у программы": again[t][1], "был в общем списке": ways[t][1]} for t in targets}, "скопировано пакетов": len(place), "своих пакетов на пути": len(mine), "адресов переписано у программы": lines, "копии": sorted(f'{called[i]} · {at.relative_to(base)}' for i, at in place.items())}
    fresh = listed() - before
    if fresh: raise RuntimeError(f"копии привели в список новое, {len(fresh)}: {sorted(fresh)[:40]}")
    return note
