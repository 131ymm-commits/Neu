"""ONION-07: клон на общем внутреннем слое. Внутри контейнера: python3 layer.py КЛОН РАБОЧАЯ_ПАПКА ПАПКА_ОТВЕТА
Слой — ревизия craft-libs и те ревизии остальных хранилищ издателя, которые она сама держит. Код клона не правится: меняются только номера ревизий в Cargo.toml."""
import json, os, re, subprocess, sys, time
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

def said(text):
    """Что сказал компилятор: ошибки в коде клона (путь относительный) и в библиотеке, пакеты с ошибкой, примеры."""
    errors = sorted(set(re.findall(r"^(\S+?):(\d+):\d+: error(\[E\d+\])?: (.*)$", text, re.M))); ours = [e for e in errors if not e[0].startswith("/")]
    broken = sorted(set(re.findall(r"^error: could not compile `([^`]+)`", text, re.M)))
    examples = list(dict.fromkeys(f"{p}: {c} {m}"[:200] for p, _, c, m in ours + [e for e in errors if e not in ours]))[:6]
    kinds = {}
    for *_, c, _m in errors: kinds[c or "без номера"] = kinds.get(c or "без номера", 0) + 1
    other = [] if errors else [l[:220] for l in text.splitlines() if l.strip()][-8:]
    return {"ошибок в клоне": len(ours), "файлов клона с ошибкой": len({e[0] for e in ours}), "ошибок в библиотеке": len(errors) - len(ours), "пакеты с ошибкой": broken, "виды": kinds, "примеры": examples, "иначе": other}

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
    start, limit, only = time.time(), float(os.environ.get("LIMIT", "300")), int(os.environ.get("MATRIX", "99")); left = lambda: limit - (time.time() - start) / 60
    env = dict(os.environ, CARGO_TERM_COLOR="never", CARGO_INCREMENTAL="0", CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0", CARGO_NET_GIT_FETCH_WITH_CLI="true", CARGO_NET_RETRY="5", CARGO_TARGET_DIR=str(work / "target"), GIT_TERMINAL_PROMPT="0")
    def run(*cmd, cwd=None, minutes=20.0, ok=False):
        try: p = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=max(1, minutes * 60)); code, text = p.returncode, p.stdout
        except subprocess.TimeoutExpired as e: code, text = -1, (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        if ok and code: raise RuntimeError(f"{' '.join(map(str, cmd))[:160]}: код {code}: {text[-800:]}")
        return code, text
    git = lambda d, *a: run("git", "-C", d, *a, ok=True)[1]
    plan = json.loads((HERE / "layers.json").read_text()); me = plan["клоны"][clone]; tree, lib = work / "clone", work / "lib.git"
    answer = {"клон": clone, "снимок": me["снимок"]}
    def save(): answer["минут всего"] = round((time.time() - start) / 60, 1); (out / "layer.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n")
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
        if sha:
            lock = run("git", "-C", lib, "show", f"{sha}:Cargo.lock"); toml = run("git", "-C", lib, "show", f"{sha}:Cargo.toml")[1]
            made = layer(lock[1] if lock[0] == 0 else "", toml, sha); change = {old: made[repo] for repo, shas in own.items() if repo in made for old in shas}
            for f in manifests: text, n = swap(f.read_text(), change); count += n; f.write_text(text) if n else None
        return made, count
    def attempt(sha, everything, minutes):
        made, count = put(sha); began = time.time()
        code, text = run("cargo", "check", "--workspace", "--keep-going", "--message-format", "short", *(["--all-targets"] if everything else []), *([] if sha else ["--locked"]), cwd=tree, minutes=min(minutes, left()))
        lock = sources((tree / "Cargo.lock").read_text())
        return {"код": code, "минут": round((time.time() - began) / 60, 1), "заменено номеров": count, "слой": {r: s[:12] for r, s in made.items()}, "ревизий craft-libs в сборке": len(lock.get(LIB, [])), **said(text)}
    def tests(skip):
        runs, began = [], time.time()
        for _ in range(2):
            xml = work / "target/nextest/neu/junit.xml"; xml.unlink(missing_ok=True)
            code, text = run("xvfb-run", "-a", "cargo", "nextest", "run", "--workspace", "--no-fail-fast", "--config-file", HERE / "nextest.toml", "--profile", "neu", *[x for s in skip for x in ("--exclude", s)], cwd=tree, minutes=min(120, left()))
            if not xml.exists(): return None, {"не запустились": [l[:220] for l in text.splitlines() if l.strip()][-8:], "код": code}
            runs.append(outcomes(xml.read_text()))
        good, bad = stable(runs)
        return runs, {"проверок": len(runs[0]), "прошли оба раза": len(good), "не прошли оба раза": len(bad), "минут": round((time.time() - began) / 60, 1), "примеры непрошедших": sorted(bad)[:12]}

    base = answer["своя"] = attempt(None, True, 150); save()
    skip = base["пакеты с ошибкой"]; first, answer["своя"]["проверки"] = tests(skip); save()
    fresh = plan["свежая"]; new = answer["общая"] = attempt(fresh, True, 100); save()
    if set(new["пакеты с ошибкой"]) <= set(skip) and (new["код"] == 0 or skip) and first:
        second, answer["общая"]["проверки"] = tests(skip); answer["сравнение"] = compare(first, second) if second else None; save()
    every, lost = {}, []
    for name in {fresh} | {r for c in plan["клоны"].values() for r in c["ревизии"]}:
        code, full = run("git", "-C", lib, "rev-parse", "-q", "--verify", name + "^{commit}")
        if code: lost.append(name[:12])
        else: every[full.strip()] = git(lib, "show", "-s", "--format=%cI", full.strip()).strip()
    order = sorted(every, key=every.get, reverse=True); order = [s for s in dict.fromkeys([mine, fresh, *order]) if s in every][:only + 2]
    answer["не нашлись ревизии"] = lost; answer["ревизии"] = {}
    for sha in order:                                                      # первая — своя же, через замену: сама замена ничего ломать не должна
        if left() < 12: answer["не успел"] = [s[:12] for s in order if s[:12] not in answer["ревизии"]]; break
        answer["ревизии"][sha[:12]] = {"дата": every[sha], **attempt(sha, False, 60)}; save()
    save()

if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
