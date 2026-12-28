"""ONION-09: клон, поправленный под общий внутренний слой (за основу взят сценарий ONION-07). Внутри контейнера: python3 layer.py КЛОН РАБОЧАЯ_ПАПКА ПАПКА_ОТВЕТА
Слой — ревизия craft-libs и те ревизии остальных хранилищ издателя, которые она сама держит. Полный слой — ещё и её список подмен [patch] и версии чужих пакетов,
на которых стоит она сама (DEVIATIONS.md, п. 1). Номера, список подмен и версии меняет сценарий; код клона меняет только правка run/patches/КЛОН.patch."""
import difflib, json, math, os, re, subprocess, sys, tempfile, time, tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

HERE, SITE, LIB = Path(__file__).resolve().parent, "https://github.com/storytold/", "craft-libs"
REV = re.compile(r'(\brev\s*=\s*")([0-9a-f]{7,40})(")')

def sources(lock):
    """Какие ревизии хранилищ издателя закреплены: хранилище → множество SHA."""
    found = {}
    for repo, sha in re.findall(r'"git\+https://github\.com/storytold/([\w.-]+?)(?:\.git)?/?(?:\?[^#"]*)?#([0-9a-f]{40})"', lock): found.setdefault(repo, set()).add(sha)
    return found

def swap(text, change):
    """Меняет rev = "…" по словарю старый SHA → новый; номер может быть записан коротко. Возвращает текст и число замен."""
    count = 0
    def one(m):
        nonlocal count
        new = next((b for a, b in change.items() if a.startswith(m[2]) and a != b), None); count += new is not None
        return m[1] + (new or m[2]) + m[3]
    return REV.sub(one, text), count

def layer(lock, manifests, sha):
    """Слой по Cargo.lock и Cargo.toml самой библиотеки. Две ревизии одного хранилища — берётся записанная в её Cargo.toml."""
    named = {m[1] for m in REV.findall(manifests)}; made = {LIB: sha}
    for repo, shas in sources(lock).items():
        own = sorted(s for s in shas if any(s.startswith(n) for n in named)) or sorted(shas)
        if repo != LIB: made[repo] = own[0]
    return made

def patches(root, theirs, sha):
    """Корневой Cargo.toml клона со списком подмен слоя: подмены библиотеки главнее, подмены на неё же, которых у этой ревизии нет, убираются, местные остаются."""
    mine = tomllib.loads(root).get("patch", {}).get("crates-io", {}); lib = tomllib.loads(theirs).get("patch", {}).get("crates-io", {}); it = {}
    for name, v in mine.items():
        if "path" in v or f"storytold/{LIB}" not in v.get("git", ""): it[name] = v
    for name, v in lib.items():
        if "path" not in it.get(name, {}): it[name] = {"git": SITE + LIB, "rev": sha, **({"package": v["package"]} if "package" in v else {})} if "path" in v else v
    lines, skip = [], False
    for line in root.splitlines():
        if line.lstrip().startswith("["): skip = bool(re.match(r"\s*\[patch\.(crates-io|\"crates-io\")[\].]", line))
        if not skip: lines.append(line)
    row = lambda v: "{ " + ", ".join(f"{k} = {json.dumps(x)}" for k, x in v.items()) + " }"
    return "\n".join(lines) + "\n\n[patch.crates-io]\n" + "".join(f"{json.dumps(n)} = {row(v)}\n" for n, v in it.items()), sorted(set(it) - set(mine)), sorted(set(mine) - set(it))

def beside(root, clones):
    """Соседи: клоны, пакеты которых этот клон берёт из папки рядом с собой (подмена с path = "../КЛОН/…" в его корневом Cargo.toml)."""
    paths = [v["path"] for part in tomllib.loads(root).get("patch", {}).values() for v in part.values() if "path" in v]
    return sorted({p.split("/")[1] for p in paths if p.startswith("../") and p.split("/")[1] in clones})

def copies(root, theirs):
    """Куски слоя, у которых клон держит свою копию: имя → (папка копии, хранилище издателя, откуда этот кусок берёт слой)."""
    mine, lib = (tomllib.loads(t).get("patch", {}).get("crates-io", {}) for t in (root, theirs))
    return {n: (v["path"], m[1]) for n, v in mine.items() if "path" in v and (m := re.search(r"github\.com/storytold/([\w.-]+?)(?:\.git)?/?$", lib.get(n, {}).get("git", "")))}

def merge(base, ours, theirs):
    """Трёхстороннее слияние: перемены клона в его копии (base → ours) ложатся на новую ревизию (theirs). Возвращает текст и число столкновений."""
    with tempfile.TemporaryDirectory() as d:
        for name, text in (("base", base), ("ours", ours), ("theirs", theirs)): (Path(d) / name).write_text(text)
        p = subprocess.run(["git", "merge-file", "-p", "ours", "base", "theirs"], cwd=d, capture_output=True, text=True)
    return p.stdout, p.returncode

def changed(a, b):
    """Сколько строк добавлено и убрано между двумя текстами."""
    marks = [l[0] for l in list(difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=0))[2:]]; return marks.count("+"), marks.count("-")

def number(v):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(\+.*)?", v); return tuple(map(int, m.groups()[:3])) if m else None

BLOCK, field = re.compile(r"\[\[package\]\]\n(?:.+\n)+"), lambda b, k: (re.search(rf'^{k} = "([^"]*)"', b, re.M) or [None, ""])[1]
room = lambda n: n and (n[:1] if n[0] else n[:2] if n[1] else n)

def lift(mine, theirs, patched):
    """Cargo.lock клона на версиях слоя: чужой пакет, который есть и у библиотеки, — не старее, чем у неё (в пределах совместимых версий); подменённый в слое — снова на выбор cargo."""
    held, forks, raised = {}, {}, []
    for b in BLOCK.findall(theirs): (held if field(b, "source").startswith("registry") else forks).setdefault(field(b, "name"), []).append((number(field(b, "version")) or (), field(b, "version"), b))
    def one(m):
        b, name, version = m[0], field(m[0], "name"), field(m[0], "version"); now = number(version)
        if not now or not field(b, "source").startswith("registry"): return b
        if name in patched and any(room(n) == room(now) for n, *_ in forks.get(name, [])): return ""
        better = [x for x in held.get(name, []) if room(x[0]) == room(now) and x[0] > now]
        if better: raised.append((name, version, max(better)[1]))
        return max(better)[2] if better else b
    text = BLOCK.sub(one, mine)
    for name, old, new in raised: text = text.replace(f'"{name} {old}"', f'"{name} {new}"')
    return text, raised

def lodgers(lock, sha):
    """Пакеты других ревизий библиотеки в сборке и кто на них опирается (кроме них самих): пакет и ревизия → пакеты и их хранилища."""
    packs = tomllib.loads(lock)["package"]; home = lambda p: (re.search(r"github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?[?#]", p.get("source", "")) or [None, "местный" if "source" not in p else "crates.io"])[1]
    old = [p for p in packs if home(p) == f"storytold/{LIB}" and sha not in p["source"]]
    def points(d, p):                                                       # имя без источника, когда таких пакетов несколько, — это местный пакет
        it = d.split(" "); same = [q for q in packs if q["name"] == it[0] and it[1:2] in ([], [q["version"]])]
        return p in same and (len(same) == 1 or len(it) > 2 and it[2].strip("()").split("#")[0] == p["source"].split("#")[0])
    found = {f'{p["name"]} {p["source"].split("#")[-1][:12]}': sorted(f'{q["name"]} ({home(q)})' for q in packs if q not in old and any(points(d, p) for d in q.get("dependencies", []))) for p in old}
    return {k: v for k, v in found.items() if v}

def said(text):
    """Что сказал компилятор: ошибки в коде клона (путь относительный) и в библиотеке, пакеты с ошибкой, примеры."""
    errors = sorted(set(re.findall(r"^(\S+?):(\d+):\d+: error(\[E\d+\])?: (.*)$", text, re.M))); ours = [e for e in errors if not e[0].startswith("/")]
    broken = sorted(set(re.findall(r"^error: could not compile `([^`]+)`", text, re.M)))
    examples = list(dict.fromkeys(f"{p}: {c} {m}"[:200] for p, _, c, m in ours + [e for e in errors if e not in ours]))[:6]
    kinds = {}
    for *_, c, _m in errors: kinds[c or "без номера"] = kinds.get(c or "без номера", 0) + 1
    lines = [l.strip()[:260] for l in text.splitlines() if l.strip()]; other = [] if errors else [l for l in lines if re.match(r"error|help|Caused|failed|perhaps|required", l)][:8] or lines[-4:]
    return {"ошибок в клоне": len(ours), "файлов клона с ошибкой": len({e[0] for e in ours}), "ошибок в библиотеке": len(errors) - len(ours), "пакеты с ошибкой": broken, "виды": kinds, "примеры": examples, "иначе": other}

def full(text):
    """Ошибки компилятора целиком, без повторов: место → текст с выдержкой из кода."""
    found = {}
    for line in text.splitlines():
        if line.startswith('{"reason":"compiler-message"'):
            m = json.loads(line)["message"]; at = next((s for s in m["spans"] if s["is_primary"]), None)
            if m["level"] == "error" and at: found.setdefault(f'{at["file_name"]}:{at["line_start"]}', m["rendered"])
    return found

def price(patch, text_of):
    """Цена правки: строк добавлено и убрано, файлов — отдельно в коде, в проверках и в списках зависимостей; и что в ней запрещено планом."""
    total, bad, path, place, checks = {k: [0, 0, set()] for k in ("код", "проверки", "зависимости")}, [], None, 0, 0
    for line in patch.splitlines():
        if line.startswith("+++ "): path = line[6:]; m = re.search(r"^#\[cfg\(test\)\]\n(?:#\[.*\n)*(?:pub(?:\(\w+\))? )?mod \w+ \{", text := text_of(path), re.M); tests = text[:m.start()].count("\n") + 1 if m else 10**9; continue
        if line.startswith(("--- ", "diff ", "index ", "new file", "deleted file", "\\")): bad += [line] if line.startswith(("new file", "deleted file")) else []; continue
        if line.startswith("@@"): place = int(re.search(r"\+(\d+)", line)[1]); continue
        kind = "зависимости" if path.endswith("Cargo.toml") else "проверки" if re.search(r"(^|/)(tests?|benches)(/|\.rs$)|_tests?\.rs$", path) or place > tests else "код"; mark, body = line[:1], line[1:]
        if mark in "+-" and mark: total[kind][mark == "-"] += 1; total[kind][2].add(path)
        if mark == "+" and re.search(r"#\[ignore|todo!|unimplemented!|unreachable!|\bunsafe\b|#!?\[allow|cfg\(any\(\)\)|panic!", body): bad.append(f"{path}: {line[:160]}")
        if mark in "+-" and mark: checks += (1 if mark == "+" else -1) * len(re.findall(r"\bassert|#\[test\]", body))
        place += mark != "-"
    if checks < 0: bad.append(f"проверок стало меньше на {-checks}")
    return {k: {"добавлено": a, "убрано": r, "файлов": len(f)} for k, (a, r, f) in total.items()}, bad

def why(xml, names):
    """Чем кончились названные проверки: начало сообщения об ошибке."""
    return {n: t for s in ET.fromstring(xml).iter("testsuite") for c in s.iter("testcase") if (n := f"{s.get('name')} {c.get('name')}") in names for x in c if x.tag in ("failure", "error") and (t := ((x.get("message") or "") + "\n" + (x.text or "")).strip()[:900])}

def outcomes(xml):
    """Проверка → прошла ли, по junit от nextest."""
    return {f"{s.get('name')} {c.get('name')}": not any(x.tag in ("failure", "error") for x in c) for s in ET.fromstring(xml).iter("testsuite") for c in s.iter("testcase")}

def stable(runs):
    """Два прогона одних проверок: что прошло оба раза и что оба раза нет."""
    names = set(runs[0]) & set(runs[1])
    return {n for n in names if runs[0][n] and runs[1][n]}, {n for n in names if not runs[0][n] and not runs[1][n]}

def compare(own, new):
    good, bad = stable(own); good2, bad2 = stable(new); seen = set(new[0]) | set(new[1])
    broke, gone = sorted(good & bad2), sorted(good - seen)
    return {"проверок, проходящих на своей": len(good), "из них проходят на общей": len(good & good2), "сломались": len(broke), "исчезли": len(gone), "то так, то эдак": len(good - good2 - bad2 - set(gone)), "починились": len(bad & good2), "какие сломались": broke[:40], "какие исчезли": gone[:10]}

def middle(spans, dead):
    """Где мерить дальше: середина самого широкого промежутка (прошла, сломалась), минуя ревизии, на которых клон не собрался; None — мерить больше нечего."""
    for lo, hi in sorted(spans, key=lambda s: s[0] - s[1]):
        free = [k for k in range(lo + 1, hi) if k not in dead]
        if free: return min(free, key=lambda k: abs(2 * k - lo - hi))

def main(clone, work, out):
    start, limit, only = time.time(), float(os.environ.get("LIMIT", "315")), os.environ.get("MODE", "matrix"); part, parts = map(int, os.environ.get("PART", "1/1").split("/")); left = lambda: limit - (time.time() - start) / 60
    env = dict(os.environ, CARGO_TERM_COLOR="never", CARGO_INCREMENTAL="0", CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0", CARGO_NET_GIT_FETCH_WITH_CLI="true", CARGO_NET_RETRY="5", CARGO_TARGET_DIR=str(work / "target"), GIT_TERMINAL_PROMPT="0")
    def run(*cmd, cwd=None, minutes=20.0, ok=False):
        try: p = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=max(1, minutes * 60)); code, text = p.returncode, p.stdout
        except subprocess.TimeoutExpired as e: code, text = -1, (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        if ok and code: raise RuntimeError(f"{' '.join(map(str, cmd))[:160]}: код {code}: {text[-800:]}")
        return code, text
    def git(d, *a):                                                        # только ответ: предупреждения git идут отдельно
        p = subprocess.run(["git", "-C", str(d), *a], env=env, capture_output=True, text=True, errors="replace", timeout=1200)
        if p.returncode: raise RuntimeError(f"git {' '.join(a)[:120]}: {p.stderr[-400:]}")
        return p.stdout
    def show(sha, path):
        try: return git(lib, "show", f"{sha}:{path}")
        except RuntimeError: return ""
    again = os.environ.get("ROUND", ""); fix, harm = (HERE / d / f"{clone}.patch" for d in (("fixed", "fixed/mutants") if again == "fixed" else ("patches", "mutants")))      # fixed — правка после независимого проверяющего (DEVIATIONS.md, п. 7); её неверные правки — п. 9
    plan = json.loads((HERE / "layers.json").read_text()); me = plan["клоны"][clone]; tree, lib = work / "clone", work / "lib.git"
    answer = {"клон": clone, "снимок": me["снимок"], "часть": f"{part}/{parts}"}
    def save(): answer["минут всего"] = round((time.time() - start) / 60, 1); (out / f"{only}{again}.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n")
    tree.mkdir(parents=True); git(tree, "init", "-q"); git(tree, "remote", "add", "origin", SITE + clone); git(tree, "fetch", "-q", "--depth", "1", "origin", me["снимок"]); git(tree, "checkout", "-q", "FETCH_HEAD")
    if (tree / ".gitmodules").exists(): run("git", "-C", tree, "submodule", "update", "-q", "--init", "--recursive", "--depth", "1")
    run("git", "clone", "-q", "--bare", "--filter=blob:none", SITE + LIB, lib, ok=True)
    own = sources((tree / "Cargo.lock").read_text()); manifests = [tree / f for f in git(tree, "ls-files", "*Cargo.toml", ".cargo/config.toml").split()]
    declared = {m[1] for f in manifests for m in REV.findall(f.read_text())}; mine = next((s for s in own[LIB] if any(s.startswith(d) for d in declared)), None)
    answer.update({"хранилища издателя": {r: sorted(s[:12] for s in v) for r, v in own.items()}, "записано без rev": sorted({l.strip()[:160] for f in manifests for l in f.read_text().splitlines() if "storytold/" in l and "git" in l and "rev" not in l})[:6],
                   "ставит себе": sorted({l.strip()[:300] for f in (tree / ".github").rglob("*.yml") for l in f.read_text(errors="replace").splitlines() if "apt-get install" in l or "apt install" in l})[:4] if (tree / ".github").exists() else [], "своя ревизия": (mine or "?")[:12]}); save()

    def settle(root, files, held, made):
        """Списки зависимостей папки root переводятся на ревизии слоя; возвращает число замен."""
        change = {old: made[repo] for repo, shas in held.items() if repo in made for old in shas}; count = 0
        for f in files: text, n = swap(f.read_text(), change); count += n; f.write_text(text) if n else None
        return count
    def put(sha):
        """Клон как опубликован; если назван слой — с моей правкой и ревизиями слоя, и клоны-соседи, чьи пакеты он берёт, — так же."""
        git(tree, "checkout", "-q", "--", "."); made, count = {}, 0
        if sha and fix.exists(): git(tree, "apply", "--whitespace=nowarn", str(fix))
        if sha:
            made = layer(show(sha, "Cargo.lock"), show(sha, "Cargo.toml"), sha); count = settle(tree, manifests, own, made)
            for name in beside((tree / "Cargo.toml").read_text(), plan["клоны"]):
                near = work / name; snap = plan["клоны"][name]["снимок"]
                if not near.exists(): near.mkdir(); git(near, "init", "-q"); git(near, "remote", "add", "origin", SITE + name); git(near, "fetch", "-q", "--depth", "1", "origin", snap); git(near, "checkout", "-q", "FETCH_HEAD")
                git(near, "checkout", "-q", "--", "."); its = HERE / "patches" / f"{name}.patch"
                if its.exists(): git(near, "apply", "--whitespace=nowarn", str(its))
                answer.setdefault("соседи", {})[name] = {"снимок": snap[:12], "с правкой": its.exists(), "заменено номеров": settle(near, [near / f for f in git(near, "ls-files", "*Cargo.toml").split()], sources((near / "Cargo.lock").read_text()), made)}
        return made, count
    def refresh(root, sha):
        """Свои копии кусков слоя подтягиваются к его ревизии слиянием; перемены клона в них остаются. Новый или исчезнувший файл — повод остановиться, а не догадываться."""
        made, done = layer(show(sha, "Cargo.lock"), show(sha, "Cargo.toml"), sha), {}
        for name, (folder, repo) in copies(root, show(sha, "Cargo.toml")).items():
            (old,), new, bare = own[repo], made[repo], work / f"{repo}.git"
            if not bare.exists(): run("git", "clone", "-q", "--bare", "--filter=blob:none", SITE + repo, bare, ok=True); git(bare, "fetch", "-q", "origin", old, new)
            place = next(f[:-len("Cargo.toml")] for f in git(bare, "ls-tree", "-r", "--name-only", new).splitlines() if f.endswith(f"/{name}/Cargo.toml"))
            lists = [set(git(bare, "ls-tree", "-r", "--name-only", s, place + "src/").splitlines()) for s in (old, new)] + [{place + str(f.relative_to(tree / folder)) for f in (tree / folder / "src").rglob("*") if f.is_file()}]
            if not lists[0] == lists[1] == lists[2]: raise RuntimeError(f"копия {name}: разные списки файлов {[sorted(l ^ lists[1]) for l in lists]}")
            it = done[name] = {"было": old[:12], "стало": new[:12], "файлов": len(lists[1]), "столкновений": 0, "перемены клона": [0, 0], "подтянуто": [0, 0], "список зависимостей куска": changed(*(git(bare, "show", f"{s}:{place}Cargo.toml") for s in (old, new)))}
            for f in sorted(lists[1]):
                base, theirs = (git(bare, "show", f"{s}:{f}") for s in (old, new)); target = tree / folder / f[len(place):]; ours = target.read_text(); text, clash = merge(base, ours, theirs); target.write_text(text)
                it["столкновений"] += clash; it["перемены клона"] = [a + b for a, b in zip(it["перемены клона"], changed(base, ours))]; it["подтянуто"] = [a + b for a, b in zip(it["подтянуто"], changed(ours, text))]
        return done
    def fill(sha):
        """Остальное от слоя: список подмен и версии чужих пакетов — не старее, чем у библиотеки."""
        pulled = refresh((tree / "Cargo.toml").read_text(), sha); text, added, gone = patches((tree / "Cargo.toml").read_text(), show(sha, "Cargo.toml"), sha); (tree / "Cargo.toml").write_text(text)
        lock, raised = lift((tree / "Cargo.lock").read_text(), show(sha, "Cargo.lock"), set(tomllib.loads(text)["patch"]["crates-io"])); (tree / "Cargo.lock").write_text(lock)
        return {"подмен добавлено": added, "подмен убрано": gone, "поднять": raised, **({"свои копии кусков слоя": pulled} if pulled else {})}
    def lifted(more):
        if "поднять" in more: now = (tree / "Cargo.lock").read_text(); want = more.pop("поднять"); more.update({"поднять пакетов": len(want), "поднялось": sum(f'name = "{n}"\nversion = "{v}"' in now for n, _, v in want)})
        return more
    def attempt(sha, minutes, full=False, keep=True):
        made, count = put(sha); began = time.time(); more = fill(sha) if full else {}
        code, text = run("cargo", "check", "--workspace", "--message-format", "short", *(["--keep-going"] if keep else []), *([] if sha else ["--locked"]), cwd=tree, minutes=min(minutes, left()))
        lock = sources((tree / "Cargo.lock").read_text())
        return {"код": code, "минут": round((time.time() - began) / 60, 1), "заменено номеров": count, "ошибки сочтены все": keep, **lifted(more), "ревизий craft-libs в сборке": len(lock.get(LIB, [])), **said(text)}
    def tests(share):
        """Проверки клона по два раза; у большого набора — постоянная доля, выбранная по имени, одна и та же в обеих ветвях."""
        began = time.time(); config = ["--workspace", "--config-file", HERE / "nextest.toml", "--profile", "neu"]
        code, text = run("cargo", "test", "--no-run", "--workspace", "--message-format", "short", cwd=tree, minutes=min(200, left()))
        if code: return None, share, {"не собрались": said(text), "код": code}
        ready = round((time.time() - began) / 60, 1); total = int((re.findall(r'"test-count":(\d+)', run("cargo", "nextest", "list", "--message-format", "json", *config, cwd=tree)[1]) or [0])[0])
        share = share or max(1, math.ceil(total / 3000)); runs = []
        for _ in range(2):
            xml = tree / "target/nextest/neu/junit.xml"; xml.unlink(missing_ok=True)
            code, text = run("xvfb-run", "-a", "cargo", "nextest", "run", "--no-fail-fast", "--partition", f"hash:1/{share}", *config, cwd=tree, minutes=min(60, left()))
            if not xml.exists(): return None, share, {"не дошли до конца": [l[:220] for l in text.splitlines() if l.strip()][-4:], "код": code, "всего проверок": total, "доля": f"1/{share}", "сборка, минут": ready}
            runs.append(outcomes(xml.read_text()))
        good, bad = stable(runs)
        return runs, share, {"всего проверок": total, "доля": f"1/{share}", "запущено": len(runs[0]), "прошли оба раза": len(good), "не прошли оба раза": len(bad), "сборка, минут": ready, "минут": round((time.time() - began) / 60, 1), "примеры непрошедших": sorted(bad)[:12]}

    fresh = plan["свежая"]
    if only == "who":                                                        # кто приносит в сборку вторую ревизию библиотеки; без сборки, только разбор зависимостей
        answer["в самой библиотеке"] = lodgers(show(fresh, "Cargo.lock"), fresh); answer["как опубликован"] = lodgers((tree / "Cargo.lock").read_text(), mine)
        put(fresh); fill(fresh); answer["код"], text = run("cargo", "metadata", "--format-version", "1", "--quiet", cwd=tree); answer["на свежей, полный слой"] = lodgers((tree / "Cargo.lock").read_text(), fresh); save(); return
    def loud(*extra):
        """Проверка компилятором с полными текстами ошибок."""
        began = time.time(); p = subprocess.run(["cargo", "check", "--workspace", "--keep-going", "--message-format", "json", *extra], cwd=tree, env=env, capture_output=True, text=True, errors="replace", timeout=max(60, 60 * min(100, left()))); found = full(p.stdout)
        return {"код": p.returncode, "минут": round((time.time() - began) / 60, 1), "ошибок": len(found), "в библиотеке": sum(k.startswith("/") for k in found), "пакеты с ошибкой": sorted(set(re.findall(r"could not compile `([^`]+)`", p.stderr))), "иначе": said(p.stderr)["иначе"] if p.returncode and not found else []}, found
    config, xml = ["--config-file", HERE / "nextest.toml", "--profile", "neu"], tree / "target/nextest/neu/junit.xml"
    def once(pick, *where):
        xml.unlink(missing_ok=True); code, text = run("xvfb-run", "-a", "cargo", "nextest", "run", *(where or ["--workspace"]), "--no-fail-fast", "-E", pick, *config, cwd=tree, minutes=min(80, left()))
        return (outcomes(xml.read_text()), None) if xml.exists() else (None, [l[:220] for l in text.splitlines() if l.startswith("error")][:4] or [text[-300:]])
    def judge():
        """Судья под сомнением: замечают ли проверки клона заведомо неверную правку на том же месте (mutants/КЛОН.patch поверх моей)."""
        names = set()
        for f in re.findall(r"^\+\+\+ b/(.+)$", harm.read_text(), re.M):
            d = (tree / f).parent
            while not ((d / "Cargo.toml").exists() and "package" in tomllib.loads((d / "Cargo.toml").read_text())): d = d.parent
            names.add(tomllib.loads((d / "Cargo.toml").read_text())["package"]["name"])
        ours = {p["name"] for l in run("cargo", "metadata", "--no-deps", "--format-version", "1", "--quiet", cwd=tree)[1].splitlines() if l.startswith("{") for p in json.loads(l)["packages"]}
        pick = " + ".join(f"rdeps(={n})" for n in sorted(names)) if names <= ours else "all()"; good, stop = once(pick)          # кусок вне состава клона nextest по имени не знает: тогда все проверки
        if good: git(tree, "apply", "--whitespace=nowarn", str(harm)); bad, stop = once(pick)
        if stop: return {"пакеты": sorted(names), "не измерено": stop}
        caught = sorted(n for n in good if good[n] and bad.get(n) is False); sure = once(" + ".join(f"test(={n.split(' ', 1)[1]})" for n in caught[:40]))[0] if caught else {}
        return {"пакеты": sorted(names), "проверок": len(good), "покраснели": len(caught), "покраснели и во второй раз": (twice := [n for n in caught[:40] if (sure or {}).get(n) is False]), "замечена": bool(twice)}
    def cause():
        """Причина — опыт, а не чтение: в библиотеке возвращают одну перемену (undo/ИМЯ.patch) и смотрят, какие из сломавшихся проверок снова проходят."""
        mine = json.loads((HERE / "causes.json").read_text())["проверки"][clone]; pick = " + ".join(f"test(={n})" for n in sorted(mine)); got = answer["причины"] = {}
        seen, stop = once(pick); got["как есть"] = seen or stop; save()                                                 # сначала сборка: до неё cargo исходников библиотеки ещё не скачал
        if stop: return
        place = next(p for p in Path(env.get("CARGO_HOME") or Path.home() / ".cargo").glob(f"git/checkouts/{LIB}-*/*") if fresh.startswith(p.name))
        for name in sorted({u for _, u in mine.values() if u}):
            undo = HERE / "undo" / f"{name}.patch"; tops = {re.match(r"crates/[^/]+", f)[0] for f in re.findall(r"^\+\+\+ b/(.+)$", undo.read_text(), re.M)}
            again = [x for d in sorted(tops) for x in ("-p", tomllib.loads((place / d / "Cargo.toml").read_text())["package"]["name"])]     # cargo считает код из git неизменным: изменённые куски надо собрать заново самим
            run("git", "apply", "--whitespace=nowarn", undo, cwd=place, ok=True); run("cargo", "clean", *again, cwd=tree, ok=True); seen, stop = once(pick); got[name] = seen or stop; save()
            run("git", "apply", "-R", "--whitespace=nowarn", undo, cwd=place, ok=True); run("cargo", "clean", *again, cwd=tree, ok=True)
    if only == "cause": put(fresh); fill(fresh); cause(); save(); return
    if only == "theirs":                                                     # те же сломавшиеся проверки на том переводе, который издатель сделал сам: его код, его ревизия библиотеки
        known = json.loads((HERE / "causes.json").read_text()); tip = known["конец у издателя"][clone]; git(tree, "fetch", "-q", "--depth", "1", "origin", tip); git(tree, "checkout", "-q", "-f", "FETCH_HEAD")
        seen, stop = once(" + ".join(f"test(={n})" for n in sorted(known["проверки"][clone]))); answer["у издателя"] = {"конец": tip[:12], "ревизии библиотеки": sorted(s[:12] for s in sources((tree / "Cargo.lock").read_text())[LIB]), "проверки": seen or stop}; save(); return
    if only == "when":                                                       # после какой перемены библиотеки проверка перестала проходить: деление пополам по главной линии её истории
        known = json.loads((HERE / "causes.json").read_text())["искать"][clone]; names = known["группы"][part - 1]; where = [x for n in known["пакеты"] for x in ("-p", n)]
        line = [mine, *git(lib, "rev-list", "--first-parent", "--reverse", f"{mine}..{fresh}").split()]; span, dead = {n: [0, len(line) - 1] for n in names}, set(); answer["ревизий на линии"], answer["шаги"] = len(line), []
        def step(k):
            put(line[k]); fill(line[k]); began = time.time(); seen, stop = once(" + ".join(f"test(={n})" for n in names), *where); got = {n.split(" ", 1)[1]: ok for n, ok in (seen or {}).items()}
            answer["шаги"].append({"место": k, "ревизия": line[k][:12], "минут": round((time.time() - began) / 60, 1), "прошли": sorted(n for n in got if got[n]), "сломаны": sorted(n for n in got if not got[n]), **({"не собралось": stop} if stop else {})}); save()
            gone = [x for n in sorted({p["name"] for p in tomllib.loads((tree / "Cargo.lock").read_text())["package"] if f"/{LIB}" in p.get("source", "")}) for x in ("-p", n)]; run("cargo", "clean", *gone, cwd=tree); return got          # место на диске: сборка каждой ревизии отдельная
        last, first = step(len(line) - 1), step(0); answer["не повторилось на краях"] = [n for n in names if not (first.get(n) is True and last.get(n) is False)]
        for n in answer["не повторилось на краях"]: del span[n]
        while left() > 45 and (k := middle(span.values(), dead)) is not None:
            got, moved = step(k), False
            for n, s in span.items():
                if s[0] < k < s[1] and got.get(n) is not None: s[0 if got[n] else 1] = k; moved = True
            if not moved: dead.add(k)
            answer["промежутки"] = {n: {"прошла": line[a][:12], "сломалась": line[b][:12], "перемен между ними": b - a, "первая сломанная": git(lib, "show", "-s", "--format=%cs %s", line[b]).strip()[:200]} for n, (a, b) in span.items()}; save()
        save(); return
    if only == "move":                                                       # клон с правкой на свежей ревизии, полный слой: что говорит компилятор о коде и о проверках
        put(fresh); more = fill(fresh); answer["цена"], bad = price(fix.read_text(), lambda f: (tree / f).read_text()) if fix.exists() else (None, []); answer["запрещённое"] = bad
        answer["код"], one = loud(); answer["код"].update({**lifted(more), "ревизий craft-libs в сборке": len(sources((tree / "Cargo.lock").read_text()).get(LIB, []))}); save(); answer["проверки"], two = loud("--tests", "--examples"); two = {k: v for k, v in two.items() if k not in one}; answer["ошибок только в проверках"] = len(two); save()
        (out / f"errors{again}.txt").write_text("".join(f"##### {part}\n" + "\n".join(v[:2600] for v in e.values()) + "\n" for part, e in (("код", one), ("проверки", two)) if e)); return
    if only == "judge": put(fresh); fill(fresh); answer["судья"] = judge(); save(); return      # одна только проверка судьи, без сравнения ревизий
    if only == "tests":                                                      # своя ревизия как опубликована и свежая с правкой, проверки клона
        put(None); first, share, answer["своя"] = tests(0); save(); put(fresh); more = fill(fresh); second, _, it = tests(share); answer["общая"] = {**lifted(more), **it}
        if first and second: answer["сравнение"] = compare(first, second); answer["почему сломались"] = why((tree / "target/nextest/neu/junit.xml").read_text(), set(answer["сравнение"]["какие сломались"]))
        save()
        if second and harm.exists(): answer["судья"] = judge()
        save(); return
    base = answer["как опубликован"] = attempt(None, 90); save()
    every, lost = {}, []
    for name in {fresh} | {r for c in plan["клоны"].values() for r in c["ревизии"]}:
        code, sha = run("git", "-C", lib, "rev-parse", "-q", "--verify", name + "^{commit}"); sha = sha.strip().split()[-1] if code == 0 else ""
        if code: lost.append(name[:12])
        else: every[sha] = git(lib, "show", "-s", "--format=%cI", sha).strip().split()[-1]
    order = sorted(every, key=every.get, reverse=True); order = [mine, *[s for s in order if s != mine][part - 1::parts]]
    answer["не нашлись ревизии"] = lost; answer["ревизии"] = {}
    for sha in order:                                                      # первая — своя же: ни замена номеров, ни полный слой ничего ломать не должны
        if left() < 12: answer["не успел"] = [s[:12] for s in order if s[:12] not in answer["ревизии"]]; break
        it = answer["ревизии"][sha[:12]] = {"дата": every[sha], "номера": attempt(sha, 60, False, keep := sha in (mine, fresh) or bool(base["код"]))}; save()   # на остальных ревизиях важно одно: собрался или нет
        if sha == mine or it["номера"]["код"]: it["полный слой"] = attempt(sha, 60, True, keep); save()

if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
