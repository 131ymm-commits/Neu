"""ONION-10: деревья программ на общем слое и рабочее пространство химеры (внутри контейнера, нужна сеть).
Слой, подмены и версии — как в ONION-09, его же сценарием layer.py; правки клонов — итоговые оттуда же. Здесь нового три вещи: точка входа программы,
один список версий на всех и один список подмен на всех."""
import json, os, re, subprocess, sys, tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent; PAST = HERE.parents[1] / "2026-12-28_ONION-09/run"; sys.path.insert(0, str(PAST)); import layer as L
PAST = Path(os.environ.get("PAST", PAST))                                    # у игрушки свои снимки и правки
ORDER = "photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
ENV = dict(os.environ, CARGO_TERM_COLOR="never", CARGO_INCREMENTAL="0", CARGO_NET_GIT_FETCH_WITH_CLI="true", CARGO_NET_RETRY="5", GIT_TERMINAL_PROMPT="0", SOURCE_DATE_EPOCH="1798416000")

def run(*cmd, cwd=None, minutes=20.0, ok=True, env=None):
    """Команда → (код, вывод вместе с ошибками). ok — провал останавливает всё."""
    try: p = subprocess.run([str(c) for c in cmd], cwd=cwd, env={**ENV, **(env or {})}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=minutes * 60); code, text = p.returncode, p.stdout
    except subprocess.TimeoutExpired as e: code, text = -1, (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
    if ok and code: raise RuntimeError(f"{' '.join(map(str, cmd))[:160]}: код {code}: {text[-1500:]}")
    return code, text
def git(d, *a):
    p = subprocess.run(["git", "-C", str(d), *a], env=ENV, capture_output=True, text=True, errors="replace", timeout=1200)
    if p.returncode: raise RuntimeError(f"git {' '.join(a)[:120]}: {p.stderr[-400:]}")
    return p.stdout
def without(text, table):
    """Cargo.toml без таблиц с этим началом имени."""
    lines, skip = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("["): skip = bool(re.match(rf"\s*\[{table}[\].]", line))
        if not skip: lines.append(line)
    return "\n".join(lines) + "\n"
under = lambda name: name.replace("-", "_") + "_cli"

class Trees:
    """Клоны лежат рядом: РАБОТА/clones/ИМЯ. Настройки сборки (profile) у всех убраны — у всех обычные."""
    def __init__(self, work):
        self.work, self.plan, self.notes, self.homes = Path(work), json.loads((PAST / "layers.json").read_text()), {}, {}; self.sha = self.plan["свежая"]
        lib = self.bare(L.LIB); self.lock, self.root = (git(lib, "show", f"{self.sha}:{f}") for f in ("Cargo.lock", "Cargo.toml")); self.made = L.layer(self.lock, self.root, self.sha)
    def bare(self, repo, *shas):
        d = self.work / f"{repo}.git"
        if not d.exists(): run("git", "clone", "-q", "--bare", "--filter=blob:none", L.SITE + repo, d)
        for s in shas: git(d, "fetch", "-q", "origin", s)
        return d
    def tree(self, name):
        """Клон на слое: снимок, моя правка из ONION-09, ревизии слоя, подмены слоя, версии слоя; так же и соседи, чьи пакеты он берёт."""
        d = self.work / "clones" / name
        if name in self.homes: return d
        self.homes[name], note = d, self.notes.setdefault(name, {}); snap = self.plan["клоны"][name]["снимок"]
        d.mkdir(parents=True); git(d, "init", "-q"); git(d, "remote", "add", "origin", L.SITE + name); git(d, "fetch", "-q", "--depth", "1", "origin", snap); git(d, "checkout", "-q", "FETCH_HEAD")
        if (d / ".gitmodules").exists(): run("git", "-C", d, "submodule", "update", "-q", "--init", "--recursive", "--depth", "1", ok=False)
        own = L.sources((d / "Cargo.lock").read_text()); fix = next((f for k in ("fixed", "patches") if (f := PAST / k / f"{name}.patch").exists()), None)
        if fix: git(d, "apply", "--whitespace=nowarn", str(fix))
        change = {old: self.made[repo] for repo, shas in own.items() if repo in self.made for old in shas}; count = 0
        for f in git(d, "ls-files", "*Cargo.toml", ".cargo/config.toml").split():
            text, n = L.swap((d / f).read_text(), change); count += n
            if n: (d / f).write_text(text)
        root = (d / "Cargo.toml").read_text(); near = L.beside(root, self.plan["клоны"])
        for n in near: self.tree(n)
        pulled = self.refresh(d, root, own); text, added, gone = L.patches(root, self.root, self.sha); (d / "Cargo.toml").write_text(without(text, "profile"))
        lock, raised = L.lift((d / "Cargo.lock").read_text(), self.lock, set(tomllib.loads(text)["patch"]["crates-io"])); (d / "Cargo.lock").write_text(lock)
        note.update({"снимок": snap[:12], "правка": f"{fix.parent.name}/{fix.name}" if fix else None, "номеров заменено": count, "соседи": near, "подмен добавлено": len(added), "подмен убрано": gone, "поднято версий": len(raised), **({"свои копии": pulled} if pulled else {})})
        return d
    def refresh(self, d, root, own):
        """Свои копии кусков слоя подтягиваются к его ревизии слиянием (как в ONION-09); столкновение или другой список файлов — остановка."""
        done = {}
        for name, (folder, repo) in L.copies(root, self.root).items():
            (old,), new = own[repo], self.made[repo]; bare = self.bare(repo, old, new)
            place = next(f[:-len("Cargo.toml")] for f in git(bare, "ls-tree", "-r", "--name-only", new).splitlines() if f.endswith(f"/{name}/Cargo.toml"))
            lists = [set(git(bare, "ls-tree", "-r", "--name-only", s, place + "src/").splitlines()) for s in (old, new)] + [{place + str(f.relative_to(d / folder)) for f in (d / folder / "src").rglob("*") if f.is_file()}]
            if not lists[0] == lists[1] == lists[2]: raise RuntimeError(f"копия {name}: разные списки файлов")
            for f in sorted(lists[1]):
                base, theirs = (git(bare, "show", f"{s}:{f}") for s in (old, new)); target = d / folder / f[len(place):]; text, clash = L.merge(base, target.read_text(), theirs); target.write_text(text)
                if clash: raise RuntimeError(f"копия {name}: столкновение в {f}")
            done[name] = len(lists[1])
        return done
    def settle(self, name):
        """cargo сам дописывает список версий клона; ответ — готовый Cargo.lock."""
        d = self.tree(name); run("cargo", "metadata", "--format-version", "1", "--quiet", cwd=d, minutes=30); return (d / "Cargo.lock").read_text()
    def pieces(self, d, *what):
        """Пакеты сборки под Linux с их признаками: «имя версия» → признаки. what — какие пакеты собираются."""
        text = run("cargo", "tree", *what, "-e", "normal,build", "--target", "x86_64-unknown-linux-gnu", "--prefix", "none", "-f", "{p}|{f}", cwd=d, minutes=30)[1]; found = {}          # повторы cargo сокращает сам: полное дерево восемнадцати программ не помещается в память
        for line in text.splitlines():
            if "|" in line: p, f = line.rsplit("|", 1); n, v = p.split(" ")[:2]; found.setdefault(f"{n} {v[1:]}", set()).update(f.replace(" (*)", "").split(",")); found[f"{n} {v[1:]}"].discard("")
        return {k: sorted(v) for k, v in sorted(found.items())}

def entry(name, d):
    """Главная функция программы видна снаружи. Возвращает, сколько строк ради этого добавлено и сколько изменено, и путь к ней в Rust."""
    app = d / f"apps/{name}-cli"; main, lib, note = app / "src/main.rs", app / "src/lib.rs", under(name)
    text, n = re.subn(r"^((?:async )?fn main\()", r"pub \1", main.read_text(), flags=re.M)
    if n != 1: raise RuntimeError(f"{name}: главных функций {n}")
    main.write_text(text)
    if lib.exists():
        old = lib.read_text(); more = ([] if f"extern crate self as {note};" in old else [f"extern crate self as {note};"]) + ['#[path = "main.rs"]', "pub mod chimera_main;"]
        lib.write_text(old.rstrip("\n") + "\n" + "\n".join(more) + "\n"); return {"добавлено": len(more), "изменено": 1, "вход": f"{note}::chimera_main::main"}
    f = app / "Cargo.toml"; more = ["[lib]", f'name = "{note}"', 'path = "src/main.rs"']; f.write_text(f.read_text().rstrip("\n") + "\n" + "\n".join(more) + "\n"); return {"добавлено": 3, "изменено": 1, "вход": f"{note}::main"}

def subs(roots, home):
    """Один список подмен: из корневых Cargo.toml всех клонов. Подмена на хранилище (слой) главнее местной копии; спорные — в ответ."""
    seen = {}
    for name, (d, text) in roots.items():
        for source, items in tomllib.loads(text).get("patch", {}).items():
            for key, v in items.items():
                v = {**v, **({"path": os.path.relpath((d / v["path"]).resolve(), home)} if "path" in v else {})}; seen.setdefault((source.removesuffix("/").removesuffix(".git"), key), {}).setdefault(json.dumps(v, sort_keys=True), []).append(name)
    pick = {k: min(v, key=lambda j: ('"path"' in j, -len(v[j]), j)) for k, v in seen.items()}; clash = {f"{k[1]}": {j: w for j, w in v.items()} for k, v in seen.items() if len(v) > 1}; text = ""
    for source in sorted({s for s, _ in pick}):
        text += f"\n[patch.{'crates-io' if source == 'crates-io' else json.dumps(source)}]\n" + "".join(f"{json.dumps(k)} = {{ " + ", ".join(f"{a} = {json.dumps(b)}" for a, b in json.loads(j).items()) + " }\n" for (s, k), j in sorted(pick.items()) if s == source)
    return text, clash

def union(locks, built=None):
    """Один список версий: из совместимых версий чужого пакета остаётся самая новая; у пакетов из git и местных — все, какие есть. Ответ — текст Cargo.lock и сменённые версии.
    built — по программе набор «имя версия» действительно собранных пакетов; тогда остаётся версия, с которой собрано больше всего программ (при равенстве — более новая)."""
    votes = Counter(k for one in built or [] for k in one); rank = lambda p: (votes[f'{p["name"]} {p["version"]}'], L.number(p["version"]))
    best, where, raised = {}, [], {}
    def key(p):
        n = L.number(p["version"]); return (p["name"], "crates", L.room(n)) if n and p.get("source", "").startswith("registry") else (p["name"], p.get("source", ""), p["version"])
    for i, text in enumerate(locks):
        packs = tomllib.loads(text)["package"]; names = {}
        for p in packs: names.setdefault(p["name"], []).append(p)
        where.append(names)
        for p in packs:
            k = key(p); now = best.get(k)
            if not now or k[1] == "crates" and rank(p) > rank(now[0]): best[k] = (p, i)
    for i, names in enumerate(where):
        for ps in names.values():
            for p in ps:
                if (new := best[key(p)][0]["version"]) != p["version"]: raised.setdefault(f'{p["name"]} {p["version"]} → {new}', []).append(i)
    final = {}
    for p, _ in best.values(): final.setdefault((p["name"], p["version"]), []).append(p)
    def said(p): return f'{p["name"]} {p["version"]}' + (f' ({p["source"].split("#")[0]})' if len(final[p["name"], p["version"]]) > 1 and "source" in p else "")
    def goal(dep, i):
        it = dep.split(" "); same = [p for p in where[i].get(it[0], []) if it[1:2] in ([], [p["version"]]) and (len(it) < 3 or p.get("source", "").startswith(it[2].strip("()").split("#")[0]))]
        return said(best[key(same[0])][0]) if len(same) == 1 else None
    out = "version = 4\n"
    for p, i in sorted(best.values(), key=lambda x: (x[0]["name"], x[0]["version"], x[0].get("source", ""))):
        deps = sorted({g for d in p.get("dependencies", []) if (g := goal(d, i))}); out += "\n[[package]]\n" + "".join(f"{k} = {json.dumps(p[k])}\n" for k in ("name", "version", "source", "checksum") if k in p) + ("dependencies = [\n" + "".join(f" {json.dumps(d)},\n" for d in deps) + "]\n" if deps else "")
    return out, raised

BUILD = """//! Добавка к сборщику для готового файла: CHIMERA_LINK. Меняется только последний шаг, общие куски не пересобираются.
fn main() {
    println!("cargo::rerun-if-env-changed=CHIMERA_LINK");
    for arg in std::env::var("CHIMERA_LINK").unwrap_or_default().split_whitespace() { println!("cargo::rustc-link-arg-bins={arg}"); }
}
"""
ONE = """//! {name} из общей базы, отдельным файлом (ветвь О).
fn main() -> std::process::ExitCode {{ std::process::Termination::report({entry}()) }}
"""
ALL = """//! Химера: много программ в одном файле. Какая запустится, решает имя, под которым файл вызван.
use std::ffi::OsString;
use std::path::PathBuf;
use std::process::{{ExitCode, Termination}};

const NAMES: &[&str] = &[{names}];

fn run(name: &str) -> Option<ExitCode> {{
    Some(match name {{
{arms}        _ => return None,
    }})
}}

fn main() -> ExitCode {{
    // Имя вызова; если под таким именем программы нет (её назвали иначе) — имя самого файла.
    let called = std::env::args_os().next().map(PathBuf::from);
    for path in called.into_iter().chain(std::env::current_exe()) {{
        let name = path.file_name().map(OsString::from).unwrap_or_default();
        if let Some(code) = run(&name.to_string_lossy()) {{ return code; }}
    }}
    eprintln!("химера: назовите этот файл именем одной из программ: {{}}", NAMES.join(", "));
    ExitCode::from(2)
}}
"""
def known(home, locks):
    """Если чьё-то требование не дало оставить версию из общего списка, cargo берёт самую новую из хранилища; возвращаю самую новую из тех, что стоят у программ."""
    have, done = {}, []
    for t in locks:
        for p in tomllib.loads(t)["package"]:
            if p.get("source", "").startswith("registry"): have.setdefault((p["name"], L.room(L.number(p["version"]))), set()).add(p["version"])
    for p in tomllib.loads((home / "Cargo.lock").read_text())["package"]:
        mine = have.get((p["name"], L.room(L.number(p["version"]))), set()) if p.get("source", "").startswith("registry") else set()
        if mine and p["version"] not in mine:
            want = max(mine, key=L.number); code, _ = run("cargo", "update", "-p", f'{p["name"]}@{p["version"]}', "--precise", want, cwd=home, ok=False); done.append(f'{p["name"]} {p["version"]} → {want}' + ("" if not code else ": не вышло"))
    return done
def strange(all_, built):
    """Пакеты химеры, чьей версии нет ни у одной программы, хотя сам пакет (той же совместимой линии) у кого-то собирается."""
    line = lambda k: (k.rsplit(" ", 1)[0], L.room(L.number(k.rsplit(" ", 1)[1]))); own = set().union(*built); lines = {line(k) for k in own}
    return {k for k in all_ if k not in own and line(k) in lines}
def chimera(trees, names, common=False):
    """Рабочее пространство химеры: РАБОТА/chimera. Программы берутся по пути из деревьев клонов; список версий и список подмен — общие. common — версии «как у большинства» (исправление первого круга)."""
    home = trees.work / "chimera"; dirs = {n: trees.tree(n) for n in names}; locks = [trees.settle(n) for n in names]; near = [n for n in trees.homes if n not in dirs]
    built = [set(trees.pieces(dirs[n], "-p", f"{n}-cli")) for n in names]; text, raised = union(locks, built if common else None); patch, clash = subs({n: (trees.homes[n], (trees.homes[n] / "Cargo.toml").read_text()) for n in names}, home); note = {"программы": names, "соседи": near, "спорные подмены": clash}
    doors = {n: entry(n, dirs[n]) for n in names}; dep = lambda n, up: f'{n}-cli = {{ path = "{up}clones/{n}/apps/{n}-cli" }}\n'; pack = lambda name, deps, bins="": f'[package]\nname = "{name}"\nversion = "0.0.0"\nedition = "2024"\npublish = false\n{bins}[dependencies]\n{deps}'
    files = {"Cargo.toml": '[workspace]\nmembers = ["all", "one/*"]\nresolver = "3"\n' + patch, "Cargo.lock": text, "all/build.rs": BUILD, "all/Cargo.toml": pack("chimera", "".join(dep(n, "../../") for n in names)),
             "all/src/main.rs": ALL.format(names=", ".join(f'"{n}-cli"' for n in names), arms="".join(f'        "{n}-cli" => {doors[n]["вход"]}().report(),\n' for n in names))}
    for n in names: files |= {f"one/{n}/build.rs": BUILD, f"one/{n}/Cargo.toml": pack(f"one-{n}", dep(n, "../../../"), f'[[bin]]\nname = "{n}-cli"\npath = "src/main.rs"\n'), f"one/{n}/src/main.rs": ONE.format(name=n, entry=doors[n]["вход"])}
    for f, body in files.items(): (home / f).parent.mkdir(parents=True, exist_ok=True); (home / f).write_text(body)
    run("cargo", "metadata", "--format-version", "1", "--quiet", cwd=home, minutes=30); fixed = known(home, locks) if common else []; now = (home / "Cargo.lock").read_text(); has = {(p["name"], p["version"]) for p in tomllib.loads(now)["package"]}
    held = sum(tuple(k.split(" → ")[0].split(" ")[0:1]) + (k.split(" → ")[1],) in has for k in raised)
    note.update({"вход": doors, "пакетов в списках": [t.count("[[package]]") for t in locks], "пакетов в общем списке": now.count("[[package]]"), "версий поднято": len(raised), "из них поднялось": held, "ревизий craft-libs": len(L.sources(now).get(L.LIB, [])),
                 "правило версий": "как у большинства" if common else "самая новая", "cargo поднял сам, возвращено": fixed, "собрано с версией, которой нет ни у одной собранной программы": sorted(strange(set(trees.pieces(home, "--workspace")), built))}); return home, note
