"""ONION-10: числа отчёта — из ответов раннера, по правилам плана (§7). python3 -B verdict.py [папка с ответами] [задание с химерой: chimera или запасное chimera_b] → ../numbers.json
Правила чтения — отдельными функциями; test_verdict.py проверяет их на крайних случаях (замок № 489). Кругов судьи может быть от одного до трёх: первая попытка и не больше двух кругов исправлений."""
import json, re, sys
from collections import Counter
from pathlib import Path
import tree as T
HERE = Path(__file__).resolve().parent

def by_place(x): return "половина и больше была повторами" if x <= 1 / 2 else "заметно меньше" if x <= 2 / 3 else "провал по месту"
def by_memory(x): return "экономит" if x < 0.8 else "почти не экономит" if x <= 1 else "химера дороже"
def program(j):
    """Один клон у судьи: годные вопросы (разговор, файлы, собственные проверки), расхождения всех видов, состояние."""
    q, own = j["вопросы"], j.get("проверки", {}).get("сравнение", {}); good = q["годных"] + own.get("проверок, проходящих на своей", 0); tests = own.get("сломались", 0) + own.get("исчезли", 0); wrong = q["разошлись"] + tests
    return {"годных": good, "расхождений": wrong, "из них только порядок ключей": q["разошлись только порядком ключей"], "из них только сжатие": q["разошлись только сжатием"], "по смыслу": wrong - q["разошлись только порядком ключей"] - q["разошлись только сжатием"], "собственных проверок сломалось": tests,
            "то так, то эдак": q["то так, то эдак"] + own.get("то так, то эдак", 0), "состояние": "непроверенная" if good < 10 else "разошлась" if wrong else "ответила так же"}
def turn(rows):
    """Один круг судьи по всем вошедшим программам."""
    n = len(rows); count = lambda s: sum(r["состояние"] == s for r in rows.values()); left = [c for c, r in rows.items() if r["расхождений"]]
    return {"программ": n, "ответили так же": count("ответила так же"), "с расхождениями": len(left), "с расхождениями по смыслу": sum(r["по смыслу"] > 0 for r in rows.values()), "непроверенных": count("непроверенная"), "вывод о поведении возможен": count("непроверенная") * 3 <= n, "расхождений у": left}
def noticed(plain, bad):
    """Заметил ли судья порчу у этой программы: расхождение по смыслу, которого у обычной химеры на том же вопросе нет."""
    get = lambda j: set(j["вопросы"]["разошлись по смыслу"]) | {f"проверка {n}" for k in ("какие сломались", "какие исчезли") for n in j.get("проверки", {}).get("сравнение", {}).get(k, [])}
    return sorted(get(bad) - get(plain))
def asked(said):
    """Из чего состоят вопросы и сколько ответов — отказ (просьба без нужных параметров): чем больше отказов, тем слабее судья. said — ответы раздельной программы (said.json)."""
    n = {"просьб": 0, "из них ответ — отказ": 0, "команд": 0, "файлов": 0, "прочее": 0}
    for q, a in said.items():
        title, what = q.split(": ", 1)
        if what.startswith(("папка/", "дом/")): n["файлов"] += 1
        elif what.startswith("команда ") and what[8:].isdigit(): n["команд"] += 1
        elif " {" in what: n["просьб"] += 1; n["из них ответ — отказ"] += bool(re.search(r'"isError": true|^\{"code": -\d+', a))
        else: n["прочее"] += 1
    return n
def words(seen): return "программы остались собой" if seen >= 5 else "на эти вопросы ответили так же"
def failure(out, place, last, rounds, whole=18):
    """Условие провала: не вошли по правилам — больше трети; место — больше 2/3; после двух кругов исправлений расхождения — больше чем у трети вошедших. Кругов исправлений меньше двух, а расхождений больше трети — ещё не провал, а несделанная работа."""
    why = ["больше трети программ не вошли"] if out * 3 > whole else []
    why += ["химера больше 2/3 суммы раздельных"] if place > 2 / 3 else []
    if last["с расхождениями"] * 3 > last["программ"]: why += ["после двух кругов расхождения больше чем у трети программ" if rounds >= 3 else "круги исправлений не окончены"]
    return why

def memory(seen):
    """Память по видам файла: середина из трёх замеров у раздельных из общей базы и у химеры."""
    middle = lambda kind, way: sorted(t["всего, КБ"] for t in seen[f"{kind}, {way}"])[1]; got = {}
    for kind in ("обычная", "закреплённая"):
        a, b = middle(kind, "раздельно"), middle(kind, "химера"); got[kind] = {"раздельно, КБ": a, "химера, КБ": b, "доля": round(b / a, 4), "вывод": by_memory(b / a), "все замеры, КБ": {w: [t["всего, КБ"] for t in seen[f"{kind}, {w}"]] for w in ("раздельно", "химера")}, "не ответили": sorted({x for w in ("раздельно", "химера") for t in seen[f"{kind}, {w}"] for x in t["не ответили"]})}
    return got
def patched(parts, seen):
    """Сходится ли объяснение лишней памяти: таблицы адресов (.data.rel.ro, .got) каждая запущенная программа правит у себя, список правок (.rela.dyn) в памяти один на файл. У химеры и у программ порознь: сколько это должно занять и сколько памяти на деле убрало закрепление адресов, при котором править нечего."""
    own = lambda t: t.get(".data.rel.ro", 0) + t.get(".got", 0); fixes = lambda t: t.get(".rela.dyn", 0); apart = [t for k, t in parts.items() if k != "chimera"]; whole = parts["chimera"]; less = lambda w: seen["обычная"][w] - seen["закреплённая"][w]
    return {"таблицы адресов химеры, байт": own(whole), "химера: ожидалось, КБ": round((own(whole) * len(apart) + fixes(whole)) / 1024), "химера: закрепление убрало, КБ": less("химера, КБ"), "порознь: ожидалось, КБ": round(sum(own(t) + fixes(t) for t in apart) / 1024), "порознь: закрепление убрало, КБ": less("раздельно, КБ")}
def copies(j):
    """Счёт копий (copies.py) без длинных списков."""
    whole = j["внутри химеры"]; keep = [k for k in ("точный кусок", "та же подстановка", "исходная функция", "пакет", "без копий под типы") if k in j]
    return {"сумма по программам, байт": j["сумма по программам, байт"], **{k: {a: b for a, b in j[k].items()} for k in keep}, "внутри химеры": {k: v for k, v in whole.items() if isinstance(v, int)} | {"доля лишних копий": round(whole["байт в копиях сверх самой большой"] / whole["байт"], 4)}, "самые копируемые": [[k, a, b] for k, a, b in whole["больше всего места в копиях"][:10]]}

def alone(j):
    """Из чего сложено то, что нужно одной программе (copies.py, байт). Пакеты только её; функции общих пакетов, которые зовёт она одна; те же функции, что и у других, но свой отпечаток — другие типы, другой пакет сборки. Последнего не меньше, чем здесь: уборка за типами и функции, у которых тип в имени не виден, сосчитаны как разные."""
    need = lambda level: j[level]["скольким нужно → [штук, байт]"]["1"][1]; by = j["точный кусок"]["по пакетам → [байт, из них нужно одной программе]"]; whole = sum(one for _, one in by.values()); assert whole >= need("исходная функция") >= need("пакет"); tongue = [v for k, v in by.items() if k.split("[")[0] in ("core", "alloc", "std", "std_detect", "compiler_builtins")]
    return {"всего": whole, "пакеты только её": need("пакет"), "функции общих пакетов, нужные ей одной": need("исходная функция") - need("пакет"), "те же функции, что у других, но свой отпечаток": whole - need("исходная функция"), "библиотеки самого языка: [байт, из них нужно одной программе]": [sum(v[i] for v in tongue) for i in (0, 1)]}

def proven(first, then):
    """Причина доказана, если раздельная программа с одной переменой на каждый спорный вопрос отвечает как химера. first — повторы спорных вопросов (Р и химера), then — те же вопросы у Р и у программы с переменой.
    Прогоны идут на разных машинах, и сама Р может ответить чуть иначе (vectorcraft не находит папку шрифтов там, где не собиралась). Поэтому сравнивается перемена: какие строки ответа ушли и какие пришли."""
    said = lambda j, q, k: [a for _, a in j["вопросы"][q][k]]; odd = [q for q in first["вопросы"] if said(first, q, "обычная") != said(first, q, "Р") and q not in first["у самой Р непостоянны"]]
    lines = lambda j, q, k: Counter(l for a in said(j, q, k) for l in a.splitlines()); change = lambda j, q, k: (lines(j, q, "Р") - lines(j, q, k), lines(j, q, k) - lines(j, q, "Р"))
    same = [q for q in odd if q in then["вопросы"] and change(then, q, "причина") == change(first, q, "обычная") != (Counter(), Counter())]; own = [q for q in odd if q in then["вопросы"] and said(then, q, "причина") == said(then, q, "Р")]
    return {"спорных вопросов": len(odd), "ответила как химера": len(same), "ответила как раздельная": len(own), "доказана": bool(odd) and len(same) == len(odd)}
def gifts(own, common):
    """Что программа получает от соседей через общий список. own — программа → {«пакет версия»: переключатели}, common — то же у химеры. Пара — программа и пакет, с которым она собрана сама."""
    line = lambda k: ((n := k.rsplit(" ", 1))[0], T.L.room(T.L.number(n[1]))); have = {}; known = {k for t in own.values() for k in t}
    for k, signs in common.items(): have.setdefault(line(k), {})[k] = set(signs)
    n = {"пар": 0, "чужая версия": 0, "такой версии нет ни у кого": 0, "лишние переключатели": 0, "разных видов у программ (пакет, версия, переключатели)": len({(k, *sorted(s)) for t in own.values() for k, s in t.items()}), "видов в общей базе": len(common)}
    for t in own.values():
        for k, signs in t.items():
            if not (now := have.get(line(k))): continue
            n["пар"] += 1; n["чужая версия"] += k not in now; n["такой версии нет ни у кого"] += k not in now and not known & now.keys(); n["лишние переключатели"] += not set.union(*([now[k]] if k in now else now.values())) <= set(signs)
    return n
def unprinted(each, lists):
    """Та же база до «печати»: исходный текст (Rust, C, ассемблер) порознь — у каждой программы свои пакеты и свой язык — и одной базой. each — пакет химеры → вид → байт; lists — программа → её пакеты. Стоял другой выпуск пакета — берётся вес того, что в химере (самый тяжёлый из одноимённых)."""
    size = {k: v.get("Rust", 0) + v.get("C и ассемблер", 0) for k, v in each.items()}; name = lambda k: k.rsplit(" ", 1)[0]; heavy = {}
    for k, v in size.items(): heavy[name(k)] = max(heavy.get(name(k), 0), v)
    apart, other, lost = 0, 0, []
    for t in lists.values():
        apart += size["сам язык"]
        for k in t:
            if k not in size: other += name(k) in heavy; lost += [k] if name(k) not in heavy else []
            apart += size.get(k, heavy.get(name(k), 0))
    return {"порознь, байт": apart, "одна база, байт": sum(size.values()), "доля": round(sum(size.values()) / apart, 4), "взят другой выпуск": other, "пакетов нет в базе": sorted(set(lost))}
def main(base, job="chimera"):
    read = lambda job, name: json.loads((base / f"onion10_{job}" / f"{name}.json").read_text()); has = lambda job, name: (base / f"onion10_{job}" / f"{name}.json").exists()
    many, seen = read(job, "many"), read(job, "measure"); size = {k: {f: v["без неё"] for f, v in t.items()} for k, t in many["размер"].items()}; names = [n for n in T.ORDER if f"{n}-cli" in size["обычная"]]; single = {n: read(f"one_{n}", "one")["размер"]["без неё"] for n in names}
    whole, sums = size["обычная"]["chimera"], sum(single.values()); again = sum(size["обычная"][f"{n}-cli"] for n in names); pack = seen["архив, байт"]; n = {"химера из задания": f"onion10_{job}", "та же химера, собранная ещё раз, байт": {j: read(j, "many")["размер"]["обычная"]["chimera"]["без неё"] for j in ("chimera", "chimera_b", "copies") if j != job and has(j, "many") and "обычная" in read(j, "many").get("размер", {})}, "программ вошло": len(names), "не вошли": [c for c in T.ORDER if c not in names]}
    n["место"] = {"раздельно, байт": sums, "химера, байт": whole, "доля": round(whole / sums, 4), "вывод": by_place(whole / sums), "раздельно из общей базы, байт": again, "химера к ним": round(whole / again, 4), "нижняя граница": round(max(single.values()) / sums, 4), "по программам, байт": single}
    n["место"] |= {f"{k}: химера, байт": t["chimera"] for k, t in size.items() if k != "обычная"} | {"сжатые раздельные к сжатой химере": {how: round(pack[f"раздельные, {how}"] / pack[f"химера, {how}"], 3) for how in ("xz -9", "zstd с памятью 2 ГБ")}}
    n["место"] |= {"из общей базы по программам, байт": {c: size["обычная"][f"{c}-cli"] for c in names}, "из общей базы к раздельным": round(again / sums, 4), "архив, байт": pack, "части химеры, байт": seen["части файла"]["chimera"]}; n["сборка"] = {k: many["сборка"][k] for k in ("минут", "кусков собрано")}
    n["строк ради входа"] = {c: v["добавлено"] + v["изменено"] for c, v in many["химера"]["вход"].items()}; n["память"] = memory(seen["память"]); other = {"chimera": "chimera_b", "chimera_b": "chimera"}[job]
    n["лишняя память"] = patched(seen["части файла"], n["память"])
    if has(other, "measure"): n["память, та же химера на другой машине"] = memory(read(other, "measure")["память"])
    clean = lambda t: {k: v for k, v in t.items() if k.strip()}; lists = {c: clean(read(f"one_{c}", "pieces")) for c in names}; n["от соседей"] = {k: gifts(lists, clean(read(j, "pieces"))) for k, j in (("первая попытка", job), ("после исправлений", "chimera2")) if has(j, "pieces")}
    n["копии"] = {k: copies(read(j, "copies")) for k, j in (("все", "single"), ("три", "recount_3")) if has(j, "copies")}; assert n["копии"]["все"].items() >= {k: v for k, v in copies(read("recount", "copies")).items() if k != "точный кусок"}.items()          # третий счёт повторил второй и добавил к нему две строки
    n["база до печати"] = unprinted(read("texts2", "texts")["пакет → вид → байт"], lists)
    n["вопросы"] = {c: asked(read(f"ask_{c}", "said")) for c in names}; n["карта"] = {k: v for k, v in seen["карта"].items() if k != "самые большие общие"}
    n["нужное одной программе"] = alone(read("single", "copies")); assert n["нужное одной программе"]["всего"] == n["карта"]["скольким нужен → [кусков, байт]"]["1"][1]          # два счёта одного и того же: карта из measure.py и copies.py
    small = {c: read(f"small1_{c}", "small") for c in names}; assert all(v["байт"]["Р"] == single[c] and v["байт"]["Х"] == whole for c, v in small.items())          # запуск — второй замер: в первом (measure.json) время округлено ожиданием Python
    n["запуск, мс"] = {c: v["запуск, мс"] for c, v in small.items()}; by_one = {k: sum(v["xz -9, байт"][k] for v in small.values()) for k in "РО"}; n["место"]["архив каждой по отдельности, байт"] = by_one; n["место"]["сжатые раздельные к сжатой химере"]["xz -9, каждая отдельно, Р"] = round(by_one["Р"] / pack["химера, xz -9"], 3)
    n["причины"] = {f.name.removeprefix("onion10_cause_"): {"перемены": read(f.name.removeprefix("onion10_"), "cause")["перемены"], **proven(read(f"again1_{f.name.split('_')[2]}", "again"), read(f.name.removeprefix("onion10_"), "again"))} for f in sorted(base.glob("onion10_cause_*")) if (f / "again.json").exists()}
    if has("chimera2", "measure"):
        late, look = read("chimera2", "many"), read("chimera2", "measure"); fixed = {k: {f: v["без неё"] for f, v in t.items()} for k, t in late["размер"].items()}
        n["после исправлений"] = {"химера, байт": fixed["обычная"]["chimera"], "доля": round(fixed["обычная"]["chimera"] / sums, 4), "раздельно из общей базы, байт": sum(fixed["обычная"][f"{c}-cli"] for c in names), "закреплённая: химера, байт": fixed["закреплённая"]["chimera"], "память": memory(look["память"]), "версий сменено": late["химера"]["версий поднято"],
                                  "собрано с версией, которой нет ни у одной": len(late["химера"]["собрано с версией, которой нет ни у одной собранной программы"]), "запуск с закреплёнными адресами, мс [из общей базы, химера]": look["запуск, мс [раздельная, химера]"]["закреплённая"]}
    n["круги"] = []
    for r in (1, 2, 3):
        if not has(f"judge{r}_{names[0]}", "judge_обычная"): break
        both = {c: [read(f"judge{r}_{c}", f"judge_{k}") for k in ("О", "обычная")] for c in names}; rows = {c: program(x) for c, (_, x) in both.items()}; common = {c: program(o) for c, (o, _) in both.items()}
        joint = {c: noticed(o, x) for c, (o, x) in both.items() if noticed(o, x)}; steady = lambda c: read(f"again{r}_{c}", "again")["всегда иначе, чем у Р"]          # расходится химера, но не та же программа из общей базы — и расходится постоянно, при каждом из пяти повторов
        real = [c for c, qs in joint.items() if not has(f"again{r}_{c}", "again") or set(qs) & (set(steady(c).get("обычная", [])) - set(steady(c).get("О", [])))]
        n["круги"].append({**turn(rows), "с расхождениями из-за самого соединения": len(real), "по программам": rows, "О": {**turn(common), "по программам": common}, "по смыслу иначе у химеры, но не у О": joint})
    three = ("gridcraft", "cadcraft", "soundcraft"); small = {**read("pilot", "many")["размер"], **read("pilot_lto", "many")["размер"]}
    n["три программы"] = {k: {"химера, байт": t["chimera"]["без неё"], "раздельно из общей базы, байт": sum(t[f"{c}-cli"]["без неё"] for c in three), "доля": round(t["chimera"]["без неё"] / sum(t[f"{c}-cli"]["без неё"] for c in three), 4)} for k, t in small.items() if k in ("обычная", "lto")}
    n["три программы"]["обычная"] |= {"раздельно, байт": sum(read(f"one_{c}", "one")["размер"]["без неё"] for c in three)}
    harms = read("harms", "harm"); assert harms["химера, собранная после порч, — та же, что до них"]; harms = harms["порчи"]; found = {}          # первая попытка (onion10_pilot, onion10_harm_*) не в счёт: порчи накапливались
    for h in harms: found[h["номер"]] = {c: len(noticed(read(f"harm2_{c}", "judge_обычная"), read(f"harm2_{c}", f"judge_порча_{h['номер']}"))) for c in three}
    n["порчи"] = {"всего": len(harms), "замечено": sum(any(v.values()) for v in found.values()), "по порчам": found}; n["слова о поведении"] = words(n["порчи"]["замечено"]); last = n["круги"][-1]
    n["провал"] = failure(len(n["не вошли"]), whole / sums, last, len(n["круги"])); one = n["карта"]["скольким нужен → [кусков, байт]"]["1"][1] / n["карта"]["объединение, байт"]; first = n["круги"][0]
    n["ожидания"] = {"1 войдут все 18": len(names) == 18, "2 не больше половины": whole / sums <= 1 / 2, "3 не больше 2/3": whole / sums <= 2 / 3, "4 куски одной программы — больше половины": one > 1 / 2, "5 подвижные адреса: химера займёт больше памяти": n["память"]["обычная"]["доля"] > 1,
                     "6 закреплённые: меньше": n["память"]["закреплённая"]["доля"] < 1, "7 с первой попытки есть расхождение, вызванное сборкой в один файл": first["с расхождениями из-за самого соединения"] > 0, "8 после исправлений — не больше чем у трёх": last["с расхождениями"] <= 3, "9 замечено не меньше 5 порч": n["порчи"]["замечено"] >= 5, "10 сжатые: в 1,3 раза": n["место"]["сжатые раздельные к сжатой химере"]["xz -9, каждая отдельно, Р"] >= 1.3}
    (HERE.parent / "numbers.json").write_text(json.dumps(n, ensure_ascii=False, indent=1) + "\n"); return n
if __name__ == "__main__": print(json.dumps({k: v for k, v in main(Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parents[2] / "gha_out"), *sys.argv[2:3]).items() if k not in ("карта", "запуск, мс")}, ensure_ascii=False, indent=1)[:6000])
