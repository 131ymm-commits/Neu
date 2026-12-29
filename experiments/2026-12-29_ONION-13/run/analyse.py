"""ONION-13: сырые замеры → вход правил (rules.py) → ответ и числа для отчёта. python3 -B analyse.py ПАПКА_gha_out КУДА.json
Правила здесь не пишутся: они в rules.py. Всё, чего в плане не было, лежит в ответе под именем со знаком †."""
import json, sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, quantiles
import rules as R
KINDS = [R.PLAIN, *R.IMAGES]; TIDY = "DwarFS, чистит кеш"
FIRST, MB, AGAIN, FED, FED_MB = 0, 2, (3, 4), 6, 8                       # столбцы строки замера, см. «строка» в сырых данных

def table(raw):
    """(группа, вид) → программа → строки кругов. Программы, которые ни разу не ответили, входят пустыми."""
    found = defaultdict(lambda: defaultdict(list)); rounds = max((r[0] for r in raw["запуски"]), default=0)
    for turn, g, k, n, *row in raw["запуски"]: found[g, k][n].append(row)
    for name in raw["не ответили ни разу, дальше не спрашивали"]:
        g, n = name.split(", ")
        for k in KINDS: found[g, k][n] = []
    return found, rounds
def middle(values, asked):
    """Середина ответов; None, если ответов меньше половины спрошенного."""
    got = [v for v in values if v is not None]; return median(got) if asked and 2 * len(got) >= asked else None
def machine(raw, memory=True):
    """Один раннер — вход правил."""
    t, rounds = table(raw); m = {"first": {}, "again": {}, "memory": {}}
    for key, programs in t.items():
        m["first"][key] = {n: middle([r[FIRST] for r in rows], rounds) for n, rows in programs.items()}
        m["again"][key] = {n: middle([r[i] for r in rows for i in AGAIN], 2 * rounds) for n, rows in programs.items()}
    if memory:
        ways = defaultdict(list)
        for x in raw["память"]: ways[x["группа"], x["вид"]].append((x["доли, КБ"] + x["служебный процесс, КБ"], x["убыло свободной, КБ"]))
        m["memory"] = {k: [median(w[i] for w in v) for i in (0, 1)] for k, v in ways.items()}
    return m
def silent(m, group): return sorted(n for n in m["first"][group, R.PLAIN] if m["first"][group, R.PLAIN][n] is None or m["again"][group, R.PLAIN][n] is None)
def arms(raw, group, kind):
    """Повторы без подачи и с подачей по программам."""
    return {n: ([r[FIRST] for r in rows if r[FIRST] is not None], [r[FED] for r in rows if r[FED] is not None]) for n, rows in table(raw)[0][group, kind].items()}
def typical(m, turn, g, k):
    d = [v for v in m[turn][g, k].values() if v is not None]; return median(d) if d else None
def look(raws, ms, groups):
    """Описание без правил: типичная программа, хвост, прочитанные мегабайты, выигрыш подачи — по раннерам."""
    out = {}
    for g in groups:
        for k in KINDS:
            row = {"первый запуск, с": [typical(m, "first", g, k) for m in ms], "повторный, с": [typical(m, "again", g, k) for m in ms], "прочитано с диска, МБ, типично": [], "прочитано с диска, МБ, сумма": [], "с подачей, с": [], "с подачей прочитано, МБ, сумма": []}
            for raw in raws:
                t = table(raw)[0][g, k]; mb = [median(r[MB] for r in rows) for rows in t.values() if rows]; row["прочитано с диска, МБ, типично"].append(median(mb)); row["прочитано с диска, МБ, сумма"].append(sum(mb))
                fed = [median(b) for _, b in arms(raw, g, k).values() if b]; row["с подачей, с"].append(median(fed) if fed else None); row["с подачей прочитано, МБ, сумма"].append(sum(median(r[FED_MB] for r in rows if r[FED_MB] is not None) for rows in t.values() if any(r[FED_MB] is not None for r in rows)))
            if k != R.PLAIN:
                late = {n: [m["first"][g, k][n] - m["first"][g, R.PLAIN][n] for m in ms if m["first"][g, k][n] is not None and m["first"][g, R.PLAIN][n] is not None] for n in ms[0]["first"][g, k]}; late = {n: median(v) for n, v in late.items() if v}
                row["† первый запуск дольше, чем с обычного диска, больше чем на 0,1 с, программ"] = sum(v > R.SLOW for v in late.values()); row["† самая большая разница, с"] = max(late.items(), key=lambda x: x[1]) if late else None
            out[f"{g}, {k}"] = row
    return out
def spread(raws, group, kind):
    """Разброс повторов одной программы: размах средней половины, типичный по программам."""
    return [median((lambda q: q[2] - q[0])(quantiles(a, n=4)) for a, _ in arms(raw, group, kind).values() if len(a) >= 3) for raw in raws]

def refill(base, cli, rounds=3):
    """Раннер, у которого память снята не целиком, берёт её из своего задания добора (DEVIATIONS.md, 21:37). Ответ — сорванные замеры, они остаются для сверки."""
    torn = {}
    for x, r in zip("abc", cli):
        f = base / f"onion13_mem_{x}" / "mem.json"
        if f.exists(): d = json.loads(f.read_text()); assert d["зерно"] == r["зерно"] and all(d["образы"][k][0] == v[0] for k, v in r["образы"].items() if k in d["образы"]), x; torn[x], r["память"] = r["память"], d["память"]
        seen = defaultdict(int)
        for m in r["память"]: seen[m["группа"], m["вид"]] += 1
        assert set(seen) == {(g, k) for g in "РХ" for k in (*KINDS, TIDY)} and min(seen.values()) >= rounds, ("память снята не целиком", x, dict(seen))
    return torn
def main(base, to):
    get = lambda name, file: json.loads((base / name / file).read_text())
    cli = [get(f"onion13_cli_{x}", "cli.json") for x in "abc"]; gui = [get(f"onion13_gui_{x}", "gui.json") for x in "abc"]; torn = refill(base, cli); ms = [machine(r) for r in cli]; ws = [machine(r, False) for r in gui]
    place = {"как есть, байт": {}, "вместе": {}, "поодиночке": {}, "как есть по программам, байт": {}, "попутно": {}, "испорчено, не считаю": {}}
    for f in sorted(base.glob("onion13_place*/place.json")):
        d = json.loads(f.read_text())
        for part in place:
            for k, v in d.get(part, {}).items():
                if isinstance(v, dict) and part == "поодиночке": place[part].setdefault(k, {}).update(v)
                else: assert part != "вместе" or k not in place[part] or place[part][k][0] == v[0], (f, k); place[part][k] = v
    out = {"раннеры": [r["машина"] for r in cli + gui], "диск отдаёт подряд, МБ/с": [r.get("диск отдаёт подряд, МБ/с") for r in cli + gui], "окно упреждения, КБ: само и наше": [r.get("окно упреждения, КБ: само и наше") for r in cli + gui], "не отвечают с обычного диска": {g: [silent(m, g) for m in (ws if g == "В" else ms)] for g in "РХВ"}, "место": place}
    sizes = {k: {g: [r["образы"][f"{g}, {k}"][0] for r in cli] for g in "РХ"} for k in R.IMAGES}; out["образы для запуска, байт"] = {**{f"{g}, {k}": v for k, x in sizes.items() for g, v in x.items()}, **{f"В, {k}": [r["образы"][f"В, {k}"][0] for r in gui] for k in R.IMAGES}}
    broken = [m for g in "РХ" for m in out["не отвечают с обычного диска"][g] if len(m) > 3]; assert not broken, ("цепочка сломана, ответ не читаю", broken)
    assert all(len(set(v)) == 1 for v in out["образы для запуска, байт"].values()), "образы на разных раннерах разной величины"
    decision, rows = R.verdict({k: {g: v[0] for g, v in x.items()} for k, x in sizes.items()}, place["как есть, байт"]["Х"], ms); out["решение"], out["виды"] = decision, rows
    out["задержки против соперников, с"] = {k: [{f"{'первый' if t == 'first' else 'повторный'}, против {g}, {kk}": v for (t, g, kk), v in R.delays(m, k).items()} for m in ms] for k in R.IMAGES}
    out["память, КБ"] = {f"{g}, {k}": [m["memory"][g, k] for m in ms] for g, k in ms[0]["memory"]}
    out["память, сорванный замер, КБ"] = {x: {f"{m['группа']}, {m['вид']}": [m["доли, КБ"] + m["служебный процесс, КБ"], m["убыло свободной, КБ"]] for m in v} for x, v in torn.items()}
    out["память, служебный процесс, КБ"] = {k: [[x["служебный процесс, КБ"] for x in r["память"] if x["группа"] == "Р" and x["вид"] == k] for r in cli] for k in (R.IMAGES[2], TIDY)}
    out["запись запуска"] = {f"{g}, {k}": R.record([arms(r, g, k) for r in (gui if g == "В" else cli)]) for g in "РХ" for k in KINDS}
    windows = [18 - len(x) for x in out["не отвечают с обычного диска"]["В"]]; out["окна открылись с обычного диска, программ"] = windows
    if min(windows) >= 9:
        out["запуск В"] = {k: R.launch(ws, k, "В", ()) for k in R.IMAGES}; out["задержки В, с"] = {k: [{("первый" if t == "first" else "повторный"): v for (t, _, _), v in R.delays(m, k, "В", ()).items()} for m in ws] for k in R.IMAGES}
        out["запись запуска"].update({f"В, {k}": R.record([arms(r, "В", k) for r in gui]) for k in KINDS})
    out["описание"] = {**look(cli, ms, "РХ"), **(look(gui, ws, "В") if min(windows) >= 9 else {})}
    out["разброс повторов, с"] = {f"{g}, {k}": spread(gui if g == "В" else cli, g, k) for g in ("РХВ" if min(windows) >= 9 else "РХ") for k in KINDS}
    to.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n"); print(decision); [print(k, r) for k, r in rows.items()]
if __name__ == "__main__": main(Path(sys.argv[1]), Path(sys.argv[2]))
