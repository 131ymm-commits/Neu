"""УИА-01: таблицы отчёта из ответа analyse.py. Написано до основных данных. Слова и выводы — в report.py, здесь только числа."""
import verdict as V
UIA, DEEP, PLAIN, REC = V.UIA, "УИА, в глубине", V.PLAIN, V.RECORD
def num(x, d=0): return "—" if x is None else f"{round(x, d) + 0.0:,.{d}f}".replace(",", " ").replace(".", ",")          # + 0.0 — чтобы не печатать «-0,0»
def mb(x, d=0): return num(None if x is None else x / 1e6, d)
def span(values, k=1.0, d=0):
    """От меньшего до большего по раннерам; одинаковые после округления — одним числом."""
    if values is None: return "—"
    if any(v is None for v in values): return "не на всех раннерах: " + span([v for v in values if v is not None], k, d)
    a, b = num(min(values) * k, d), num(max(values) * k, d); return a if a == b else f"{a}…{b}" if min(values) < 0 else f"{a}–{b}"
def table(head, rows): return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(str(c) for c in r) + " |" for r in rows)])

def launch(out):
    """Место и запуск: все виды, среда — в трёх состояниях. Задержка — против обычного диска без записи запуска, как в правиле, у обеих рук."""
    go, at, ready = out["запуск"], out["место, байт"], out["состояния"]["знакомая"]["готовые"]; rows = []
    def row(name, size, key, end):
        g, r = go[key], go.get(key + REC); both = lambda what: [span(g[what], 1000), span(r[what], 1000) if r else "—"]
        rows.append([name, size, *both("первый, с"), *both("дольше диска, первый, с"), span(g["повторный, с"], 1000), end])
    row(PLAIN, mb(out["как есть, байт"]), f"знакомая, {PLAIN}", "точка отсчёта")
    for k in V.READY: row(k, mb(min(at[k])), f"знакомая, {k}", ready[k][0])
    for s in ("новая", "знакомая", "остывшая"): row(f"**среда, {s}**", mb(max(at[f"УИА, {s}"])), f"{s}, {UIA}", go[f"{s}, {UIA}"]["по правилу"])
    return table(["вид", "место, МБ", "первый запуск, мс", "он же с записью запуска", "дольше диска, мс", "он же с записью", "повторный, мс", "по правилу"], rows)
def chances(out):
    """Каждый готовый вид против среды: что было бы, пройди он границу. Решение зависит от того, кто её прошёл, а это видно не из одного ответа."""
    a, b = (out["состояния"][s] for s in V.STATES); less = lambda state, size: num(100 * (1 - state["место"] / size), 1) + " %"
    return table(["готовый вид", "по правилу", "место, МБ", "среда меньше его: знакомая", "остывшая"], [[k, a["готовые"][k][0], mb(a["готовые"][k][1]), less(a, a["готовые"][k][1]), less(b, a["готовые"][k][1])] for k in sorted(V.READY, key=lambda k: a["готовые"][k][1])])
def path(out):
    """Место среды по ходу опыта: середина кругов, от раннера к раннеру."""
    return table(["когда", "место среды, МБ"], [[k, span(v, 1e-6, 1)] for k, v in out["место среды по суткам, байт"].items()])
def nights(out):
    """Чего стоит работа среды: первая ночь и служебный процесс при запуске."""
    k = 1024 / 1e6; n = out["первая ночь: секунд, секунд процессора, пик памяти КБ"]; rows = [["первая ночь, с", span([x[0] for x in n])], ["она же, секунд процессора", span([x[1] for x in n])], ["она же, пик памяти, МБ", span([x[2] for x in n], k)]]
    for s, v in out["служебный процесс, секунд процессора на запуск: до ответа и с уроком"].items(): rows += [[f"запуск, {s}: секунд процессора у службы до ответа", span([x[0] for x in v], 1, 2)], [f"запуск, {s}: они же вместе с уроком", span([x[1] for x in v], 1, 2)]]
    return table(["", "от раннера к раннеру"], rows)
def answers(out):
    rows = []
    for s, r in out["состояния"].items(): rows.append([s, f"**{r['ответ']}**", mb(r["место"]), r["запуск"], r["лучший годный"] or "никакой", mb(min(out["место, байт"][r["лучший годный"]])) if r["лучший годный"] else "—", num(100 * r["меньше его на"], 1) + " %" if r["меньше его на"] is not None else "—"])
    return table(["среда", "ответ", "место, МБ", "запуск", "лучший годный готовый вид", "его место, МБ", "среда меньше его на"], rows)
def against(out):
    """Обязательный список: все строки, какие посчитал разбор, без выбора."""
    rivals = list(out["против"]); unit = {"сборка, секунд процессора": (1, 0, "с"), "память, первый способ": (1024 / 1e6, 0, "МБ"), "память, второй способ": (1024 / 1e6, 0, "МБ")}; what = dict.fromkeys(w for r in rivals for w in out["против"][r]); rows = []
    for w in what:
        k, d, u = unit.get(w, (1000, 0, "мс")); ours = next(out["против"][r][w][1] for r in rivals if w in out["против"][r]); line = [f"{w}, {u}", span([p[0] for p in ours], k, d)]
        for r in rivals: x = out["против"][r].get(w); line += [f"{span([p[1] for p in x[1]], k, d)} — среда **{x[0]}**" if x else "—"]
        rows.append(line)
    return table(["", "среда", *rivals], rows)
def works(out):
    return table(["дело", "вид", "до приветствия, мс", "до последнего ответа, мс", "с диска, МБ на программу"], [[*k.split(", ", 1)] + [span([x[0] for x in v], 1000), span([x[1] for x in v], 1000), span([x[2] for x in v], 1, 1)] if not k.startswith("новое дело, из") else ["новое дело, из глубины", UIA, span([x[0] for x in v], 1000), span([x[1] for x in v], 1000), span([x[2] for x in v], 1, 1)] for k, v in out["дела"].items()])
def memory(out):
    k = 1024 / 1e6; return table(["все восемнадцать разом", "сумма долей со служебным процессом, МБ", "убыло свободной, МБ", "из них служебный процесс, МБ", "молчали, программ"], [[n, span([x[0] for x in v], k), span([x[1] for x in v], k), span([x[2] for x in v], k), span([x[3] for x in v])] for n, v in sorted(out["память, КБ"].items(), key=lambda x: x[1][0][0])])

NAMES = {"programs": "18 программ", "releases": "выпуски издателя", "system": "готовая система", "sources": "исходники Linux", "weights": "веса, 16 бит", "weights8": "веса, 8 бит", "text": "Википедия, 100 МБ"}
def places(out):
    s = out["наборы"]; kinds = list(dict.fromkeys(k for v in s["место, байт"].values() for k in v if "УИА, " not in k or k == DEEP)); sets = [x for x in NAMES if x in s["место, байт"]]
    return table(["вид, МБ", *(NAMES[x] for x in sets)], [["как есть", *(mb(s["как есть, байт"][x]) for x in sets)]] + [[f"**{k}**" if k in (UIA, DEEP) else k, *(mb(s["место, байт"][x].get(k)) for x in sets)] for k in kinds])
def shares(out):
    s = out["наборы"]["догадки, доли"]; sets = [x for x in NAMES if x in s]; return table(["сколько места даёт", *(NAMES[x] for x in sets)], [[g, *(num(100 * s[x][k], 1) + " %" for x in sets)] for g, k in (("угадывание вида данных", "вид"), ("подбор похожих соседей", "соседи"))])
def reading(out):
    s, r = out["наборы"]["подряд, МБ/с"], out["наборы"]["вразброс, мс: середина и девять из десяти"]; sets = [x for x in NAMES if x in s]; kinds = list(dict.fromkeys(k for v in s.values() for k in v))
    a = table(["подряд, МБ/с: первый заход → третий", *(NAMES[x] for x in sets)], [[k, *(f"{num(s[x][k][0])} → {num(s[x][k][-1])}" if k in s[x] else "—" for x in sets)] for k in kinds])
    b = table(["случайная страница, мс: середина (девять из десяти быстрее), первый заход → третий", *(NAMES[x] for x in sets)], [[k, *(f"{num(r[x][k][0][0], 1)} ({num(r[x][k][0][1], 1)}) → {num(r[x][k][-1][0], 1)} ({num(r[x][k][-1][1], 1)})" if k in r.get(x, {}) else "—" for x in sets)] for k in kinds]); return a + "\n\n" + b
def after(out):
    """Чего стоят чтения: место среды до них и после — прочитанное дважды она держит в быстрых копиях, пока по нему не перестанут ходить."""
    s = out["наборы"]; size, late = s["место, байт"], s["место после чтений, байт"]; sets = [x for x in NAMES if late.get(x)]
    return table(["место, МБ: до чтений → после", *(NAMES[x] for x in sets)], [[k, *(f"{mb(size[x][k])} → {mb(late[x][k])}" for x in sets)] for k in (UIA, DEEP)])
def order(out):
    c = out["наборы"]["цена порядка: секунд процессора, пик памяти КБ"]; size = out["наборы"]["как есть, байт"]; return table(["набор", "уложить: секунд процессора на гигабайт", "пик памяти, МБ", "увести в глубину: секунд процессора на гигабайт", "пик памяти, МБ"], [[NAMES[x], num(c[x][UIA][0] / size[x] * 1e9), num(c[x][UIA][1] * 1024 / 1e6), num(c[x][DEEP][0] / size[x] * 1e9), num(c[x][DEEP][1] * 1024 / 1e6)] for x in NAMES if c.get(x)])
def life(out):
    """Ответ по правилу, то, из чего он сложился, и таблица по родам запусков."""
    l, why = out["жизнь"], out["жизнь"]["ответ, из чего"]
    if "запусков" not in l: return f"**Ответ: {l['ответ']}.** Среда отказала: {why['отказ среды']}"
    rows = [[k, l["запусков этого рода"][k], "не ответила" if v is None else num(v * 1000)] for k, v in l["дольше диска, середина, с"].items()]
    return f"**Ответ: {l['ответ']}.** Типично дольше границы запускаются: {', '.join(why['с задержкой']) or 'никакие'}. Наибольшее место за 90 суток — {mb(why['наибольшее место'])} МБ, у лучшего годного готового вида — {mb(why['место готового'])}.{" Не сошлись байты: " + "; ".join(x[1] for x in why["чужие байты"]) + "." if "чужие байты" in why else ""}\n\n" + table(["запуск", "сколько их", "дольше диска, середина, мс"], rows)
def policies(out):
    if "порядки, с" not in out["жизнь"]: return "Не сосчитаны: среда отказала."
    p = out["жизнь"]["порядки, с"]; return table(["порядок", "цена, с"], [[k, num(v, 1)] for k, v in sorted(p.items(), key=lambda x: x[1])])
