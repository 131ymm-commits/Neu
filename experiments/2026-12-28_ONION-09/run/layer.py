"""ONION-09: клон, поправленный под общий внутренний слой (за основу взят сценарий ONION-07). Внутри контейнера: python3 layer.py КЛОН РАБОЧАЯ_ПАПКА ПАПКА_ОТВЕТА
Слой — ревизия craft-libs и те ревизии остальных хранилищ издателя, которые она сама держит. Полный слой — ещё и её список подмен [patch] и версии чужих пакетов,
на которых стоит она сама (DEVIATIONS.md, п. 1). Номера, список подмен и версии меняет сценарий; код клона меняет только правка run/patches/КЛОН.patch."""
import json, math, os, re, subprocess, sys, time, tomllib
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
    fix, harm = (HERE / d / f"{clone}.patch" for d in ("patches", "mutants")); again = os.environ.get("ROUND", "")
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

    def put(sha):
        """Клон как опубликован; если назван слой — с его ревизиями."""
        git(tree, "checkout", "-q", "--", "."); made, count = {}, 0
        if sha and fix.exists(): git(tree, "apply", "--whitespace=nowarn", str(fix))
        if sha:
            made = layer(show(sha, "Cargo.lock"), show(sha, "Cargo.toml"), sha); change = {old: made[repo] for repo, shas in own.items() if repo in made for old in shas}
            for f in manifests: text, n = swap(f.read_text(), change); count += n; f.write_text(text) if n else None
        return made, count
    def fill(sha):
        """Остальное от слоя: список подмен и версии чужих пакетов — не старее, чем у библиотеки."""
        text, added, gone = patches((tree / "Cargo.toml").read_text(), show(sha, "Cargo.toml"), sha); (tree / "Cargo.toml").write_text(text)
        lock, raised = lift((tree / "Cargo.lock").read_text(), show(sha, "Cargo.lock"), set(tomllib.loads(text)["patch"]["crates-io"])); (tree / "Cargo.lock").write_text(lock)
        return {"подмен добавлено": added, "подмен убрано": gone, "поднять": raised}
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
    def judge():
        """Судья под сомнением: замечают ли проверки клона заведомо неверную правку на том же месте (mutants/КЛОН.patch поверх моей)."""
        names, config, xml = set(), ["--config-file", HERE / "nextest.toml", "--profile", "neu"], tree / "target/nextest/neu/junit.xml"
        for f in re.findall(r"^\+\+\+ b/(.+)$", harm.read_text(), re.M):
            d = (tree / f).parent
            while not ((d / "Cargo.toml").exists() and "package" in tomllib.loads((d / "Cargo.toml").read_text())): d = d.parent
            names.add(tomllib.loads((d / "Cargo.toml").read_text())["package"]["name"])
        def once(pick):
            xml.unlink(missing_ok=True); code, text = run("xvfb-run", "-a", "cargo", "nextest", "run", "--workspace", "--no-fail-fast", "-E", pick, *config, cwd=tree, minutes=min(80, left()))
            return (outcomes(xml.read_text()), None) if xml.exists() else (None, [l[:220] for l in text.splitlines() if l.startswith("error")][:4] or [text[-300:]])
        pick = " + ".join(f"rdeps(={n})" for n in sorted(names)); good, stop = once(pick)
        if good: git(tree, "apply", "--whitespace=nowarn", str(harm)); bad, stop = once(pick)
        if stop: return {"пакеты": sorted(names), "не измерено": stop}
        caught = sorted(n for n in good if good[n] and bad.get(n) is False); sure = once(" + ".join(f"test(={n.split(' ', 1)[1]})" for n in caught[:40]))[0] if caught else {}
        return {"пакеты": sorted(names), "проверок": len(good), "покраснели": len(caught), "покраснели и во второй раз": (twice := [n for n in caught[:40] if (sure or {}).get(n) is False]), "замечена": bool(twice)}
    if only == "move":                                                       # клон с правкой на свежей ревизии, полный слой: что говорит компилятор о коде и о проверках
        put(fresh); more = fill(fresh); answer["цена"], bad = price(fix.read_text(), lambda f: (tree / f).read_text()) if fix.exists() else (None, []); answer["запрещённое"] = bad
        answer["код"], one = loud(); answer["код"].update({**lifted(more), "ревизий craft-libs в сборке": len(sources((tree / "Cargo.lock").read_text()).get(LIB, []))}); save(); answer["проверки"], two = loud("--tests", "--examples"); two = {k: v for k, v in two.items() if k not in one}; answer["ошибок только в проверках"] = len(two); save()
        (out / f"errors{again}.txt").write_text("".join(f"##### {part}\n" + "\n".join(v[:2600] for v in e.values()) + "\n" for part, e in (("код", one), ("проверки", two)) if e)); return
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
