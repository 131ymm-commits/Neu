"""СЛОН-01R: второй код для разбора после итогов. Свои разбор ответов, правда, критерии и правдоподобие; из первого кода не берёт ничего, кроме мира папок.

  turn_posthoc_check.py      печатает те же величины, что turn_posthoc.py; нужны numpy и scipy. Цена «сейчас» в сырых ответах уже пакетная, в архиве — обычная.
"""
import gzip, json, re, sys
from pathlib import Path
import numpy as np
from scipy import stats
REPO = Path(__file__).resolve().parents[2]; OLD = REPO / "experiments/2026-12-25_ELEPHANT-01"
sys.path.insert(0, str(OLD))
import elephant_world as W

def raw(folder):
    """первый ответ со статусом «ответ» по ключу; расход — по всем попыткам ключа"""
    good, paid = {}, {}
    for name in ("calls.jsonl", "calls.jsonl.gz"):
        p = Path(folder) / name
        if not p.exists(): continue
        text = gzip.open(p, "rt", encoding="utf8").read() if name.endswith("gz") else p.read_text(encoding="utf8")
        for line in text.splitlines():
            r = json.loads(line); k = r["key"]
            a = paid.setdefault(k, [0, 0, 0.0]); a[0] += r.get("out") or 0; a[1] += r.get("inp") or 0; a[2] += r.get("cost") or 0
            if r["status"] == "ответ" and k not in good: good[k] = r
    return good, paid

def answer(text):
    """последний объект JSON, в котором есть site"""
    found = None
    for m in re.finditer(r"\{", text or ""):
        try: d, _ = json.JSONDecoder().raw_decode(text[m.start():])
        except ValueError: continue
        if isinstance(d, dict) and "site" in d: found = d
    return found

def truth(seed, fill):
    t = W.make(seed, fill=fill, per_site=20, margin=[5, 40])
    total = dict.fromkeys(t["sites"], 0)
    for m in t["memos"]:
        if m.get("site") in total: total[m["site"]] += m["value"]
    return total

def row(seed, fill, good, paid, arm, roles, known={}):
    last = good[f"{seed}|{fill}|{arm}|{roles[-1]}"]; d = answer(last["result"])
    key = (seed, fill)
    if key not in known: known[key] = truth(seed, fill)
    total = known[key]; best = max(total, key=total.get); low = {s.lower(): s for s in total}
    site = low.get(str(d.get("site")).strip().lower()) if d else None
    said = {low[k.strip().lower()]: v for k, v in (d.get("totals") or {}).items() if k.strip().lower() in low} if d and isinstance(d.get("totals"), dict) else {}
    exact = sum(isinstance(said.get(s), (int, float)) and abs(said[s] - total[s]) < 0.5 for s in total)
    p = d.get("p_best") if d else None
    return dict(y=int(site == best), exact=exact, p=p, site=site, out=sum(paid[f"{seed}|{fill}|{arm}|{r}"][0] for r in roles), cost=sum(paid[f"{seed}|{fill}|{arm}|{r}"][2] for r in roles), inp=last["inp"])

ROLES = {"one:high": ["1"], "link:medium": ["h1", "h2", "h3", "h4", "chair"]}
def part(folder, seeds, fill=44):
    good, paid = raw(folder)
    return {arm: {s: row(s, fill, good, paid, arm, r) for s in seeds} for arm, r in ROLES.items()}
runs = {"проба": part(OLD / "pilot", range(1011, 1021)), "проверка": part(OLD / "test", range(2001, 2033)), "сейчас": part(REPO / "gha_out/elephant01r_main", range(5001, 5077))}
runs["прежние"] = {a: runs["проба"][a] | runs["проверка"][a] for a in ROLES}
good, paid = raw(REPO / "gha_out/elephant01r_pilot")
names = sorted({k.split("|")[2] for k in good}); print("ветви первой пробы:", names)
out = {}
for name, arms in runs.items():
    one, grp = arms["one:high"], arms["link:medium"]
    more = sum(grp[s]["y"] > one[s]["y"] for s in one); less = sum(grp[s]["y"] < one[s]["y"] for s in one)
    p1 = [r["p"] for r in one.values() if r["p"] is not None]; p2 = [r["p"] for r in grp.values() if r["p"] is not None]
    d = np.array([grp[s]["exact"] - one[s]["exact"] for s in one]); half = stats.t.ppf(.975, len(d) - 1) * d.std(ddof=1) / len(d) ** .5
    print(name, "папок", len(one), "решили", sum(r["y"] for r in one.values()), sum(r["y"] for r in grp.values()), "только группа/одна", more, less, "p", round(stats.binomtest(more, more + less).pvalue, 4),
          "точных", round(np.mean([r["exact"] for r in one.values()]), 2), round(np.mean([r["exact"] for r in grp.values()]), 2), "разность", round(d.mean(), 3), "±", round(half, 3), "увер.", round(np.mean(p1), 3), len(p1), round(np.mean(p2), 3), len(p2))
    out[name] = (more, less, len(one))
fisher = lambda a, n, b, m: stats.fisher_exact([[a, n - a], [b, m - b]])[1]
a, b = runs["прежние"], runs["сейчас"]
for arm in ROLES: print("та же ли ветвь", arm, round(fisher(sum(r["y"] for r in a[arm].values()), 42, sum(r["y"] for r in b[arm].values()), 76), 4))
def brier(right, kind):
    e = []
    for s in right:
        peers = [right[q] for q in right if q != s and kind[q] == kind[s]]; e.append(((sum(peers) + 1) / (len(peers) + 2) - right[s]) ** 2)
    return float(np.mean(e))
for name in ("прежние", "сейчас"):
    one, grp = runs[name]["one:high"], runs[name]["link:medium"]
    same = {s: one[s]["site"] is not None and one[s]["site"] == grp[s]["site"] for s in one}; y = {s: grp[s]["y"] for s in one}
    n1 = sum(same.values()); g1 = sum(y[s] for s in y if same[s]); g0 = sum(y[s] for s in y if not same[s])
    print("судья", name, f"{g1} из {n1}; {g0} из {len(y) - n1}", "p", round(fisher(g1, n1, g0, len(y) - n1), 4), "Брайер", round(brier(y, same), 4), round(brier(y, dict.fromkeys(y, 0)), 4))
    short = {s: one[s]["out"] < 40000 for s in one}; z = {s: one[s]["y"] for s in one}
    for kind in (True, False):
        some = [s for s in one if short[s] == kind]
        print("  ", "бросила" if kind else "считала", len(some), "решила", sum(z[s] for s in some), "увер.", round(np.mean([one[s]["p"] or 0 for s in some]), 3), "точных", round(np.mean([one[s]["exact"] for s in some]), 2), "тыс.", round(np.mean([one[s]["out"] for s in some]) / 1000, 1), "цена/2", round(np.mean([one[s]["cost"] for s in some]) / 2, 4), "| группа", sum(y[s] for s in some), round(np.mean([grp[s]["exact"] for s in some]), 2))
    k = sum(short.values()); print("   p", round(fisher(sum(z[s] for s in z if short[s]), k, sum(z[s] for s in z if not short[s]), len(z) - k), 4), "Брайер по длине", round(brier(z, short), 4), "одного числа", round(brier(z, dict.fromkeys(z, 0)), 4))
    for arm in ROLES: print("   верных итогов", arm, [f"{sum(r['y'] for r in runs[name][arm].values() if r['exact'] == e)} из {sum(r['exact'] == e for r in runs[name][arm].values())}" for e in range(7)])
# отбор: моделированием, а не суммой
rng = np.random.default_rng(7); apart = (out["проверка"][0] + out["проверка"][1] + out["сейчас"][0] + out["сейчас"][1]) / 108; print("несовпавших", round(apart, 4))
def sim(n, gain, times=200000):
    x = rng.multinomial(n, [(apart + gain) / 2, (apart - gain) / 2, 1 - apart], size=times); m = x[:, 0] + x[:, 1]
    table = np.array([[stats.binomtest(int(u), int(v)).pvalue < .05 and 2 * u > v if v and u <= v else False for v in range(n + 1)] for u in range(n + 1)])
    win = table[x[:, 0], m]; return win.mean(), (x[win, 0] - x[win, 1]).mean() / n
for g in (.05, .1, .15, .2, .25, .3): print("выигрыш", g, *(f"{n}: {100 * r[0]:.1f} из ста, показала бы {r[1]:+.3f};" for n in (32, 76) for r in [sim(n, g)]))
for n, g in ((194, .15), (192, .15), (312, .15), (110, .2), (174, .2)): print("папок", n, "выигрыш", g, round(sim(n, g, 100000)[0], 4))
# правдоподобие с отбором: сетка по двум долям, знаменатель — точная сумма по всем исходам первой проверки
first, now = out["проверка"], out["сейчас"]
ok = np.array([[bool(u + v) and u > v and stats.binomtest(u, u + v).pvalue < .05 and u + v <= 32 for v in range(33)] for u in range(33)])
U, V = np.meshgrid(range(33), range(33), indexing="ij"); keep = ok & (U + V <= 32)
from scipy.special import gammaln
coef = gammaln(33) - gammaln(U + 1) - gammaln(V + 1) - gammaln(np.maximum(32 - U - V, 0) + 1)
def fit(g, a, tests, chosen):
    u, d = (a + g) / 2, (a - g) / 2
    if u <= 0 or d <= 0 or a >= 1: return -1e9
    f = sum(x * np.log(u) + z * np.log(d) + (n - x - z) * np.log(1 - a) for x, z, n in tests)
    if chosen: f -= np.log(np.exp(coef + U * np.log(u) + V * np.log(d) + np.maximum(32 - U - V, 0) * np.log(1 - a))[keep].sum())
    return f
for title, tests, chosen in (("только сейчас", [now], False), ("обе без поправки", [first, now], False), ("обе с поправкой", [first, now], True), ("только прежняя с поправкой", [first], True)):
    gs = np.arange(-.40, .601, .005); best = np.array([max(fit(g, a, tests, chosen) for a in np.arange(abs(g) + .003, .985, .005)) for g in gs]); top = best.max(); inside = gs[best > top - 1.9207]
    print(title, "лучший", round(gs[best.argmax()], 3), "от", round(inside.min(), 3), "до", round(inside.max(), 3))
# длина и усилие
cells = {}
for place in ("pilot", "test"):
    good, paid = raw(OLD / place)
    for k in good:
        s, f, arm, r = k.split("|")
        if arm.startswith("one:") and int(f) > 1: cells.setdefault((int(f), arm), []).append(row(int(s), int(f), good, paid, arm, [r]))
for k, v in sorted(cells.items()): print(k, "вход", round(np.mean([r["inp"] for r in v]) / 1000, 1), "папок", len(v), "коротких", sum(r["out"] < 40000 for r in v), "решено", sum(r["y"] for r in v), "точных", round(np.mean([r["exact"] for r in v]), 2))
print("---- связка и признания; цена сейчас уже пакетная, в архиве — обычная")
half = {"проба": 2, "проверка": 2, "прежние": 2, "сейчас": 1}
tot = np.zeros(3, int); money = np.zeros(3)
for name in ("прежние", "сейчас"):
    one, grp = runs[name]["one:high"], runs[name]["link:medium"]; h = half[name]
    short = [s for s in one if one[s]["out"] < 40000]
    a = np.array([sum(r["y"] for r in one.values()), sum(r["y"] for r in grp.values()), sum((grp if s in short else one)[s]["y"] for s in one)])
    m = np.array([sum(r["cost"] for r in one.values()), sum(r["cost"] for r in grp.values()), sum(one[s]["cost"] + (grp[s]["cost"] if s in short else 0) for s in one)]) / h
    print(name, a, (m / len(one)).round(4), "признаний коротких/длинных", sum((one[s]["p"] or 0) <= .2 or one[s]["site"] is None for s in short), sum(((one[s]["p"] or 0) <= .2 or one[s]["site"] is None) for s in one if s not in short)); tot += a; money += m
    lo = [s for s in short if (one[s]["p"] or 0) <= .2]; print("   решено среди признавшихся", sum(one[s]["y"] for s in lo), "из", len(lo), "| коротких без признания", sum(one[s]["y"] for s in short if s not in lo), "из", len(short) - len(lo))
print("вместе", tot, (money / 118).round(4))

print("--- два счёта одной папки: площадок, верен первый, второй, оба, ждали, совпали, из них верны, неверны ноль, неверны другое")
store = {"архив": raw(OLD / "pilot")[0] | raw(OLD / "test")[0], "сейчас": raw(REPO / "gha_out/elephant01r_main")[0], "проба": raw(REPO / "gha_out/elephant01r_pilot")[0], "стенд": raw(REPO / "gha_out/elephant01r_stand")[0]}
facts = {}
def grid(run, fill, arm, role):
    """{зерно: шесть (названо, правда) по порядку площадок}; ответ с площадкой не из списка — негодный, как велит план"""
    out = {}
    for key, r in store[run].items():
        seed, f, a, c = key.split("|")
        if (f, a, c) != (str(fill), arm, role): continue
        s = int(seed); facts.setdefault((s, fill), truth(s, fill)); fact = facts[s, fill]; d = answer(r["result"]); low = {x.lower(): x for x in fact}
        if d is None or str(d.get("site")).strip().lower() not in low: continue
        said = {low[k.strip().lower()]: v for k, v in (d.get("totals") or {}).items() if k.strip().lower() in low}
        out[s] = np.array([[said.get(x, np.nan), fact[x]] for x in sorted(fact)], float)
    return out
def meet(pairs):
    n = np.zeros(9); who = set()
    for a, b in pairs:
        both = sorted(a.keys() & b.keys()); who |= set(both)
        x = np.concatenate([a[s] for s in both]); y = np.concatenate([b[s] for s in both]); ok = ~np.isnan(x[:, 0]) & ~np.isnan(y[:, 0]); x, y = x[ok], y[ok]
        r1, r2, same = x[:, 0] == x[:, 1], y[:, 0] == y[:, 1], x[:, 0] == y[:, 0]
        n += [len(x), r1.sum(), r2.sum(), (r1 & r2).sum(), r1.sum() * r2.sum() / len(x), same.sum(), (same & r1).sum(), (same & ~r1 & (x[:, 0] == 0)).sum(), (same & ~r1 & (x[:, 0] != 0)).sum()]
    return len(who), [round(float(v), 1) for v in n]
G, H = ("link:medium", "chair"), ("one:high", "1")
for name, run, fill in (("сейчас, длинная", "сейчас", 44), ("архив, длинная", "архив", 44), ("архив, вчетверо короче", "архив", 12), ("архив, короткая", "архив", 1)): print("группа и одна голова,", name, *meet([(grid(run, fill, *G), grid(run, fill, *H))]))
print("группа дважды, со справкой", *meet([(grid("архив", 44, *G), grid("стенд", 44, *G))])); print("группа дважды, второй раз без справки", *meet([(grid("архив", 44, *G), grid("проба", 44, *G))])); print("одна голова дважды", *meet([(grid("архив", 44, *H), grid("проба", 44, *H))]))
four = [grid("архив", 12, "one:low", c) for c in "1234"]; print("четыре копии на низком усилии", *meet([(four[i], four[j]) for i in range(4) for j in range(i + 1, 4)]))
print("--- ELEPHANT-02, короткая папка: записки общие и чтение порознь")
store["второй опыт"] = raw(REPO / "experiments/2026-12-25_ELEPHANT-02/test")[0]
for cut, name in (("order:medium", "связи разрезаны"), ("link:medium", "связи целы")):
    one, two, alone = grid("второй опыт", 1, cut, "none1"), grid("второй опыт", 1, cut, "none2"), grid("второй опыт", 1, *H)
    print(name, "| два председателя, записки одни", *meet([(one, two)]), "| председатель и одна голова", *meet([(one, alone)]))
print("--- прикидка голосования: своя реализация, свой датчик случайных чисел")
rng = np.random.default_rng(20270102)
facts.update({(s, 44): truth(s, 44) for s in range(5001, 5077)})
for who, role, runs_most in (("группа", G, 6), ("одна голова", H, 5)):
    now = grid("сейчас", 44, *role); order = {s: np.argsort([-facts[s, 44][x] for x in sorted(facts[s, 44])], kind="stable") for s in range(5001, 5077)}
    fact = np.array([np.array([facts[s, 44][x] for x in sorted(facts[s, 44])], float)[order[s]] for s in range(5001, 5077)])
    miss = np.array([np.nan_to_num(now[s][order[s], 0]) - now[s][order[s], 1] for s in sorted(now)])
    for many in range(1, runs_most + 1):
        won = hit = seen = good = 0; rounds = 300
        for _ in range(rounds):
            for f in fact:
                votes = f + miss[rng.permutation(len(miss))[:many]]; final = np.empty(6)
                for i in range(6):
                    v, c = np.unique(votes[votes[:, i] != 0, i], return_counts=True); top = c.max() if len(c) else 0
                    final[i] = v[c.argmax()] if top >= 2 else np.sort(votes[:, i])[(many - 1) // 2]; seen += top >= 2; good += top >= 2 and final[i] == f[i]
                won += final.argmax() == 0; hit += (final == f).sum()
        k = rounds * len(fact); print(who, many, "решено", round(won / k, 3), "точных", round(hit / k, 2), "подтверждено", round(seen / k, 2), "из них верны", round(good / max(seen, 1), 4))
print("--- мелочи второго разбора")
def won(run, arm, role, seeds):
    """решена ли папка: названа площадка с наибольшей правдой"""
    out = {}
    for s in seeds:
        d = answer(store[run][f"{s}|44|{arm}|{role}"]["result"]); fact = facts.setdefault((s, 44), truth(s, 44))
        out[s] = d is not None and str(d.get("site")).strip().lower() == max(fact, key=fact.get).lower()
    return out
a, b = won("архив", "order:medium", "chair", range(2001, 2033)), won("архив", *H, range(2001, 2033))
more, less = sum(a[s] and not b[s] for s in a), sum(b[s] and not a[s] for s in a)
print("связи разрезаны, прошлый опыт:", sum(a.values()), sum(b.values()), "только группа", more, "только одна", less, "p", round(stats.binomtest(more, more + less).pvalue, 4))
both = (14 + 4 + 25 + 14) / 108; print("вес счёта 25 против 14 за +0,15 против нуля, бит", round(float(np.log2(stats.multinomial.pmf([25, 14, 37], 76, [(both + .15) / 2, (both - .15) / 2, 1 - both]) / stats.multinomial.pmf([25, 14, 37], 76, [both / 2, both / 2, 1 - both]))), 3))
print("коротких решено 15 из 43, наугад", round(43 / 6, 1), "p", round(stats.binomtest(15, 43, 1 / 6, alternative="greater").pvalue, 4))
x, y = won("сейчас", *G, range(5001, 5077)), won("сейчас", *H, range(5001, 5077)); kinds = np.array([sum(x[s] and y[s] for s in x), sum(x[s] and not y[s] for s in x), sum(y[s] and not x[s] for s in x), sum(not x[s] and not y[s] for s in x)])
draws = rng.multinomial(32, kinds / 76, 200000); ok = np.array([m > l and stats.binomtest(int(m), int(m + l)).pvalue <= .05 for m, l in sorted({(int(m), int(l)) for m, l in draws[:, 1:3]})]); pairs = {k: v for k, v in zip(sorted({(int(m), int(l)) for m, l in draws[:, 1:3]}), ok)}
passed = np.array([pairs[int(m), int(l)] for m, l in draws[:, 1:3]]); print("прошедшая проверка на 32 папках показала бы у группы", round(float((draws[passed, 0] + draws[passed, 1]).mean() / 32), 3), "на деле", round((kinds[0] + kinds[1]) / 76, 3))
