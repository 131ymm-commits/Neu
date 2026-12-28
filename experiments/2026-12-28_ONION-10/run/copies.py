"""ONION-10, † сверх плана: почему в готовых файлах общего мало (внутри контейнера, после build.py many; таблицы имён остаются в кеше, и пересчитать можно без сборки). python3 -B copies.py КЛОН… → /out/copies.json
Сколько у программ общего, считается четырьмя мерками, от строгой к мягкой:
  точный кусок        машинный код с одним и тем же именем и размером (как в карте measure.py); в имени — подставленные типы и пакет, при сборке которого кусок сделан;
  та же подстановка   одна функция с одними и теми же типами, в каком бы пакете её ни собрали;
  исходная функция    имя без подставленных типов: Vec<u8>::push и Vec<Cell>::push — одна функция из текста, но два куска в файле;
  пакет               всё, что программа взяла из одного пакета.
Объединение — сколько места заняло бы нужное всем программам, если бы на этом уровне оно лежало один раз: для функции и пакета берётся самая прожорливая из программ, со всеми копиями под типы, какие ей нужны.
Отдельно — «без копий под типы»: от каждой исходной функции остаётся один кусок, самая большая копия, и у каждой программы порознь, и у всех вместе. Это прикидка: у настоящей общей копии размер может быть и больше, и меньше.
Имена раскрывает c++filt. Подставленный тип не виден, когда функция описана сразу для всех типов (impl<T> Trait for T), поэтому копий на деле не меньше, чем здесь насчитано."""
import json, re, subprocess, sys
from collections import Counter, defaultdict
import build as B
from measure import pieces
TOKEN = re.compile(r"->|(?<=\w)\[[0-9a-f]{1,16}\]|[<>\[\]]|[^<>\[\]-]+|-"); GLUE = re.compile(r"::ptr::drop_(?:glue|in_place)::<"); CRATE = re.compile(r"([A-Za-z_]\w*(?:\[[0-9a-f]{1,16}\])?)::")          # метка пакета — до 16 цифр: нули впереди c++filt не печатает

def plain(name):
    """Имя без подставленных типов. Скобки не сошлись (c++filt обрезал длинное имя) — имя остаётся как есть."""
    t, out, i = TOKEN.findall(name), [], 0
    def after(i, a, b):
        depth = 0
        while i < len(t):
            depth += (t[i] == a) - (t[i] == b); i += 1
            if not depth: return i
    while i < len(t):
        if t[i] == "<" and out and (out[-1].endswith("::") or re.search(r"[\w}]$", out[-1])):
            i = after(i, "<", ">")
            if i is None: return name
            out[-1] = out[-1].removesuffix("::")
        elif t[i] == "[":
            i = after(i, "[", "]"); out.append("[…]")
            if i is None: return name
        else: out.append(t[i]); i += 1
    return "".join(out)
def readable(names):
    """Машинное имя → раскрытое."""
    names = sorted(names); text = subprocess.run(["c++filt"], input="\n".join(names) + "\n", capture_output=True, text=True, errors="replace", check=True).stdout.splitlines(); assert len(text) == len(names); return dict(zip(names, text))
def count(tables, whole):
    """tables — программа → {(машинное имя, размер): байт}, собранные по одной; whole — то же у химеры."""
    shown = readable({k[0] for t in (*tables.values(), whole) for k in t}); glue = {n for n, s in shown.items() if GLUE.search(s)}; source = {n: s if n in glue else plain(s) for n, s in shown.items()}; crate = {n: (m[1] if (m := CRATE.search(s)) else "без имени пакета") for n, s in source.items()}
    total = sum(sum(t.values()) for t in tables.values()); exact, users, package = {}, Counter(), defaultdict(lambda: [0, 0])
    for t in tables.values():
        for k, v in t.items(): exact[k] = max(exact.get(k, 0), v); users[k] += 1
    for k, v in exact.items(): package[crate[k[0]]][0] += v; package[crate[k[0]]][1] += v if users[k] == 1 else 0
    def level(name_of):
        most, need = Counter(), Counter()
        for t in tables.values():
            own = Counter()
            for (n, _), v in t.items(): own[name_of[n]] += v
            for k, v in own.items(): most[k] = max(most[k], v); need[k] += 1
        by = defaultdict(lambda: [0, 0])
        for k, n in need.items(): by[n][0] += 1; by[n][1] += most[k]
        return {"объединение, байт": sum(most.values()), "доля суммы": round(sum(most.values()) / total, 4), "скольким нужно → [штук, байт]": {n: by[n] for n in sorted(by)}}
    def single(name_of):
        apart, best, need = 0, Counter(), Counter()
        for t in tables.values():
            own = {}
            for (n, _), v in t.items(): k = name_of[n]; own[k] = max(own.get(k, 0), v)
            apart += sum(own.values())
            for k, v in own.items(): best[k] = max(best[k], v); need[k] += 1
        by = Counter()
        for k, n in need.items(): by[n] += best[k]
        return {"сумма по программам, байт": apart, "объединение, байт": sum(best.values()), "доля суммы": round(sum(best.values()) / apart, 4), "скольким нужно → байт": {n: by[n] for n in sorted(by)}}
    def copies(name_of):
        alike = defaultdict(list)
        for (n, _), v in whole.items(): alike[name_of[n]].append(v)
        return {k: (len(v), sum(v) - max(v)) for k, v in alike.items()}
    weight, where = Counter(), defaultdict(set)
    for (n, _), v in whole.items(): weight[crate[n]] += v
    for a, t in tables.items():
        for n, _ in t: where[crate[n]].add(a.removesuffix("-cli"))
    same, alike = copies(shown), copies(source); extra = {k: v for k, v in alike.items() if v[0] > 1}
    return {"сумма по программам, байт": total, "точный кусок": {"объединение, байт": sum(exact.values()), "доля суммы": round(sum(exact.values()) / total, 4), "по пакетам → [байт, из них нужно одной программе]": {k: package[k] for k in sorted(package, key=lambda k: -package[k][0])}}, "та же подстановка": level(shown), "исходная функция": level(source), "пакет": level(crate), "без копий под типы": single(source),
            "внутри химеры": {"кусков": len(whole), "байт": sum(whole.values()), "исходных функций и данных": len(alike), "байт в копиях сверх самой большой": sum(x for _, x in alike.values()), "из них с теми же типами": sum(x for _, x in same.values()), "уборка за типами, байт": sum(v for (n, _), v in whole.items() if n in glue),
                              "больше всего места в копиях": [[k[:200], *extra[k]] for k in sorted(extra, key=lambda k: -extra[k][1])[:25]],
                              "по пакетам → [байт, у кого]": {k: [v, sorted(where[k]) if len(where[k]) < 4 else len(where[k])] for k, v in weight.most_common()}}}

if __name__ == "__main__":
    apps = [f"{n}-cli" for n in sys.argv[1:] or B.T.ORDER]; at = B.WORK / "bin/обычная"; saved = lambda f: str(B.CACHE / "names" / f"{f}.zst"); (B.CACHE / "names").mkdir(parents=True, exist_ok=True)
    for f in (*apps, "chimera") if at.exists() else (): subprocess.run(["bash", "-c", 'set -o pipefail; nm -S --defined-only "$1" | zstd -q -f -o "$2"', "_", str(at / f), saved(f)], check=True)
    table = lambda f: pieces(subprocess.run(["zstd", "-dc", saved(f)], capture_output=True, text=True, errors="replace", check=True).stdout); got = count({a: table(a) for a in apps}, table("chimera")); (B.OUT / "copies.json").write_text(json.dumps(got, ensure_ascii=False, indent=1) + "\n")
    print({k: got[k]["доля суммы"] for k in ("точный кусок", "та же подстановка", "исходная функция", "пакет")}, {k: v for k, v in got["внутри химеры"].items() if isinstance(v, int)})
