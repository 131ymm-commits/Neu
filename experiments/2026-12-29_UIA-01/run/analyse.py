"""УИА-01: сырые замеры → вход правил (verdict.py) → ответ и числа для отчёта. python3 -B analyse.py ПАПКА_gha_out КУДА.json
Правила здесь не пишутся: они в verdict.py. Всё, чего в плане не было, лежит в ответе под именем со знаком †."""
import json, sys
from collections import defaultdict
from pathlib import Path
from statistics import median
import verdict as V
NEW = ["releases", "system", "sources", "weights", "weights8", "text"]          # наборы, которых среда при настройке не видела; programs — своя семья
FIRST, MB, AGAIN, TOOK = 0, 2, 3, 4                                              # столбцы строки замера, см. «строка» в сырых данных
FRESH, DEEP = "новая", "УИА, в глубине"

def middle(values, asked):
    """Середина ответов; None, если ответов меньше половины спрошенного."""
    got = [v for v in values if v is not None]; return median(got) if asked and 2 * len(got) >= asked else None
def table(raw):
    """(состояние, вид) → программа → строки кругов."""
    found = defaultdict(lambda: defaultdict(list))
    for turn, state, k, n, *row in raw["запуски"]: found[state, k][n].append(row)
    return found
def machine(raw):
    """Один раннер — вход правил."""
    t, rounds = table(raw), max(r[0] for r in raw["запуски"]); names = {r[3] for r in raw["запуски"]}; places = raw["место среды, байт"]
    assert len(places) == rounds and all(len(rows) == rounds for v in t.values() for rows in v.values()) and all(set(v) == names for v in t.values()), "замер запуска снят не целиком"
    pick = lambda i: {key: {n: middle([r[i] for r in rows], rounds) for n, rows in v.items()} for key, v in t.items()}
    return {"first": pick(FIRST), "again": pick(AGAIN), "place": {k: raw["образы"][k][0] for k in V.READY}, "same": all(p["файлы те же"] == f"совпало файлов: {len(names)}" for p in places),
            "store": {FRESH: max(p["до запусков"] for p in places), "знакомая": max(p["знакомая"] for p in places), "остывшая": places[0]["прошло суток: 4000"]}}          # остывает среда один раз, в первом круге
def silent(m):
    """Программы, которые не отвечают с обычного диска хотя бы в одном состоянии."""
    return sorted({n for turn in ("first", "again") for (s, k), v in m[turn].items() if k == V.PLAIN for n, t in v.items() if t is None})
def typical(m, turn, state, k):
    d = [v for v in m[turn].get((state, k), {}).values() if v is not None]; return median(d) if d else None
def later(m, turn, state, k):
    """Насколько типичная программа дольше, чем она же с обычного диска в том же состоянии."""
    a, b = m[turn][state, k], m[turn][state, V.PLAIN]; d = [a[n] - b[n] for n in a if a[n] is not None and b[n] is not None]; return median(d) if d else None
def works(raw):
    """(дело, вид) → середина программ: до приветствия, до последнего ответа, МБ с диска. Дело, оборванное раньше последней просьбы, не считается."""
    whole, found = max(r[7] for r in raw["дела"]), defaultdict(lambda: defaultdict(list))
    for turn, phase, k, n, hello, last, mb, done, took in raw["дела"]: found[phase, k][n].append((hello, last if done == whole else None, mb))
    asked = max(r[0] for r in raw["дела"]); out = {}
    for key, v in found.items():
        each = [[middle([r[i] for r in rows], asked) for rows in v.values()] for i in range(3)]; out[key] = [median(x for x in e if x is not None) for e in each] + [sum(x is None for x in each[1])]
    return out
def crowd(raw):
    """вид → оба способа счёта памяти, КБ, и служебный процесс: середины кругов."""
    ways = defaultdict(list)
    for x in raw["память"]: ways[x["вид"]].append((x["доли, КБ"] + x["служебный процесс, КБ"], x["убыло свободной, КБ"], x["служебный процесс, КБ"], len(x["не ответили"])))
    return {k: [median(w[i] for w in v) for i in range(3)] + [max(w[3] for w in v)] for k, v in ways.items()}
def ranges(ms, f):
    """Числа по раннерам; пусто, если нигде нет."""
    v = [f(m) for m in ms]; return None if all(x is None for x in v) else v

def launches(raws):
    ms = [machine(r) for r in raws]; broken = [silent(m) for m in ms]; out = {"молчат с обычного диска": broken}; assert all(len(x) <= 3 for x in broken), ("цепочка сломана, ответ не читаю", broken)
    end, rows = V.verdict(ms); out["решение"] = end; out["состояния"] = {s: {"ответ": a, **d} for s, (a, d) in rows.items()}
    keys = [k for k in ms[0]["first"]]; out["запуск"] = {f"{s}, {k}": {"первый, с": ranges(ms, lambda m: typical(m, "first", s, k)), "повторный, с": ranges(ms, lambda m: typical(m, "again", s, k)), "дольше диска, первый, с": ranges(ms, lambda m: later(m, "first", s, k)), "дольше диска, повторный, с": ranges(ms, lambda m: later(m, "again", s, k)),
        "по правилу": V.opened(ms, k, s), "прочитано с диска, МБ, сумма": [sum(median(r[MB] for r in rows) for rows in table(raw)[s, k].values()) for raw in raws], "папка появилась за, с": [median(r[TOOK] for rows in table(raw)[s, k].values() for r in rows) for raw in raws]} for s, k in keys}
    out["† дольше диска больше чем на 0,1 с, программ"] = {f"{s}, {k}": [sum(m["first"][s, k][n] - m["first"][s, V.PLAIN][n] > V.SLOW for n in m["first"][s, k] if m["first"][s, k][n] is not None and m["first"][s, V.PLAIN][n] is not None) for m in ms] for s, k in keys if k != V.PLAIN}
    out["место, байт"] = {**{k: [m["place"][k] for m in ms] for k in V.READY}, **{f"УИА, {s}": [m["store"][s] for m in ms] for s in ms[0]["store"]}}
    out["место среды по суткам, байт"] = {k: [median(p[k] for p in r["место среды, байт"] if k in p) for r in raws] for k in raws[0]["место среды, байт"][0] if k != "файлы те же"}
    out["сборка, с"] = {k: [r["образы"][k][1] for r in raws] for k in (*V.READY, V.UIA)}
    out["дела"] = {f"{p}, {k}": [works(r)[p, k] for r in raws] for p, k in works(raws[0])}; out["память, КБ"] = {k: [crowd(r)[k] for r in raws] for k in crowd(raws[0])}
    best = min((k for k in V.READY if V.ready(ms, k) == V.FAST), key=lambda k: min(m["place"][k] for m in ms), default=None)
    def against(k):
        """Обязательный список: чем среда хуже и чем лучше готового вида."""
        w, c = [works(r) for r in raws], [crowd(r) for r in raws]; found = {"первый запуск новой программы": [(typical(m, "first", FRESH, V.UIA), typical(m, "first", FRESH, k)) for m in ms], "первый запуск знакомой": [(typical(m, "first", "знакомая", V.UIA), typical(m, "first", "знакомая", k)) for m in ms],
            "память, первый способ": [(x[V.UIA][0], x[k][0]) for x in c], "память, второй способ": [(x[V.UIA][1], x[k][1]) for x in c], "сборка": [(r["образы"][V.UIA][1], r["образы"][k][1]) for r in raws if k in r["образы"]]}
        if all(("новое дело", k) in x for x in w): found["новое дело знакомой программы"] = [(x["новое дело", V.UIA][1], x["новое дело", k][1]) for x in w]; found["новое дело, из глубины"] = [(x["новое дело, из глубины", V.UIA][1], x["новое дело", k][1]) for x in w]
        return {what: [V.side(p), p] for what, p in found.items() if p}
    out["против"] = {k: against(k) for k in dict.fromkeys((V.PLAIN, "DwarFS", best)) if k}
    return out, ms

def sets(base):
    raws = {f.parent.name.removeprefix("uia_place_"): json.loads(f.read_text()) for f in sorted(base.glob("uia_place_*/answer.json"))}; raws.pop("silesia", None); places = {s: {k: v[0] for k, v in r["место"].items()} for s, r in raws.items()}; new = [s for s in NEW if s in raws]; full = [s for s in new if f"{V.UIA}, без догадок" in places[s]]
    said, bad = V.universal(places, new); keep, share = V.guesses(places, full); out = {"всеядность": [said, bad], "догадки": keep, "догадки, доли": share, "как есть, байт": {s: r["как есть, байт"] for s, r in raws.items()}, "файлов": {s: r["файлов"] for s, r in raws.items()}, "место, байт": places, "собирался, с": {s: {k: v[1] for k, v in r["место"].items()} for s, r in raws.items()}}
    if "programs" in places: out["догадки, доли"]["programs"] = V.guesses(places, ["programs"])[1]["programs"]
    out["подряд, МБ/с"] = {s: {k: [round(n / 1e6 / sec) for t, kind, n, sec, *_ in r["чтение подряд"] if kind == k] for k in dict.fromkeys(x[1] for x in r["чтение подряд"])} for s, r in raws.items() if r.get("чтение подряд")}
    out["вразброс, мс: середина и девять из десяти"] = {s: {k: [[a, b] for t, kind, a, b, *_ in r["чтение вразброс"] if kind == k] for k in dict.fromkeys(x[1] for x in r["чтение вразброс"])} for s, r in raws.items() if r.get("чтение вразброс")}
    for k in ("цена порядка: секунд процессора, пик памяти КБ", "место после чтений, байт", "испорчено, не считаю"): out[k] = {s: r.get(k) for s, r in raws.items()}
    return out

def life(raw, taste_price, rival=None):
    """Жизнь по расписанию: ожидание и место — замер, порядки — счёт по измеренным ценам."""
    plan, end = raw["расписание"], raw["место по суткам"][-1][0]; kinds = {n: "каждый день" if len(d) > 60 else "раз в неделю" if len(d) > 8 else "раз в месяц" if len(d) > 1 else "однажды" if d else "ни разу" for n, d in plan.items()}
    first = {n: d[0] for n, d in plan.items() if d}; pair = defaultdict(dict)
    for day, n, k, sec, mb in raw["жизнь"]: pair[day, n][k] = sec
    whole = {key: v for key, v in pair.items() if all(v.get(k) is not None for k in (V.PLAIN, V.UIA))}; late = defaultdict(list)
    for (day, n), v in whole.items(): late["в первый раз" if day == first[n] else kinds[n]].append(v[V.UIA] - v[V.PLAIN])
    prices = {}
    for day, n, step, place, lift in raw["уроки"]:
        if len(place) > 1 and place[1]: prices[n] = (place[1], [lift[0] * 1000, lift[1] * 1000])          # последняя мера и есть нынешняя
    live = {n: d for n, d in plan.items() if d}; assert set(live) <= set(prices), sorted(set(live) - set(prices)); ways = V.policies(live, end, {n: prices[n][0] for n in live}, {n: prices[n][1] for n in live}, taste_price)
    delays = {k: median(v) for k, v in late.items()}; end_of_life = max(d for days in plan.values() for d in days); said, why = V.lived([max(before, after) for day, before, after, sec in raw["место по суткам"] if day <= end_of_life], delays, rival)
    return {"ответ": said, "ответ, из чего": why, "запусков": len(pair), "из них с обоими ответами": len(whole), "ждали всего, с": {k: sum(v[k] for v in whole.values()) for k in (V.PLAIN, V.UIA)}, "дольше диска, середина, с": delays, "запусков этого рода": {k: len(v) for k, v in late.items()}, "дольше диска больше чем на 0,1 с, запусков": sum(v[V.UIA] - v[V.PLAIN] > V.SLOW for v in whole.values()),
            "место по суткам": raw["место по суткам"], "порядок наводился, с": sum(r[3] for r in raw["место по суткам"]), "порядки, с": ways, "правило против всезнающего": ways["правило среды"] / ways["всезнающий"], "файлы те же": raw["файлы те же"], "кто как часто": kinds}

def main(base, to):
    get = lambda name: json.loads((base / name / "answer.json").read_text()); raws = [get(f"uia_launch_{x}") for x in "abc"]; assert len({r["среда собрана из"] for r in raws}) == 1, "раннеры собрали разный код"
    out, ms = launches(raws); out["раннеры"] = [r["машина"] for r in raws]; out["наборы"] = sets(base); out["как есть, байт"] = out["наборы"]["как есть, байт"].get("programs"); best = out["состояния"]["знакомая"]["лучший годный"]; out["жизнь"] = life(get("uia_life"), 4, best and min(out["место, байт"][best])); out["среда собрана из"] = raws[0]["среда собрана из"]; n = len(ms[0]["first"][FRESH, V.UIA])
    checks = {**{f"запуск, раннер {x}": m["same"] for x, m in zip("abc", ms)}, "жизнь": out["жизнь"]["файлы те же"] == f"совпало файлов: {n}", **{s: json.loads((base / f"uia_place_{s}" / "answer.json").read_text()).get("после чтений файлы те же") == f"совпало файлов: {k}" for s, k in out["наборы"]["файлов"].items()}}; out["все байты на месте"] = checks
    to.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n"); print(out["решение"]); [print(s, r["ответ"], r["запуск"], r["место"], r["лучший годный"], r["меньше его на"]) for s, r in out["состояния"].items()]; print(out["наборы"]["всеядность"], out["наборы"]["догадки"])
if __name__ == "__main__": main(Path(sys.argv[1]), Path(sys.argv[2]))
