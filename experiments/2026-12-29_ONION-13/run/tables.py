"""ONION-13: таблицы отчёта из ответа analyse.py, чтобы ни одно число не переписывалось руками. python3 -B tables.py ОТВЕТ.json
Промежуток «от — до» — наименьшее и наибольшее из трёх раннеров. Время — середина восемнадцати программ, у каждой — середина её кругов."""
import json, sys
import rules as R
KINDS = [R.PLAIN, *R.IMAGES]; MEMORY = [*KINDS, "DwarFS, чистит кеш"]; EMPTY = "—"
PLACE = ["телефон", "телефон, кусок 4 КиБ", "телефон, кусок 4 КиБ, ищет повторы", "тесный", "тесный, ищет повторы", "тесный, lzma", "DwarFS", "DwarFS, ищет повторы везде", "DwarFS, предел"]
def num(x, d=0): return EMPTY if x is None else f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace("-", "−")
def span(v, d=0, scale=1.0):
    """Три раннера: от — до; одинаковые после округления — одним числом."""
    v = [x * scale for x in v if x is not None]
    if not v: return EMPTY
    a, b = num(min(v), d), num(max(v), d); return a if a == b else f"{a} — {b}"
def table(title, head, rows): return "\n".join([f"**{title}**", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, r)) + " |" for r in rows), ""])

def place(out):
    p = out["место"]; raw, all_, one = p["как есть, байт"], p["вместе"], p["поодиночке"]; mb = lambda g, k: all_.get(f"{g}, {k}", [None])[0]; ratio = lambda a, b, d=2: num(a / b, d) if a and b else EMPTY; m = lambda x: num(x and x / 1e6)
    rows = [["без сжатия", m(raw.get("Р")), m(raw.get("Х")), ratio(raw.get("Х"), raw.get("Р")), m(raw.get("О")), ratio(raw.get("Х"), raw.get("О")), m(raw.get("В")), "1"]]
    rows += [[k, m(mb("Р", k)), m(mb("Х", k)), ratio(mb("Х", k), mb("Р", k)), m(mb("О", k)), ratio(mb("Х", k), mb("О", k)), m(mb("В", k)), ratio(mb("В", k), raw.get("В"))] for k in PLACE]
    yield table("Место, МБ: все программы группы в одном образе", ["вид", "Р, раздельно", "Х, химера", "Х к Р", "О, из общей базы", "Х к О", "В, выпуски", "В к исходному"], rows)
    rows = []
    for g in "РОВ":
        for k in R.IMAGES:
            v = one.get(f"{g}, {k}", {}).values(); a, b = 0 if None in v else sum(v), mb(g, k); rows.append([g, k, m(a or None), m(b), f"{num(100 * (1 - b / a), 1)} %" if a and b else EMPTY])
    yield table("Что дают повторы между программами", ["группа", "вид", "каждая в своём образе, сумма, МБ", "все в одном, МБ", "меньше на"], rows)
    yield table("Сколько собирался образ, минут по часам на четырёх ядрах (в скобках — минут процессора)", ["вид", *"РХОВ"], [[k, *(EMPTY if f"{g}, {k}" not in all_ else ("не годится; " if all_[f"{g}, {k}"][0] is None else "") + f"{num(all_[f'{g}, {k}'][1] / 60, 1)} ({num(all_[f'{g}, {k}'][2] / 60, 1)})" for g in "РХОВ")] for k in PLACE])
def runs(out, groups):
    d = out["описание"]; seen = [(g, k) for k in KINDS for g in groups if f"{g}, {k}" in d]; at = lambda g, k, what: d[f"{g}, {k}"][what]
    yield table("Запуск", ["вид", "группа", "первый, мс", "повторный, мс", "прочитано с диска при первом, МБ", "† дольше, чем с обычного диска, больше чем на 0,1 с, программ"],
                [[k, g, span(at(g, k, "первый запуск, с"), 0, 1000), span(at(g, k, "повторный, с"), 1, 1000), span(at(g, k, "прочитано с диска, МБ, типично"), 1), at(g, k, "† первый запуск дольше, чем с обычного диска, больше чем на 0,1 с, программ") if k != R.PLAIN else EMPTY] for g, k in seen])
    yield table("Запись прошлого запуска", ["вид", "группа", "без подачи, мс", "с подачей, мс", "разброс повторов, мс", "прочитано всего, МБ: без и с", "по правилу"],
                [[k, g, span(at(g, k, "первый запуск, с"), 1, 1000), span(at(g, k, "с подачей, с"), 1, 1000), span(out["разброс повторов, с"][f"{g}, {k}"], 1, 1000), f"{span(at(g, k, 'прочитано с диска, МБ, сумма'))} · {span(at(g, k, 'с подачей прочитано, МБ, сумма'))}", out["запись запуска"][f"{g}, {k}"]] for g, k in seen])
def delays(out):
    rows = []
    for k in R.IMAGES:
        for name in out["задержки против соперников, с"][k][0]: rows.append([k, name, span([m[name] for m in out["задержки против соперников, с"][k]], 1, 1000)])
    yield table("На сколько раздельная программа из образа запускается дольше, мс (граница 100)", ["образ", "сравнение", "разница"], rows)
    if "задержки В, с" in out: yield table("Выпуски издателя из образа: на сколько дольше, чем они же с обычного диска, мс", ["образ", "первый", "повторный", "по правилу"], [[k, *(span([m[t] for m in out["задержки В, с"][k]], 0, 1000) for t in ("первый", "повторный")), out["запуск В"][k]] for k in R.IMAGES])
def memory(out):
    d, own = out["память, КБ"], out["память, служебный процесс, КБ"]; mb = lambda g, k, way: span([m[way] for m in d[f"{g}, {k}"]], 0, 1024 / 1e6)
    yield table("Память: все 18 программ запущены и ждут, МБ", ["вид", "Р, первый способ", "Р, второй", "Х, первый способ", "Х, второй", "в том числе служебный процесс у Р"],
                [[k, mb("Р", k, 0), mb("Р", k, 1), mb("Х", k, 0), mb("Х", k, 1), span([x for r in own[k] for x in r], 0, 1024 / 1e6) if k in own else EMPTY] for k in MEMORY if f"Р, {k}" in d])
def verdict(out):
    yield table("Решение: " + out["решение"], ["вид", "запуск", "память: раздельным нужно", "вес химеры к раздельным в таком же образе", "химера не легче вдвое", "раздельные меньше химеры без сжатия", "итог"], [[k, r["запуск"], r["память"], num(r["доля химеры"], 3), "да" if r["химера не легче вдвое"] else "нет", "да" if r["меньше несжатой химеры"] else "нет", r["итог"]] for k, r in out["виды"].items()])
def machines(out):
    names = [f"{what}, {x}" for what in ("командные", "с окнами") for x in "абв"]; seen = lambda w: ", ".join(map(str, sorted({v[0] for v in w.values()}))) if w else EMPTY
    yield table("Машины", ["раннер", "процессор", "диск отдаёт подряд, МБ/с", "окно упреждения, которое система выбрала сама, КБ"], [[n, m[2].strip(), EMPTY if isinstance(d, str) else num(d), seen(w)] for n, m, d, w in zip(names, out["раннеры"], out["диск отдаёт подряд, МБ/с"], out["окно упреждения, КБ: само и наше"])])
def everything(out):
    for part in (machines(out), verdict(out), place(out), runs(out, "РХ"), delays(out), memory(out), runs(out, "В")): yield from part
if __name__ == "__main__": print("\n".join(everything(json.load(open(sys.argv[1])))))
