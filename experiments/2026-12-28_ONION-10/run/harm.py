"""ONION-10: порчи — проверка судьи. В химере портится по одному общему куску; потом судья говорит, заметил ли он (внутри контейнера, после build.py many).
  python3 -B harm.py СКОЛЬКО ЗЕРНО КЛОН…
Кусок — функция библиотеки издателя, которая попала в готовый файл каждой из названных программ. Порядок функций и место правки выбирает случай с записанным зерном; правка одна и механическая.
Не собралась или имени в тексте библиотеки не нашлось однозначно — берётся следующая. Ответ: /out/harm.json и файлы /cache/x/порча N/chimera."""
import json, os, random, re, sys, time
from pathlib import Path
import build as B, tree as T
from measure import symbols
WORK, OUT, CACHE = B.WORK, B.OUT, B.CACHE
SWAPS = [(r" < ", " <= "), (r" > ", " >= "), (r" <= ", " < "), (r" >= ", " > "), (r" == ", " != "), (r" != ", " == "), (r" && ", " || "), (r" \|\| ", " && "), (r" \+ ", " - "), (r" - ", " + "), (r" \* ", " / "), (r" \+= ", " -= "), (r"\btrue\b", "false"), (r"\bfalse\b", "true"), (r"(?<![\w.\"#'])(\d+)(?=[,;) ])", None)]

def path_of(sym):
    """Пакет и имя функции из машинного имени (новая запись _R…): обычные функции и методы. Обобщённые и вложенные — пропускаются (None)."""
    c = re.search(r"C(?:s[0-9A-Za-z]*_)?(\d+)_?", sym)
    if not sym.startswith("_RNv") or not c: return None
    last = [sym[m.end():] for m in re.finditer(r"(\d+)_?(?=[A-Za-z_])", sym) if m.start() > c.start() and len(sym) - m.end() == int(m[1])]
    return [sym[c.end():c.end() + int(c[1])], last[-1]] if last and re.fullmatch(r"[A-Za-z_]\w*", last[-1]) else None
def bodies(text, name):
    """Все функции с этим именем в тексте: границы тела по скобкам (строки и примечания со скобками — редкость, их ловит сборка)."""
    found = []
    for m in re.finditer(rf"\bfn {re.escape(name)}\b", text):
        i = text.find("{", m.end()); stop = text.find(";", m.end())
        if i < 0 or 0 <= stop < i: continue
        depth, k = 0, i
        while k < len(text):
            depth += (text[k] == "{") - (text[k] == "}"); k += 1
            if depth == 0: break
        found.append((i, k))
    return found
def spots(text, a, b):
    """Где в теле можно сделать одну механическую правку: место, было, стало. Строки с примечаниями, проверками и текстом пропускаются."""
    found = []
    for pattern, new in SWAPS:
        for m in re.finditer(pattern, text[a:b]):
            line = text[text.rfind("\n", 0, a + m.start()) + 1:(text.find("\n", a + m.start()) + 1 or len(text) + 1) - 1]
            if re.search(r"//|assert|\"|panic!|#\[|\bwhere\b|\bimpl\b|<\w+(?:, \w+)*>", line): continue
            found.append((a + m.start(), a + m.end(), new if new is not None else str(int(m[1]) + 1)))
    return sorted(found)

def main(count, seed, names):
    home = WORK / "chimera"; apps = [f"{n}-cli" for n in names]; meta = json.loads((WORK / "crates.json").read_text()); where = {}
    for p in meta["packages"]:
        if "storytold/craft-libs" in (p["source"] or ""): where.update({t["name"].replace("-", "_"): (p["name"], Path(p["manifest_path"]).parent) for t in p["targets"] if "lib" in t["kind"]})
    tables = [{k[0] for k in symbols(WORK / "bin/обычная" / a)} for a in apps]; common = sorted(set.intersection(*tables)); pool = [(s, n) for s in common if (n := path_of(s)) and n[0] in where]; rng = random.Random(seed); rng.shuffle(pool)
    answer = {"зерно": seed, "программы": names, "функций библиотеки во всех": len(pool), "порчи": [], "пропущены": {}}; skip = lambda why: answer["пропущены"].__setitem__(why, answer["пропущены"].get(why, 0) + 1); anew = lambda crate: T.run("cargo", "clean", "--release", "--offline", "-p", crate, cwd=home)
    def save(): (OUT / "harm.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n")
    end = float((WORK / "began").read_text()) + 60 * float(os.environ.get("LIMIT", "290")); long = 0.0
    for sym, path in pool:
        if len(answer["порчи"]) == count: break
        if time.time() + 75 * long > end: answer["не хватило времени"] = True; break
        crate, folder = where[path[0]]; hits = [(f, t, b) for f in sorted((folder / "src").rglob("*.rs")) if not re.search(r"tests?\b", f.stem) for t in [f.read_text()] for b in bodies(t, path[-1])]
        if len(hits) != 1: skip("имя не нашлось однозначно"); continue
        f, text, (a, b) = hits[0]; can = spots(text, a, b)
        if not can: skip("нечего менять"); continue
        x, y, new = rng.choice(can); bad = text[:x] + new + text[y:]; f.chmod(0o644); f.write_text(bad); anew(crate); it, errors = B.make(home, "-p", "chimera", "--offline", minutes=60); k = len(answer["порчи"]) + 1; long = max(long, it["минут"])
        if not it["код"]: B.bare(home / "target/release/chimera", CACHE / "x" / f"порча {k}" / "chimera")
        f.write_text(text); anew(crate)                                          # сразу, а не в конце: пакеты из git cargo на перемены не проверяет, и порча осталась бы во всех следующих химерах (так и было в попытке 1)
        if it["код"]: skip("не собралась"); continue
        line = text.count("\n", 0, x) + 1; shown = lambda t: t.splitlines()[line - 1].strip()[:200]
        answer["порчи"].append({"номер": k, "пакет": crate, "файл": str(f.relative_to(folder)), "строка": line, "функция": path[-1], "было": shown(text), "стало": shown(bad), "минут": it["минут"], "кусков пересобрано": it["кусков собрано"]}); save()
    it, _ = B.make(home, "-p", "chimera", "--offline", minutes=60); B.bare(home / "target/release/chimera", WORK / "clean"); answer["химера, собранная после порч, — та же, что до них"] = not it["код"] and (WORK / "clean").read_bytes() == (CACHE / "x/обычная/chimera").read_bytes()
    (CACHE / ".save").touch(); save(); print(json.dumps(answer, ensure_ascii=False)[:1500])

if __name__ == "__main__": main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
