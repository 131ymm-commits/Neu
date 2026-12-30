"""УИА-01: сырые замеры → вход правил (verdict.py) → ответ и числа для отчёта. python3 -B analyse.py ПАПКА_gha_out КУДА.json
Правила здесь не пишутся: они в verdict.py. Всё, чего в плане не было, лежит в ответе под именем со знаком †."""
import json, math, re, sys
from collections import defaultdict
from pathlib import Path
from statistics import median
import verdict as V
NEW = ["releases", "system", "sources", "weights", "weights8", "text"]          # наборы, которых среда при настройке не видела; programs — своя семья
ROUNDS, CROWDS, JOBS = 5, 3, 11          # кругов запуска и памяти на каждом раннере, заданий всего — так в плане; снятое не целиком не читается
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
def differ(raw, count):
    """Сверки, которые не сошлись: когда и что сказала среда. Пусто — все байты на месте."""
    return [x for x in raw.get("сверки", []) if x[1] != f"совпало файлов: {count}"]
WARM = ("после ночи", "знакомая", "новое дело", "то же дело")          # место знакомой среды — наибольшее из всего, что было после первой ночи
def machine(raw):
    """Один раннер — вход правил."""
    t, rounds = table(raw), ROUNDS; names = {r[3] for r in raw["запуски"]}; places = raw["место среды, байт"]
    assert len(places) == rounds and len(raw["сверки"]) == 2 + 2 * rounds and all(len(rows) == rounds for v in t.values() for rows in v.values()) and all(set(v) == names for v in t.values()), "замер запуска снят не целиком"
    pick = lambda i: {key: {n: middle([r[i] for r in rows], rounds) for n, rows in v.items()} for key, v in t.items()}
    return {"first": pick(FIRST), "again": pick(AGAIN), "place": {k: raw["образы"][k][0] for k in V.READY}, "same": not differ(raw, len(names)),
            "store": {FRESH: max(p["до запусков"] for p in places), "знакомая": max(p[x] for p in places for x in WARM), "остывшая": places[0]["прошло суток: 4000"]}}          # остывает среда один раз, в первом круге
def silent(m):
    """Программы, которые не отвечают с обычного диска хотя бы в одном состоянии."""
    return sorted({n for turn in ("first", "again") for (s, k), v in m[turn].items() if k == V.PLAIN for n, t in v.items() if t is None})
def typical(m, turn, state, k):
    d = [v for v in m[turn].get((state, k), {}).values() if v is not None]; return median(d) if d else None
def later(m, turn, state, k):
    """Насколько типичная программа дольше, чем она же с обычного диска в том же состоянии — как в правиле, без записи запуска."""
    a, b = m[turn][state, k], m[turn][state, V.PLAIN]; d = [a[n] - b[n] for n in a if a[n] is not None and b[n] is not None]; return median(d) if d else None
def complete(turns, rounds, why): assert turns and all(sorted(v) == list(range(1, rounds + 1)) for v in turns.values()), why
def works(raw):
    """(дело, вид) → середина программ: до приветствия, до последнего ответа, МБ с диска. Дело, оборванное раньше последней просьбы, не считается."""
    whole, found, turns = max(r[7] for r in raw["дела"]), defaultdict(lambda: defaultdict(list)), defaultdict(list); out = {}
    for turn, phase, k, n, hello, last, mb, done, took in raw["дела"]: found[phase, k][n].append((hello, last if done == whole else None, mb)); turns[phase, k, n].append(turn)
    complete(turns, ROUNDS, "дело снято не целиком"); assert len({len(v) for v in found.values()}) == 1, "дело снято не целиком"
    for key, v in found.items():
        each = [[middle([r[i] for r in rows], ROUNDS) for rows in v.values()] for i in range(3)]; out[key] = [median(x for x in e if x is not None) for e in each] + [sum(x is None for x in each[1])]
    return out
def crowd(raw):
    """вид → оба способа счёта памяти, КБ, и служебный процесс: середины кругов."""
    ways, turns = defaultdict(list), defaultdict(list); [turns[x["вид"]].append(x["круг"]) for x in raw["память"]]; complete(turns, CROWDS, "память снята не целиком")
    for x in raw["память"]: ways[x["вид"]].append((x["доли, КБ"] + x["служебный процесс, КБ"], x["убыло свободной, КБ"], x["служебный процесс, КБ"], len(x["не ответили"])))
    return {k: [median(w[i] for w in v) for i in range(3)] + [max(w[3] for w in v)] for k, v in ways.items()}
def ranges(ms, f):
    """Числа по раннерам; пусто, если нигде нет."""
    v = [f(m) for m in ms]; return None if all(x is None for x in v) else v

def launches(raws, failed=False):
    ms = [{**(m := machine(r)), "same": m["same"] and not failed} for r in raws]; broken = [silent(m) for m in ms]; out = {"молчат с обычного диска": broken}; assert all(len(x) <= 3 for x in broken), ("цепочка сломана, ответ не читаю", broken)
    end, rows = V.verdict(ms); out["решение"] = end; out["состояния"] = {s: {"ответ": a, **d} for s, (a, d) in rows.items()}
    keys = [k for k in ms[0]["first"]]; out["запуск"] = {f"{s}, {k}": {"первый, с": ranges(ms, lambda m: typical(m, "first", s, k)), "повторный, с": ranges(ms, lambda m: typical(m, "again", s, k)), "дольше диска, первый, с": ranges(ms, lambda m: later(m, "first", s, k)), "дольше диска, повторный, с": ranges(ms, lambda m: later(m, "again", s, k)),
        "по правилу": V.opened(ms, k, s), "прочитано с диска, МБ, сумма": [sum(median(r[MB] for r in rows) for rows in table(raw)[s, k].values()) for raw in raws], "папка появилась за, с": [median(r[TOOK] for rows in table(raw)[s, k].values() for r in rows) for raw in raws]} for s, k in keys}
    out["† дольше диска больше чем на 0,1 с, программ"] = {f"{s}, {k}": [sum(m["first"][s, k][n] - m["first"][s, V.PLAIN][n] > V.SLOW for n in m["first"][s, k] if m["first"][s, k][n] is not None and m["first"][s, V.PLAIN][n] is not None) for m in ms] for s, k in keys if k != V.PLAIN}
    out["место, байт"] = {**{k: [m["place"][k] for m in ms] for k in V.READY}, **{f"УИА, {s}": [m["store"][s] for m in ms] for s in ms[0]["store"]}}
    out["место среды по суткам, байт"] = {k: [median(p[k] for p in r["место среды, байт"] if k in p) for r in raws] for k in raws[0]["место среды, байт"][0]}
    out["первая ночь: секунд, секунд процессора, пик памяти КБ"] = [[median(x[i] for x in r["первая ночь: секунд, секунд процессора, пик памяти КБ"]) for i in range(3)] for r in raws]
    lessons = lambda r, phase, i: median(x[3]["процессор: до ответа и с уроком, с"][i] for x in r["среда"] if x[1] == phase and "процессор: до ответа и с уроком, с" in x[3]); out["служебный процесс, секунд процессора на запуск: до ответа и с уроком"] = {s: [[lessons(r, s, i) for i in (0, 1)] for r in raws] for s in ("новая", "знакомая", "остывшая")}
    out["сборка, с"] = {k: [r["образы"][k][1] for r in raws] for k in (*V.READY, V.UIA)}
    out["дела"] = {f"{p}, {k}": [works(r)[p, k] for r in raws] for p, k in works(raws[0])}; out["память, КБ"] = {k: [crowd(r)[k] for r in raws] for k in crowd(raws[0])}
    best = min((k for k in V.READY if V.ready(ms, k) == V.FAST), key=lambda k: min(m["place"][k] for m in ms), default=None)
    def against(k):
        """Обязательный список: чем среда хуже и чем лучше готового вида."""
        w, c = [works(r) for r in raws], [crowd(r) for r in raws]; found = {"первый запуск новой программы": [(typical(m, "first", FRESH, V.UIA), typical(m, "first", FRESH, k)) for m in ms], "первый запуск знакомой": [(typical(m, "first", "знакомая", V.UIA), typical(m, "first", "знакомая", k)) for m in ms],
            **({"первый запуск знакомой, у соперника — с записью": [(typical(m, "first", "знакомая", V.UIA), typical(m, "first", "знакомая", k + V.RECORD)) for m in ms]} if ("знакомая", k + V.RECORD) in ms[0]["first"] else {}),
            "память, первый способ": [(x[V.UIA][0], x[k][0]) for x in c], "память, второй способ": [(x[V.UIA][1], x[k][1]) for x in c], "сборка, секунд процессора": [(r["образы"][V.UIA][2], r["образы"][k][2]) for r in raws if k in r["образы"]]}
        if all(("новое дело", k) in x for x in w): found["новое дело знакомой программы"] = [(x["новое дело", V.UIA][1], x["новое дело", k][1]) for x in w]; found["новое дело, из глубины"] = [(x["новое дело, из глубины", V.UIA][1], x["новое дело", k][1]) for x in w]
        mute = any(x[V.UIA][3] or x[k][3] for x in c); return {what: ["не сравниваю: молчали программы" if mute and what.startswith("память") else V.side(p), p] for what, p in found.items() if p}
    out["против"] = {k: against(k) for k in dict.fromkeys((V.PLAIN, "DwarFS", best)) if k}
    return out, ms

def sets(base):
    """Место и чтение по наборам. Задание, которое не скачало свой набор, ничего не измерило: набор не снят."""
    raws = {f.parent.name.removeprefix("uia_place_"): json.loads(f.read_text()) for f in sorted(base.glob("uia_place_*/answer.json"))}; raws.pop("silesia", None); raws = {s: r for s, r in raws.items() if "файлов" in r}; places = {s: {**{k: v[0] for k, v in r.get("место", {}).items()}, **({V.UIA: None} if "отказ среды" in r or differ(r, r["файлов"]) else {})} for s, r in raws.items()}; new = [s for s in NEW if s in raws]; full = [s for s in new if all(places[s].get(k) for k in (V.UIA, *(f"{V.UIA}, {x}" for x in ("без догадок", "только вид", "только соседи"))))]
    said, bad, missing = V.universal(places, NEW); keep, share = V.guesses(places, full); out = {"всеядность": [said, bad, missing], "догадки": keep, "догадки, доли": share, "как есть, байт": {s: r["как есть, байт"] for s, r in raws.items()}, "файлов": {s: r["файлов"] for s, r in raws.items()}, "место, байт": places, "собирался, с": {s: {k: v[1] for k, v in r["место"].items()} for s, r in raws.items()}}
    if places.get("programs", {}).get(V.UIA): out["догадки, доли"]["programs"] = V.guesses(places, ["programs"])[1]["programs"]
    out["подряд, МБ/с"] = {s: {k: [round(n / 1e6 / sec) for t, kind, n, sec, *_ in r["чтение подряд"] if kind == k] for k in dict.fromkeys(x[1] for x in r["чтение подряд"])} for s, r in raws.items() if r.get("чтение подряд")}
    out["вразброс, мс: середина и девять из десяти"] = {s: {k: [[a, b] for t, kind, a, b, *_ in r["чтение вразброс"] if kind == k] for k in dict.fromkeys(x[1] for x in r["чтение вразброс"])} for s, r in raws.items() if r.get("чтение вразброс")}
    for k in ("цена порядка: секунд процессора, пик памяти КБ", "место после чтений, байт", "испорчено, не считаю"): out[k] = {s: r.get(k) for s, r in raws.items()}
    return out

def life(raw, taste_price, rival=None):
    """Жизнь по расписанию: ожидание и место — замер, порядки — счёт по измеренным ценам."""
    assert len(raw.get("сверки", [])) == 3, "жизнь снята не целиком"; plan, end = raw["расписание"], raw["место по суткам"][-1][0]; kinds = {n: "каждый день" if len(d) > 60 else "раз в неделю" if len(d) > 8 else "раз в месяц" if len(d) > 1 else "однажды" if d else "ни разу" for n, d in plan.items()}
    first = {n: d[0] for n, d in plan.items() if d}; pair = defaultdict(dict)
    for day, n, k, sec, mb in raw["жизнь"]: pair[day, n][k] = sec
    whole = {key: v for key, v in pair.items() if all(v.get(k) is not None for k in (V.PLAIN, V.UIA))}; late = defaultdict(list); mute = [key for key, v in pair.items() if v.get(V.UIA) is None and v.get(V.PLAIN) is not None]
    for (day, n), v in pair.items():          # молчит среда, а с диска программа отвечает — это бесконечная задержка; молчит и диск — запуск не считается
        if v.get(V.PLAIN) is not None: late["в первый раз" if day == first[n] else kinds[n]].append(math.inf if v.get(V.UIA) is None else v[V.UIA] - v[V.PLAIN])
    prices = {}; last = str(max(d for days in plan.values() for d in days))
    for line in raw["устройство"][last]:          # что среда измерила сама: место и подъём плотных и быстрых упаковок каждой программы — после последней ночи расписания
        if m := re.match(r"(.+)-cli: касаний \d+, ступень \d+, место \[(\d+), (\d+)\], подъём \[(\d+), (\d+)\]", line): dense, quick, slow, fast = map(int, m.groups()[1:]); prices[m[1]] = (max(quick - dense, 1), [slow * 1000, fast * 1000])
    live = {n: d for n, d in plan.items() if d}; assert set(live) <= set(prices), sorted(set(live) - set(prices)); ways = V.policies(live, end, {n: prices[n][0] for n in live}, {n: prices[n][1] for n in live}, taste_price)
    delays = {k: median(v) for k, v in late.items()}; end_of_life = max(d for days in plan.values() for d in days); said, why = V.lived([max(r[1], r[2]) for r in raw["место по суткам"] if r[0] <= end_of_life], delays, rival)
    return {"ответ": said, "ответ, из чего": why, "запусков": len(pair), "из них с обоими ответами": len(whole), "ждали всего, с": {k: sum(v[k] for v in whole.values()) for k in (V.PLAIN, V.UIA)}, "дольше диска, середина, с": {k: None if math.isinf(d) else d for k, d in delays.items()}, "среда молчала, запусков": len(mute), "запусков этого рода": {k: len(v) for k, v in late.items()}, "дольше диска больше чем на 0,1 с, запусков": sum(v[V.UIA] - v[V.PLAIN] > V.SLOW for v in whole.values()),
            "место по суткам": raw["место по суткам"], "порядок наводился, с": sum(r[3] for r in raw["место по суткам"]), "порядок наводился, секунд процессора": sum(r[4] for r in raw["место по суткам"]), "самая долгая ночь: сутки, с, секунд процессора, пик памяти КБ": max(([r[0], *r[3:6]] for r in raw["место по суткам"]), key=lambda x: x[1]), "посреди ночи, самое большее: сутки, байт": max(([r[0], r[6]] for r in raw["место по суткам"]), key=lambda x: x[1]), "порядки, с": ways, "правило против всезнающего": ways["правило среды"] / ways["всезнающий"], "кто как часто": kinds}

def tree():
    """Дерево кода среды, названное в плане: другое — другой опыт."""
    return re.search(r"дерево `([0-9a-f]{40})`", (Path(__file__).resolve().parents[1] / "PLAN.md").read_text())[1]
def main(base, to, planned=tree):
    get = lambda name: json.loads((base / name / "answer.json").read_text()); raws = [get(f"uia_launch_{x}") for x in "abc"]; every = {f.parent.name: json.loads(f.read_text()) for d in ("launch", "life", "place") for f in sorted(base.glob(f"uia_{d}*/answer.json")) if f.parent.name != "uia_place_silesia"}
    assert {r["среда собрана из"] for r in every.values()} == {planned()}, ("собран не тот код", {k: r["среда собрана из"] for k, r in every.items()})
    refused = {k: r["отказ среды"] for k, r in every.items() if "отказ среды" in r}; moans = {k: r["жалобы среды"] for k, r in every.items() if r.get("жалобы среды")}; print("среда жаловалась:", moans or "ни разу")
    if any(k.startswith("uia_launch") for k in refused):          # правило: отказала хоть раз — «нет»; остальное читает человек
        out = {"решение": V.NONE, "отказ среды": refused, "жалобы среды": moans}; to.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n"); return print(out)
    # пять заданий с восемнадцатью программами решают, годна ли среда. Не дошло хоть одно до последней сверки, а среда не отказала — ответа ещё нет
    short = {k: every.get(k, {}).get("сверки", []) for k, checks in {**{f"uia_launch_{x}": 2 + 2 * ROUNDS for x in "abc"}, "uia_life": 3, "uia_place_programs": 8}.items() if k not in refused and len(every.get(k, {}).get("сверки", [])) != checks}
    assert not short, ("снято не целиком, задание повторяется; его сверки:", short)
    # чужой байт в любом задании — «нет» всему опыту; отказ — тоже, если это восемнадцать программ
    n = len({x[3] for x in raws[0]["запуски"]}); wrong = {k: x for k, r in every.items() if "отказ среды" not in r and (x := differ(r, r.get("файлов", n)))}
    failed = [f"{k}: {x[1]}" for k, v in wrong.items() for x in v] + [f"{k}: {refused[k]}" for k in ("uia_place_programs", "uia_life") if k in refused]
    out, ms = launches(raws, bool(failed)); out["среда подвела"] = failed; out["отказ среды"] = refused; out["жалобы среды"] = moans; out["раннеры"] = [r["машина"] for r in raws]; out["наборы"] = sets(base); out["как есть, байт"] = out["наборы"]["как есть, байт"].get("programs"); best = out["состояния"]["знакомая"]["лучший годный"]; out["жизнь"] = {"ответ": "нет", "ответ, из чего": {"отказ среды": refused["uia_life"]}} if "uia_life" in refused else life(get("uia_life"), 4, best and min(out["место, байт"][best])); out["среда собрана из"] = raws[0]["среда собрана из"]
    if "uia_life" in wrong: out["жизнь"]["ответ"], out["жизнь"]["ответ, из чего"]["чужие байты"] = "нет", wrong["uia_life"]
    # три исхода: да; нет — среда хоть раз отдала не то; не снято — задание не дошло до последней сверки
    def intact(r, count, checks): return "нет" if differ(r, count) or "отказ среды" in r else "да" if len(r.get("сверки", [])) == checks else "не снято"
    sure = {**{f"запуск, раннер {x}": intact(r, n, 2 + 2 * ROUNDS) for x, r in zip("abc", raws)}, "жизнь": intact(every["uia_life"], n, 3), **{s: intact(every[f"uia_place_{s}"], k, 5 if s == "releases" else 8) for s, k in out["наборы"]["файлов"].items()}}; out["все байты на месте"] = sure; out["заданий"] = [len(sure), JOBS]; out["не снято"] = sorted({k for k, v in sure.items() if v == "не снято"} | {s for s in NEW if s not in sure})
    to.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n"); print(out["решение"]); print("не снято, повторить:", out["не снято"] or "всё снято"); [print(s, r["ответ"], r["запуск"], r["место"], r["лучший годный"], r["меньше его на"]) for s, r in out["состояния"].items()]; print(out["наборы"]["всеядность"], out["наборы"]["догадки"])
if __name__ == "__main__": main(Path(sys.argv[1]), Path(sys.argv[2]))
