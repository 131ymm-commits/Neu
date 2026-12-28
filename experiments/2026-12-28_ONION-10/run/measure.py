"""ONION-10: место, карта кусков, память, запуск (без сети, после build.py many). python3 -B measure.py КЛОН… | измеряются файлы /work/bin/ВИД/ИМЯ"""
import json, os, random, re, shutil, statistics, subprocess, sys, time
from collections import Counter
from pathlib import Path
from talk import wake
WORK, OUT, CACHE = (Path(os.environ.get(k, v)) for k, v in (("WORK", "/work"), ("OUT", "/out"), ("CACHE", "/cache")))
import tree as T
names = sys.argv[1:] or T.ORDER; apps = [f"{n}-cli" for n in names]; answer = {}
def save(): (OUT / "measure.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n")
def out(*cmd): return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True, errors="replace").stdout

def packed(files, *how):
    """Сколько байт даёт архиватор на этих файлах, сложенных подряд."""
    a = subprocess.Popen(["cat", *map(str, files)], stdout=subprocess.PIPE); b = subprocess.Popen(list(how), stdin=a.stdout, stdout=subprocess.PIPE); size = 0
    while chunk := b.stdout.read(1 << 20): size += len(chunk)
    assert a.wait() == b.wait() == 0; return size
def sections(f): return {k: v for k, v in Counter({m[1]: int(m[2]) for m in re.finditer(r"^(\.[\w.]+)\s+(\d+)\s", out("size", "-A", f), re.M)}).most_common(9)}

def belongs(p):
    """Чей пакет — по ответу cargo metadata."""
    src = p["source"] or ""; return "чужие пакеты" if src.startswith("registry") or src and "storytold/" not in src else "код программ" if re.search(r"/clones/([\w-]+)/", p["manifest_path"]) else "библиотека издателя" if src else "соединение"
def home_of(crates):
    """Имя пакета в машинных именах → чей он: свой у программы, слой издателя, чужой."""
    kind = {}
    for p in json.loads(crates.read_text())["packages"]:
        who = belongs(p)
        for t in p["targets"]: kind[t["name"].replace("-", "_")] = who
    return {**kind, **dict.fromkeys(("std", "core", "alloc", "hashbrown", "compiler_builtins", "gimli", "addr2line", "miniz_oxide", "rustc_demangle", "panic_unwind", "object", "memchr"), "сам язык")}
def owner(sym, kind):
    """Кем написан кусок (где описан, а не где понадобился). Старая запись имён: _ZN<длина><имя>…; новая: _R… C<метка>_<длина><имя>."""
    m = re.match(r"_ZN(?:\d+_\$LT\$)?(\d+)", sym)
    if m: name = sym[m.end():m.end() + int(m[1])]; name = re.split(r"\.\.|\$", re.sub(r"^_\$LT\$(?:impl\$u20\$|\$RF\$|dyn\$u20\$)*", "", name))[0] if name.startswith("_$LT$") else name
    elif (m := re.match(r"_R", sym)) and (m := re.search(r"C(?:s[0-9A-Za-z]*_)?(\d+)_?", sym)): name = sym[m.end():m.end() + int(m[1])]
    else: return "не Rust и безымянное"
    return kind.get(name, "прочее")
def symbols(f):
    """Куски готового файла: (имя, размер) → сколько байт занимают (одинаковые — вместе)."""
    return pieces(out("nm", "-S", "--defined-only", f))
def pieces(text):
    found = Counter()
    for line in text.splitlines():
        it = line.split(" ", 3)
        if len(it) == 4 and it[2] not in "bB" and (size := int(it[1], 16)): found[it[3], size] += size
    return found
def chart():
    """Карта: скольким программам нужен кусок и сколько места занимает; по программам, собранным по одной из общей базы (О)."""
    kind = home_of(WORK / "crates.json"); mine = {a: symbols(WORK / "bin/обычная" / a) for a in apps}; whole = symbols(WORK / "bin/обычная/chimera"); used, size = Counter(), {}
    for t in mine.values():
        for k, v in t.items(): used[k] += 1; size[k] = max(size.get(k, 0), v)
    by = {n: [0, 0] for n in range(1, len(apps) + 1)}; whose = {}
    for k, n in used.items(): by[n][0] += 1; by[n][1] += size[k]; w = whose.setdefault(owner(k[0], kind), [0, 0, 0]); w[0] += 1; w[1] += size[k]; w[2] += size[k] * (n - 1)
    seen, grow, rng = set(), [], random.Random(1012)
    def walk(order):
        seen, line = set(), []
        for a in order: new = set(mine[a]) - seen; seen |= new; line.append(sum(size[k] for k in new))
        return line
    grow = walk(apps); mean = [round(statistics.mean(x)) for x in zip(*(walk(rng.sample(apps, len(apps))) for _ in range(30)))]
    answer["карта"] = {"скольким нужен → [кусков, байт]": by, "чей → [кусков, байт, повторов убрано байт]": whose, "объединение, байт": sum(size.values()), "сумма по программам, байт": sum(sum(t.values()) for t in mine.values()),
                       "куски химеры, байт": sum(whole.values()), "из них есть в объединении, байт": sum(v for k, v in whole.items() if k in used), "каждая следующая добавляет, байт": dict(zip(apps, grow)), "то же в среднем по 30 порядкам": mean,
                       "только у неё, байт": {a: sum(v for k, v in t.items() if used[k] == 1) for a, t in mine.items()}, "самые большие общие": [[k[0][:140], n, size[k]] for k, n in sorted(used.items(), key=lambda x: -size[x[0]] * (x[1] - 1))[:40]]}

def family(pid):
    """Процесс и его потомки."""
    kids = {}
    for p in Path("/proc").glob("[0-9]*/stat"):
        try: t = p.read_text().rsplit(")", 1)[1].split(); kids.setdefault(int(t[1]), []).append(int(p.parent.name))
        except (OSError, IndexError): pass
    found, line = [], [pid]
    while line: p = line.pop(); found.append(p); line += kids.get(p, [])
    return found
def pages(pid, app):
    """Память процесса, КБ: доля (PSS) и своё изменённое — по видам отображений."""
    got, kind = Counter(), None
    for line in Path(f"/proc/{pid}/smaps").read_text(errors="replace").splitlines():
        if m := re.match(r"[0-9a-f]+-[0-9a-f]+ \S+ \S+ \S+ \d+\s*(.*)$", line): kind = "программа" if Path(m[1]).name.split(" ")[0] in (app, "chimera") else "библиотеки системы" if ".so" in m[1] else "куча и прочее"
        elif m := re.match(r"(Pss|Private_Dirty|Private_Clean|Shared_Clean|Rss):\s+(\d+) kB", line): got[f"{kind}: {m[1]}"] += int(m[2])
    return got
def together(folder, single):
    """Все программы запущены разом и ждут просьбы. single — программы лежат отдельными файлами; иначе имена — жёсткие ссылки на химеру."""
    spot = WORK / "spot"; shutil.rmtree(spot, ignore_errors=True); spot.mkdir(); home = WORK / "home"; shutil.rmtree(home, ignore_errors=True); home.mkdir(); talks, total, quiet = [], Counter(), []
    if not single: shutil.copy2(CACHE / "x" / folder / "chimera", spot / "chimera")
    for n, a in zip(names, apps):
        shutil.copy2(CACHE / "x" / folder / a, spot / a) if single else os.link(spot / "chimera", spot / a)
    os.sync()                                                                # пока копия не записана на диск, её страницы числятся изменёнными
    for n, a in zip(names, apps):
        t, _ = wake(spot / a, n, {"PATH": os.environ["PATH"], "HOME": str(home), "LANG": "C.UTF-8"}, home); talks.append((a, t)); quiet += [] if t.hello else [a]
    time.sleep(3); each = {}
    for a, t in talks:
        if t.alive():
            for p in family(t.p.pid):
                try: got = pages(p, a); total.update(got); each[a] = each.get(a, 0) + sum(v for k, v in got.items() if k.endswith(": Pss"))
                except OSError: pass
    for _, t in talks: t.close()
    return {"всего, КБ": sum(v for k, v in total.items() if k.endswith(": Pss")), "виды": dict(sorted(total.items())), "по программам": each, "не ответили": quiet}
def timed(*cmd):
    """Сколько миллисекунд идёт команда. Ждать надо без предела времени: с пределом Python сам спит 1, 2, 4, 8, 16 мс между проверками, и время округляется вверх до 1, 3, 7, 15, 31 мс."""
    began = time.perf_counter(); code = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait(); return (time.perf_counter() - began) * 1000, code
def quick(folder):
    """Время ответа на вопрос о версии: медиана двадцати, вперемежку раздельная и химера, миллисекунды."""
    spot = WORK / "spot"; shutil.rmtree(spot, ignore_errors=True); [(spot / d).mkdir(parents=True) for d in "ox"]; shutil.copy2(CACHE / "x" / folder / "chimera", spot / "x/chimera"); found = {}
    for a in apps:
        shutil.copy2(CACHE / "x" / folder / a, spot / "o" / a); os.link(spot / "x/chimera", spot / "x" / a); took = {"o": [], "x": []}
        for i in range(21):
            for d in "ox": took[d].append(timed(spot / d / a, "--version")[0])
        found[a] = [round(statistics.median(took[d][1:]), 2) for d in "ox"]
    return found

if __name__ == "__main__":
    kinds = [k for k in ("обычная", "закреплённая", "слитая") if (CACHE / "x" / k / "chimera").exists()]; files = [CACHE / "x/обычная" / a for a in apps]; one = CACHE / "x/обычная/chimera"
    answer["части файла"] = {"chimera": sections(one), **{f.name: sections(f) for f in files}}; save()
    answer["архив, байт"] = {"раздельные, xz -9": packed(files, "xz", "-9", "-T4", "-c"), "химера, xz -9": packed([one], "xz", "-9", "-T4", "-c"), "раздельные, zstd с памятью 2 ГБ": packed(files, "zstd", "-19", "--long=31", "-T4", "-c"), "химера, zstd с памятью 2 ГБ": packed([one], "zstd", "-19", "--long=31", "-T4", "-c")}; save()
    chart(); save(); answer["память"] = {}
    for turn in range(3):
        for kind in ("обычная", "закреплённая"):
            for way in ("раздельно", "химера"): answer["память"].setdefault(f"{kind}, {way}", []).append(together(kind, way == "раздельно")); save()
    answer["запуск, мс [раздельная, химера]"] = {k: quick(k) for k in ("обычная", "закреплённая")}; save(); print("измерено:", ", ".join(kinds))
