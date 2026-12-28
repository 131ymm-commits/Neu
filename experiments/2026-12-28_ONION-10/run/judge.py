"""ONION-10: судья. Одни и те же вопросы отдельной программе (Р) и химере (Х), каждой по два раза, на одной машине и без сети.
  python3 -B judge.py КЛОН own             только Р, дважды: какие вопросы годны (до первой сверки с химерой)
  python3 -B judge.py КЛОН ВИД [ВИД…]      Р, Х, Р, Х; ВИД — «обычная», «закреплённая», «порча 3» … (папка /cache/x/ВИД с файлом chimera) или «О» — та же программа, собранная одна из общей базы: отличает «другая база» от «в одном файле»
Вопросы — ask/КЛОН.json: разговоры (сеансы просьб к режиму для агентов) и файлы (команды и то, что они создали). Третий судья — собственные проверки программы из архива nextest.
Каждый прогон начинается с пустой домашней папки по одному и тому же пути; программа лежит по одному и тому же пути; настенные часы у всех стоят на одной минуте."""
import json, os, re, shutil, subprocess, sys, time
import xml.etree.ElementTree as ET
from pathlib import Path
from talk import Talk
import unpack as U
HERE = Path(__file__).resolve().parent; PAST = HERE.parents[1] / "2026-12-28_ONION-09/run"; sys.path.insert(0, str(PAST)); import layer as L
WORK, OUT, CACHE, ALSO = (Path(os.environ.get(k, v)) for k, v in (("WORK", "/work"), ("OUT", "/out"), ("CACHE", "/cache"), ("ALSO", "/also")))
ASK, SPOT = Path(os.environ.get("ASK", HERE / "ask")), Path(os.environ.get("SPOT", "/tmp/spot"))
CLOCK = Path(os.environ.get("CLOCK", "/tmp/clock.so"))                       # настенные часы стоят на одной минуте (clock.c)
MASKS = [(re.compile(p), s) for p, s in ((r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "UUID"), (r"\.tmp[A-Za-z0-9]{6}", ".tmp"), (r"(?<=1798459200000-)\d+|\d+(?=-18f5691d1f088000)", "ПРОЦЕСС"),
    (r"/work/(?:clones/[\w-]+|chimera)/target/release/build/([\w-]+)/[0-9a-f]{16}", r"/СБОРКА/\1"), (r"(?<=CPU path tracer, )\d+\.\d+ s", "ВРЕМЯ"),
    (r'(\\*"(?:ms|duration_ms|layoutMs|cookMs|countMs|lastAppendMs|openSeconds|render_fps|frames_per_second|(?:render|wall|encode|write|encode_write)_seconds)\\*":\s*)[\d.]+(?:e-?\d+)?', r"\1ВРЕМЯ"), (r'(ВРЕМЯ,\s*\\*"seconds\\*":\s*)[\d.]+(?:e-?\d+)?', r"\1ВРЕМЯ"), (r'(\\*"seconds\\*":\s*)[\d.]+(?:e-?\d+)?(?=,\s*\\*"timing)', r"\1ВРЕМЯ"),
    (r"((?:exported \S+|rendered \d+x\d+|snapshot: done|done: [^\n\\]*) in )[\d.]+(?= ?m?s\b)", r"\1ВРЕМЯ"), (r"(\(\d+×\d+, )[\d.]+(?= ms, )", r"\1ВРЕМЯ"), (r"export took [^\n\"\\]*", "export took ВРЕМЯ"))]
# «ПРОЦЕСС»: soundcraft и filmcraft кладут в имена папок номер процесса рядом со временем, а время стоит. «СБОРКА» и время рисования у texturecraft добавлены после первого круга (DEVIATIONS.md, п. 14)
# Остальное время — после проверки отчёта (п. 29): только поля, которые программа измеряет сама. «seconds» как настройка (photocraft, actions.setPlayback) остаётся; стирается лишь рядом с render_fps и timing
def plain(text):
    for p, s in MASKS: text = p.sub(s, text)
    return text
def env(): return {"PATH": "/usr/bin:/bin", "HOME": str(SPOT / "home"), "LANG": "C.UTF-8", "TZ": "UTC", "TMPDIR": str(SPOT / "tmp"), "LD_PRELOAD": str(CLOCK)}
def fresh(app, file):
    """Чистое место: программа и пустые папки. Имя химеры — жёсткая ссылка на неё."""
    shutil.rmtree(SPOT, ignore_errors=True); [(SPOT / d).mkdir(parents=True) for d in ("bin", "home", "tmp", "room")]; shutil.copy2(file, SPOT / "whole"); os.link(SPOT / "whole", SPOT / "bin" / app); return SPOT / "bin" / app

def talk(it, app, file, found):
    """Сеанс: просьбы по очереди одной и той же запущенной программе. Не ответила вовремя — «молчит», и дальше свежий запуск."""
    exe = fresh(app, file); room = SPOT / "room"
    for name, text in it.get("вход", {}).items(): (room / name).write_text(text)
    real = lambda args: json.loads(json.dumps(args).replace("{r}", str(room)))
    def begin():
        """Свежий запуск; подготовка (новый документ) повторяется при каждом, иначе после первой же замолчавшей команды остальные спрашивались бы у пустой программы."""
        t = Talk([exe, *(w.replace("{r}", str(room)) for w in it["слова"])], env(), room); hello = plain(t.raw) if t.hello else "молчит"
        return t, [hello, *(plain(t.raw) if t.ask("tools/call", {"name": tool, "arguments": real(args)}, it.get("ждать", 20)) else "молчит" for tool, args in (it.get("сначала", []) if t.hello else []))]
    t, first = begin(); seen = {}; found.update({f'{it["имя"]}: {f"подготовка {i}" if i else "приветствие"}': a for i, a in enumerate(first)})
    if "список" not in it.get("без", []): found[f'{it["имя"]}: список инструментов'] = plain(json.dumps(t.tools(), ensure_ascii=False)) if t.hello else "молчит"
    for tool, args in it["просьбы"]:
        k = f"{tool} {json.dumps(args, ensure_ascii=False)}"; seen[k] = seen.get(k, 0) + 1; k = f'{it["имя"]}: {k}' + (f" · {seen[k]}" if seen[k] > 1 else "")
        if not t.alive(): t.close(); t, _ = begin()
        m = t.ask("tools/call", {"name": tool, "arguments": real(args)}, it.get("ждать", 20)); found[k] = plain(t.raw) if m else ("закончилась" if not t.alive() else "молчит")
        if not m: t.close(); t, _ = begin()
    t.close(); files(it["имя"], found)
def files(title, found):
    """Что программа оставила в рабочей и в домашней папке: список имён и, отдельным вопросом, содержимое каждого файла (небольшой текст — целиком, остальное — размер и отпечаток; у сжатого — ещё отпечаток содержимого)."""
    def said(f):
        b = f.read_bytes()
        try: return plain(b.decode()) if len(b) <= 300_000 else 1 / 0
        except (UnicodeDecodeError, ZeroDivisionError): return U.said(b)
    for place, d in (("папка", SPOT / "room"), ("дом", SPOT / "home")):
        got = {plain(str(f.relative_to(d))): f for f in sorted(d.rglob("*")) if f.is_file() and not f.is_symlink() and ".cache" not in f.relative_to(d).parts}; found[f"{title}: {place}"] = json.dumps(sorted(got), ensure_ascii=False)
        for name, f in list(got.items())[:200]: found[f"{title}: {place}/{name}"] = said(f)
def make(it, app, file, found):
    """Команды, которые создают файлы: код выхода, вывод и все файлы побайтно."""
    exe = fresh(app, file); room = SPOT / "room"
    for name, text in it.get("вход", {}).items(): (room / name).parent.mkdir(parents=True, exist_ok=True); (room / name).write_text(text)
    for i, words in enumerate(it["команды"], 1):
        try: p = subprocess.run([exe, *(w.replace("{r}", str(room)) for w in words)], cwd=room, env=env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=it.get("ждать", 120)); said = f"код {p.returncode}\n{p.stdout}\n---\n{p.stderr}"
        except subprocess.TimeoutExpired: said = "молчит"
        found[f'{it["имя"]}: команда {i}'] = plain(said)
    files(it["имя"], found)
def ask(name, file):
    plan, found = json.loads(next(d / f"{name}.json" for d in (ASK, OUT) if (d / f"{name}.json").exists()).read_text()), {}          # до утверждения списка — черновик из /out
    for it in plan.get("разговоры", []): talk(it, f"{name}-cli", file, found)
    for it in plan.get("файлы", []): make(it, f"{name}-cli", file, found)
    return found

def broken(text):
    """Сломавшаяся проверка → что она сказала, по тому же junit."""
    said = {f"{s.get('name')} {c.get('name')}": " ".join(f"{x.get('message') or ''} {x.text or ''}" for x in c if x.tag in ("failure", "error")) for s in ET.fromstring(text).iter("testsuite") for c in s.iter("testcase")}; return {k: plain(v.strip())[:1200] for k, v in said.items() if v.strip()}
TOLD = {}                                                                    # готовый файл → что сказали проверки, сломавшиеся на нём в последнем прогоне
def checks(name, file, tree):
    """Собственные проверки программы: на месте её готового файла лежит названный."""
    goal = tree / f"target/release/{name}-cli"; [f.unlink(missing_ok=True) for f in (goal, goal.with_name("whole"))]; shutil.copy2(file, goal.with_name("whole")); os.link(goal.with_name("whole"), goal); xml = tree / "target/nextest/neu/junit.xml"; xml.unlink(missing_ok=True); m = tree / "target/nextest"
    p = subprocess.run(["xvfb-run", "-a", "cargo", "nextest", "run", "--no-fail-fast", "--config-file", str(PAST / "nextest.toml"), "--profile", "neu", "--binaries-metadata", str(m / "binaries-metadata.json"), "--cargo-metadata", str(m / "cargo-metadata.json"), "--workspace-remap", str(tree), "--target-dir-remap", str(tree / "target")],
                       cwd=tree, env={**os.environ, "HOME": "/tmp/checks", "CARGO_HOME": os.environ.get("CARGO_HOME", str(Path.home() / ".cargo")), "RUSTUP_HOME": os.environ.get("RUSTUP_HOME", str(Path.home() / ".rustup"))}, capture_output=True, text=True, errors="replace", timeout=3600)
    if not xml.exists(): raise RuntimeError(f"проверки не дошли до конца: {p.stderr[-900:]}")
    TOLD[str(file)] = broken(xml.read_text()); return L.outcomes(xml.read_text())

def place(a, b):
    """Где тексты расходятся: по 160 знаков вокруг первого отличия."""
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))); return [a[max(0, i - 60):i + 100], b[max(0, i - 60):i + 100]]
def deep(x):
    """Разобранный JSON; строки, внутри которых снова JSON, разбираются тоже."""
    if isinstance(x, dict): return {k: deep(v) for k, v in x.items()}
    if isinstance(x, list): return [deep(v) for v in x]
    if isinstance(x, str) and x[:1] in ("{", "["):
        try: return ["внутри", deep(json.loads(x))]
        except ValueError: return x
    return x
def same(a, b):
    """Один ли смысл: JSON с другим порядком ключей — тот же смысл."""
    try: return deep(json.loads(a)) == deep(json.loads(b))
    except ValueError: return False
def verdict(own, new):
    """Р дважды, Х дважды → что годно, что совпало, что разошлось."""
    good = [q for q in own[0] if own[0][q] == own[1].get(q) != "молчит"]; alike = [q for q in good if new[0].get(q) == own[0][q] == new[1].get(q)]; wrong = [q for q in good if own[0][q] not in (new[0].get(q), new[1].get(q))]
    order = [q for q in wrong if same(own[0][q], new[0].get(q, ""))]; packed = [q for q in wrong if q not in order and U.kin(own[0][q], new[0].get(q, ""))]
    return {"вопросов": len(own[0]), "годных": len(good), "ответила так же": len(alike), "разошлись": len(wrong), "то так, то эдак": len(good) - len(alike) - len(wrong), "разошлись только порядком ключей": len(order), "разошлись только сжатием": len(packed), "разошлись по смыслу": [q for q in wrong if q not in order + packed],
            "где разошлись": {q: place(own[0][q], new[0].get(q, "нет ответа")) for q in wrong[:60]}, "негодные": [q for q in own[0] if q not in good][:60], "какие то так, то эдак": [q for q in good if q not in alike and q not in wrong][:60]}

def main(name, kinds):
    """Порядок прогонов: Р, все виды, снова Р, снова все виды. Для порчи второй прогон нужен, только если первый что-то заметил."""
    if not CLOCK.exists(): subprocess.run(["cc", "-shared", "-fPIC", "-O1", "-o", str(CLOCK), str(HERE / "clock.c")], check=True)
    began = time.time(); own = ALSO / "p" / f"{name}-cli"; tree = WORK / "clones" / name; kinds = [k for k in kinds if k != "own"]; answers = {k: {"программа": name, "вид": k} for k in kinds or ["own"]}; file = lambda k: CACHE / "x/обычная" / f"{name}-cli" if k == "О" else CACHE / "x" / k / "chimera"
    def save():
        for k, a in answers.items(): a["минут всего"] = round((time.time() - began) / 60, 1); (OUT / f"judge_{k.replace(' ', '_')}.json").write_text(json.dumps(a, ensure_ascii=False, indent=1) + "\n")
    def rounds(once):
        """Два прогона Р и каждого вида; once — один прогон готового файла."""
        mine, theirs = [once(own)], {k: [once(file(k))] for k in kinds}; mine.append(once(own)); sure = [q for q in mine[0] if mine[0][q] == mine[1].get(q)]
        for k in kinds: theirs[k].append(theirs[k][0] if k.startswith("порча") and all(theirs[k][0].get(q) == mine[0][q] for q in sure) else once(file(k)))
        return mine, theirs
    save(); mine, theirs = rounds(lambda f: ask(name, f))
    for k in kinds: answers[k]["вопросы"] = verdict(mine, theirs[k])
    if not kinds:
        bad = {q: place(a, mine[1].get(q, "нет ответа")) for q, a in mine[0].items() if a != mine[1].get(q)}; silent = [q for q, a in mine[0].items() if "молчит" in (a, mine[1].get(q))]; answers["own"]["вопросы"] = {"вопросов": len(mine[0]), "годных": len([q for q in mine[0] if q not in bad and q not in silent]), "молчит": silent, "закончилась": [q for q, a in mine[0].items() if a == "закончилась"], "негодные": bad}
        (OUT / "said.json").write_text(json.dumps({q: a[:700] for q, a in mine[0].items()}, ensure_ascii=False, indent=0) + "\n")
    save()
    if (ALSO / "tests.tar.zst").exists() and tree.exists():
        if not (tree / "target/nextest").exists(): subprocess.run(["tar", "--zstd", "-xf", str(ALSO / "tests.tar.zst"), "-C", str(tree)], check=True)
        dead = checks(name, Path("/bin/false"), tree); mine, theirs = rounds(lambda f: checks(name, f, tree)); real = {n for n in mine[0] if mine[0][n] and dead.get(n) is False}; pick = lambda r: {n: ok for n, ok in r.items() if n in real}      # проверки, которым нужен сам готовый файл
        for k, a in answers.items(): a["проверки"] = {"всего": len(mine[0]), "запускают программу": len(real), "проходят дважды": len(L.stable([pick(r) for r in mine])[0]), **({} if k == "own" else {"сравнение": L.compare([pick(r) for r in mine], [pick(r) for r in theirs[k]])})}
        for k in kinds: answers[k]["проверки"]["что сказали сломавшиеся"] = {n: TOLD[str(file(k))].get(n, "") for n in answers[k]["проверки"]["сравнение"]["какие сломались"]}
        save()
    shutil.rmtree(SPOT, ignore_errors=True)
    for k, a in answers.items(): print(k, json.dumps({x: {y: z for y, z in v.items() if isinstance(z, int) or y == "сравнение"} if isinstance(v, dict) else v for x, v in a.items()}, ensure_ascii=False)[:900])
if __name__ == "__main__": main(sys.argv[1], sys.argv[2:])
