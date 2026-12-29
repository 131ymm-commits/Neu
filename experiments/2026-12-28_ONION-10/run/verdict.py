"""ONION-10: числа отчёта — из ответов раннера, по правилам плана (§7). python3 -B verdict.py [папка с ответами] [задание с химерой: chimera или запасное chimera_b] → ../numbers.json
Правила чтения — отдельными функциями; test_verdict.py проверяет их на крайних случаях (замок № 489). Кругов судьи может быть от одного до трёх: первая попытка и не больше двух кругов исправлений."""
import itertools, json, re, sys, tomllib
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
REFUSED = re.compile(r'"isError": true|^\{"code": -\d+'); WHY = (("нужно открытое окно программы", r"desktop UI command|needs the open \w+ window|needs the running app"), ("сейчас недоступна: ничего не открыто или не выбрано", r"not available|no \w+(?: \w+)? (?:is )?(?:open|selected)|no active \w+|nothing (?:is )?selected"), ("не хватает подробностей или они не те", r"missing|required|must be|invalid param|bad param|did not match any variant|deserialize param|\bneeds? (?:a |an )?\\*`|\b(?:give|pass) (?:a |an )?\\*`"))
def asked(said, plan, unfit):
    """Из чего состоят вопросы. said — первый прогон раздельной программы (said.json), plan — список вопросов (ask/КЛОН.json), unfit — вопросы, на которые она сама дважды ответила по-разному.
    Отказ — просьба, которую программа не выполнила: чем их больше, тем слабее судья. Файл — запись о его содержимом: создали его команды, остался он от разговора или его положил сам судья."""
    n = {"просьб": 0, "из них ответ — отказ": 0, "отказы": {k: 0 for k in [w for w, _ in WHY] + ["иное"]}, "команд": 0, "из них негодных": 0, "файлов создали команды": 0, "из них годных": 0, "файлов осталось от разговоров": 0, "файлов положил судья": 0, "прочее": 0}
    part = {it["имя"]: (p, it.get("вход", {})) for p in ("разговоры", "файлы") for it in plan.get(p, [])}
    for q, a in said.items():
        title, what = q.split(": ", 1)
        if what.startswith(("папка/", "дом/")):
            kind, put = part[title]; key = "файлов положил судья" if what.startswith("папка/") and what[6:] in put else "файлов создали команды" if kind == "файлы" else "файлов осталось от разговоров"; n[key] += 1
            if key == "файлов создали команды": n["из них годных"] += q not in unfit
        elif what.startswith("команда ") and what[8:].isdigit(): n["команд"] += 1; n["из них негодных"] += q in unfit
        elif " {" in what:
            n["просьб"] += 1
            if REFUSED.search(a): n["из них ответ — отказ"] += 1; n["отказы"][next((w for w, p in WHY if re.search(p, a)), "иное")] += 1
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
    """Память по видам файла: середина из трёх замеров у раздельных из общей базы и у химеры. «Изменено у себя» — страницы файла программы, которые каждый процесс правит в своей памяти (Private_Dirty): прямой след подвижных адресов. Рядом — то же без самой тяжёлой программы: её данные одинаковы в обоих случаях и прячут разницу."""
    mid = lambda v: sorted(v)[1]; got = {}
    for kind in ("обычная", "закреплённая"):
        runs = {w: seen[f"{kind}, {w}"] for w in ("раздельно", "химера")}; a, b = (mid([t["всего, КБ"] for t in runs[w]]) for w in runs); fat = max(runs["раздельно"][0]["по программам"], key=runs["раздельно"][0]["по программам"].get); rest = {w: mid([t["всего, КБ"] - t["по программам"][fat] for t in ts]) for w, ts in runs.items()}
        got[kind] = {"раздельно, КБ": a, "химера, КБ": b, "доля": round(b / a, 4), "вывод": by_memory(b / a), "все замеры, КБ": {w: [t["всего, КБ"] for t in ts] for w, ts in runs.items()}, "изменено у себя, КБ": {w: [t["виды"]["программа: Private_Dirty"] for t in ts] for w, ts in runs.items()}, "самая тяжёлая": [fat, {w: mid([t["по программам"][fat] for t in ts]) for w, ts in runs.items()}],
                     "без самой тяжёлой: доля": round(rest["химера"] / rest["раздельно"], 4), "не ответили": sorted({x for ts in runs.values() for t in ts for x in t["не ответили"]})}
    return got
def shuffled(pairs):
    """Память с закреплёнными адресами по всем заданиям сразу. pairs — задание → (замеры программ по одной, замеры химеры). p — доля перестановок внутри заданий, полный перебор, где разница средних по размеру не меньше настоящей."""
    mean = lambda v: sum(v) / len(v); gap = lambda v, c: mean([v[i] for i in c]) - mean([x for i, x in enumerate(v) if i not in c]); real = sum(mean(x) - mean(o) for o, x in pairs)
    every = [sum(t) for t in itertools.product(*([gap(o + x, c) for c in itertools.combinations(range(len(o + x)), len(x))] for o, x in pairs))]
    return {"заданий": len(pairs), "замеров химеры": sum(len(x) for _, x in pairs), "химера к программам по одной": round(sum(mean(x) for _, x in pairs) / sum(mean(o) for o, _ in pairs), 4), "перестановок": len(every), "p двустороннее": round(sum(abs(t) >= abs(real) - 1e-6 for t in every) / len(every), 4)}
def swaps(disputed, lock, lists):
    """Спорные подмены: пакеты, которые программы велят брать из разных мест, а химера берёт из одного. disputed — пакет → подмена (JSON) → кто просит; lock — список версий химеры: пакет без источника взят из чьей-то папки.
    lists — программа → пакеты, с которыми она собрана сама. Ответ: кому на деле досталась чужая папка."""
    taken = {p["name"] for p in lock["package"] if p["name"] in disputed and "source" not in p}; own = {p: {c for how, cs in t.items() if "path" in json.loads(how) for c in cs} for p, t in disputed.items()}
    return {p: sorted(c for c, t in lists.items() if p in taken and c not in own[p] and any(k.rsplit(" ", 1)[0] == p for k in t)) for p in sorted(disputed)}
def patched(parts):
    """Таблицы адресов (.data.rel.ro, .got), которые каждая запущенная программа правит у себя, если адреса подвижные: сколько это на всех, когда программы порознь и когда все они — один файл. Сверяется с измеренным «изменено у себя»."""
    own = lambda t: t.get(".data.rel.ro", 0) + t.get(".got", 0); apart = [t for k, t in parts.items() if k != "chimera"]; return {"таблицы адресов химеры, байт": own(parts["chimera"]), "на всех: химера, КБ": round(own(parts["chimera"]) * len(apart) / 1024), "на всех: порознь, КБ": round(sum(map(own, apart)) / 1024)}
def copies(j):
    """Счёт копий (copies.py) без длинных списков."""
    whole = j["внутри химеры"]; keep = [k for k in ("точный кусок", "та же подстановка", "исходная функция", "пакет", "без копий под типы") if k in j]
    return {"сумма по программам, байт": j["сумма по программам, байт"], **{k: {a: b for a, b in j[k].items()} for k in keep}, "внутри химеры": {k: v for k, v in whole.items() if isinstance(v, int)} | {"доля лишних копий": round(whole["байт в копиях сверх самой большой"] / whole["байт"], 4)}, "самые копируемые": [[k, a, b] for k, a, b in whole["больше всего места в копиях"][:10]]}

def alone(j):
    """Из чего сложено то, что нужно одной программе (copies.py, байт). Пакеты только её; функции общих пакетов, которые зовёт она одна; те же функции, что и у других, но свой отпечаток — другие типы, другой пакет сборки. Граница между вторым и третьим неточная: уборка за типами (drop glue) считается своей у каждого типа, у части кусков имя пакета не видно, а разные исходные функции с одним именем без типов сливаются."""
    need = lambda level: j[level]["скольким нужно → [штук, байт]"]["1"][1]; by = j["точный кусок"]["по пакетам → [байт, из них нужно одной программе]"]; whole = sum(one for _, one in by.values()); assert whole >= need("исходная функция") >= need("пакет"); tongue = [v for k, v in by.items() if k.split("[")[0] in ("core", "alloc", "std", "std_detect", "compiler_builtins")]
    return {"всего": whole, "пакеты только её": need("пакет"), "функции общих пакетов, нужные ей одной": need("исходная функция") - need("пакет"), "те же функции, что у других, но свой отпечаток": whole - need("исходная функция"), "библиотеки самого языка: [байт, из них нужно одной программе]": [sum(v[i] for v in tongue) for i in (0, 1)]}

def proven(first, then):
    """Причина доказана, если раздельная программа с одной переменой на каждый спорный вопрос отвечает как химера. first — повторы спорных вопросов (Р и химера), then — те же вопросы у Р и у программы с переменой.
    Прогоны идут на разных машинах, и сама Р может ответить чуть иначе (vectorcraft не находит папку шрифтов там, где не собиралась). Поэтому сравнивается перемена: какие строки ответа ушли и какие пришли."""
    said = lambda j, q, k: [a for _, a in j["вопросы"][q][k]]; odd = [q for q in first["вопросы"] if said(first, q, "обычная") != said(first, q, "Р") and q not in first["у самой Р непостоянны"]]
    lines = lambda j, q, k: Counter(l for a in said(j, q, k) for l in a.splitlines()); change = lambda j, q, k: (lines(j, q, "Р") - lines(j, q, k), lines(j, q, k) - lines(j, q, "Р"))
    same = [q for q in odd if q in then["вопросы"] and change(then, q, "причина") == change(first, q, "обычная") != (Counter(), Counter())]; own = [q for q in odd if q in then["вопросы"] and said(then, q, "причина") == said(then, q, "Р")]
    return {"спорных вопросов": len(odd), "ответила как химера": len(same), "ответила как раздельная": len(own), "доказана": bool(odd) and len(same) == len(odd)}
def proven_own(first, then):
    """То же для собственных проверок издателя: с одной переменой у раздельной программы сломались ровно те же проверки, что в химере. first — ответ судьи о химере, then — о программе с переменой; слова сломавшихся судья сохраняет только в then."""
    broken, now = (set(j["проверки"]["сравнение"]["какие сломались"]) for j in (first, then)); return {"проверок сломалось в химере": len(broken), "сломались и здесь": len(broken & now), "сломались только здесь": len(now - broken), "доказана": bool(broken) and broken == now, "слова сломавшихся": then["проверки"].get("что сказали сломавшиеся")}
def chance(j):
    """Повтор вопросов, где ответ решает случай: сколько раз из скольких он был не самым частым, по худшему вопросу."""
    return {"вопросов": len(j["вопросы"]), "раз": j["раз"], "не самый частый ответ, раз": {k: max(sum(c for c, _ in q[k]) - max(c for c, _ in q[k]) for q in j["вопросы"].values()) for k in ("Р", "О", "обычная")}}
def usual(a, b):
    """Два повтора одних вопросов на разных машинах: у скольких самый частый ответ отдельной программы сменился."""
    top = lambda j, q: max(j["вопросы"][q]["Р"], key=lambda x: x[0])[1]; return sum(top(a, q) != top(b, q) for q in a["вопросы"] if q in b["вопросы"])
def silence(j):
    """Каким бывает иной ответ в повторе: сколько ответов всех троих не совпало с самым частым ответом отдельной программы и сколько из них — молчание (не уложилась в срок)."""
    n = {"иных ответов": 0, "из них молчание": 0}
    for q in j["вопросы"].values():
        usual_ = max(q["Р"], key=lambda x: x[0])[1]
        for k in q:
            for c, a in q[k]:
                if a != usual_: n["иных ответов"] += c; n["из них молчание"] += c * (a == "молчит")
    return n
def gifts(own, common):
    """Что программа получает от соседей через общий список. own — программа → {«пакет версия»: переключатели}, common — то же у химеры. Пара — программа и пакет, с которым она собрана сама."""
    line = lambda k: ((n := k.rsplit(" ", 1))[0], T.L.room(T.L.number(n[1]))); have = {}; known = {k for t in own.values() for k in t}
    for k, signs in common.items(): have.setdefault(line(k), {})[k] = set(signs)
    n = {"пар": 0, "чужая версия": 0, "такой версии нет ни у кого": 0, "лишние переключатели": 0, "из них при той же версии": 0, "разных видов у программ (пакет, версия, переключатели)": len({(k, *sorted(s)) for t in own.values() for k, s in t.items()}), "видов в общей базе": len(common)}
    for t in own.values():
        for k, signs in t.items():
            if not (now := have.get(line(k))): continue
            n["пар"] += 1; n["чужая версия"] += k not in now; n["такой версии нет ни у кого"] += k not in now and not known & now.keys(); more = not set.union(*([now[k]] if k in now else now.values())) <= set(signs); n["лишние переключатели"] += more; n["из них при той же версии"] += more and k in now
    return n
def nobody(own, common):
    """Переключатели, которых не просила ни одна программа: они включились оттого, что просьбы сложились. Сверяются только пакеты, у которых та же версия есть и у программ."""
    asked = {}
    for t in own.values():
        for k, signs in t.items(): asked.setdefault(k, set()).update(signs)
    extra = {k: sorted(set(signs) - asked[k]) for k, signs in common.items() if k in asked and set(signs) - asked[k]}; return {"сверено пакетов": sum(k in asked for k in common), "пакетов с лишним": len(extra), "лишних переключателей": sum(map(len, extra.values())), "какие": extra}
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
def moved(trees):
    """Чем «отдельные» программы уже отличаются от выпущенных издателем: их ещё до химеры перевели на одну ревизию библиотеки (ONION-09). trees — программа → запись one.json «дерево»; заплаты — из папок ONION-09."""
    size = lambda v: len(v) if isinstance(v, (list, dict)) else v or 0; past = HERE.parents[1] / "2026-12-28_ONION-09/run"; lines = {c: sum(l[:1] in "+-" and l[:3] not in ("+++", "---") for l in (past / t["правка"]).read_text(errors="replace").splitlines() if l) for c, t in trees.items() if t.get("правка")}
    return {"программ с поднятыми версиями": sum(size(t.get("поднято версий")) > 0 for t in trees.values()), "версий поднято": sum(size(t.get("поднято версий")) for t in trees.values()), "подмен добавлено": sum(size(t.get("подмен добавлено")) for t in trees.values()), "программ с правками": len(lines), "строк в правках": sum(lines.values())}
def main(base, job="chimera"):
    read = lambda job, name: json.loads((base / f"onion10_{job}" / f"{name}.json").read_text()); has = lambda job, name: (base / f"onion10_{job}" / f"{name}.json").exists()
    many, seen = read(job, "many"), read(job, "measure"); size = {k: {f: v["без неё"] for f, v in t.items()} for k, t in many["размер"].items()}; names = [n for n in T.ORDER if f"{n}-cli" in size["обычная"]]; single = {n: read(f"one_{n}", "one")["размер"]["без неё"] for n in names}
    whole, sums = size["обычная"]["chimera"], sum(single.values()); again = sum(size["обычная"][f"{n}-cli"] for n in names); pack = seen["архив, байт"]; n = {"химера из задания": f"onion10_{job}", "та же химера, собранная ещё раз, байт": {j: read(j, "many")["размер"]["обычная"]["chimera"]["без неё"] for j in ("chimera", "chimera_b", "copies") if j != job and has(j, "many") and "обычная" in read(j, "many").get("размер", {})}, "программ вошло": len(names), "не вошли": [c for c in T.ORDER if c not in names]}
    n["место"] = {"раздельно, байт": sums, "химера, байт": whole, "доля": round(whole / sums, 5), "вывод": by_place(whole / sums), "раздельно из общей базы, байт": again, "химера к ним": round(whole / again, 4), "нижняя граница": round(max(single.values()) / sums, 4), "по программам, байт": single}
    n["место"] |= {f"{k}: химера, байт": t["chimera"] for k, t in size.items() if k != "обычная"} | {"сжатые раздельные к сжатой химере": {how: round(pack[f"раздельные, {how}"] / pack[f"химера, {how}"], 3) for how in ("xz -9", "zstd с памятью 2 ГБ")}}
    n["место"]["слитая: из общей базы по одной, байт"] = sum(size["слитая"][f"{c}-cli"] for c in names)          # одинаковый машинный код слит сборщиком файла — у химеры и у тех же программ по одной
    n["место"] |= {"из общей базы по программам, байт": {c: size["обычная"][f"{c}-cli"] for c in names}, "из общей базы к раздельным": round(again / sums, 4), "архив, байт": pack, "части химеры, байт": seen["части файла"]["chimera"]}; n["сборка"] = {k: many["сборка"][k] for k in ("минут", "кусков собрано")}
    n["строк ради входа"] = {c: v["добавлено"] + v["изменено"] for c, v in many["химера"]["вход"].items()}; n["память"] = memory(seen["память"]); other = {"chimera": "chimera_b", "chimera_b": "chimera"}[job]
    n["таблицы адресов"] = patched(seen["части файла"])
    if has(other, "measure"): n["память, та же химера на другой машине"] = memory(read(other, "measure")["память"])
    seats = [j for j in ("chimera", "chimera_b", "chimera2", "chimera3") if has(j, "measure")]; n["шум памяти, закреплённые"] = {"доли по заданиям": {j: memory(read(j, "measure")["память"])["закреплённая"]["доля"] for j in seats}, **shuffled([[[t["всего, КБ"] for t in read(j, "measure")["память"][f"закреплённая, {w}"]] for w in ("раздельно", "химера")] for j in seats])}
    clean = lambda t: {k: v for k, v in t.items() if k.strip()}; lists = {c: clean(read(f"one_{c}", "pieces")) for c in names}; n["от соседей"] = {k: gifts(lists, clean(read(j, "pieces"))) for k, j in (("первая попытка", job), ("первый круг", "chimera2"), ("второй круг, не больше", "chimera3")) if has(j, "pieces")}          # второй круг — верхняя оценка: pieces.json складывает переключатели двух копий одной версии
    n["чего не просил никто"] = {k: nobody(lists, clean(read(j, "pieces"))) for k, j in (("первая попытка", job), ("первый круг", "chimera2")) if has(j, "pieces")}; n["словарь правописания"] = {**{f"у пакета craft просят {s}": [c for c, t in lists.items() if s in t.get("craft 0.1.0", [])] for s in ("ui", "text")}, "у craft-text в базе": {j: clean(read(j, "pieces"))["craft-text 0.1.0"] for j in (job, "chimera2", "chimera3") if has(j, "pieces")}, "у craft-text у программ": {c: t["craft-text 0.1.0"] for c, t in lists.items() if "craft-text 0.1.0" in t}}
    n["соединительных пакетов"] = sum(k.startswith(("one-", "chimera ")) for k in clean(read(job, "pieces"))); n["спорные подмены: кому досталась чужая папка"] = {k: swaps(read(j, "many")["химера"]["спорные подмены"], tomllib.loads((base / f"onion10_{j}" / "chimera.lock").read_text()), lists) for k, j in (("первая попытка", job), ("первый круг", "chimera2"))}; n["прежний код"] = moved({c: read(f"one_{c}", "one")["дерево"][c] for c in names})
    n["копии"] = {k: copies(read(j, "copies")) for k, j in (("все", "single"), ("три", "recount_3")) if has(j, "copies")}; assert n["копии"]["все"].items() >= {k: v for k, v in copies(read("recount", "copies")).items() if k != "точный кусок"}.items()          # третий счёт повторил второй и добавил к нему две строки
    words2 = read("texts2", "texts"); n["база до печати"] = unprinted(words2["пакет → вид → байт"], lists) | {"с файлами данных, байт": sum(b for t in words2["пакет → вид → байт"].values() for b in t.values()), "сжато xz -9, байт": words2["сжато xz -9, байт"]}
    plans = {c: json.loads((HERE / "ask" / f"{c}.json").read_text()) for c in names}; unfit = {c: read(f"judge1_{c}", "judge_обычная")["вопросы"] for c in names}; assert all(v["вопросов"] - v["годных"] == len(v["негодные"]) for v in unfit.values())          # список негодных не обрезан
    n["вопросы"] = {c: asked(read(f"ask_{c}", "said"), plans[c], set(unfit[c]["негодные"])) for c in names}; n["негодных вопросов"] = sum(len(v["негодные"]) for v in unfit.values()); n["карта"] = {k: v for k, v in seen["карта"].items() if k != "самые большие общие"}
    n["нужное одной программе"] = alone(read("single", "copies")); assert n["нужное одной программе"]["всего"] == n["карта"]["скольким нужен → [кусков, байт]"]["1"][1]          # два счёта одного и того же: карта из measure.py и copies.py
    small = {c: read(f"small1_{c}", "small") for c in names}; assert all(v["байт"]["Р"] == single[c] and v["байт"]["Х"] == whole for c, v in small.items())          # запуск — второй замер: в первом (measure.json) время округлено ожиданием Python
    n["запуск, мс"] = {c: v["запуск, мс"] for c, v in small.items()}; by_one = {k: sum(v["xz -9, байт"][k] for v in small.values()) for k in "РО"}; n["место"]["архив каждой по отдельности, байт"] = by_one; n["место"]["сжатые раздельные к сжатой химере"]["xz -9, каждая отдельно, Р"] = round(by_one["Р"] / pack["химера, xz -9"], 3)
    n["причины"] = {f.name.removeprefix("onion10_cause_"): {"перемены": read(f.name.removeprefix("onion10_"), "cause")["перемены"], **proven(read(f"again1_{f.name.split('_')[2]}", "again"), read(f.name.removeprefix("onion10_"), "again"))} for f in sorted(base.glob("onion10_cause_*")) if (f / "again.json").exists()}
    if has("cause_soundcraft_own", "judge_причина"): n["причины"]["soundcraft_own"] = {"перемены": read("cause_soundcraft_own", "cause")["перемены"], **proven_own(read("judge1_soundcraft", "judge_обычная"), read("cause_soundcraft_own", "judge_причина"))}
    n["ответ решает случай"] = {}          # повторы шатких ответов: again2 — на химере первого круга, again3 — на последней
    for c in names:
        tries = {j: read(f"{j}_{c}", "again") for j in ("again2", "again3") if has(f"{j}_{c}", "again")}
        if tries: qs = list(tries["again3"]["вопросы"]); n["ответ решает случай"][c] = {"повторы": {j: chance(x) for j, x in tries.items()}, "какие иные ответы": {j: silence(x) for j, x in tries.items()}, "прогон судьи → сколько из них негодны из-за самой отдельной программы": {r: sum(q in read(f"judge{r}_{c}", "judge_обычная")["вопросы"]["негодные"] for q in qs) for r in (1, 2, 3)}, **({"самый частый ответ отдельной программы сменился у": usual(*tries.values())} if len(tries) == 2 else {})}
    if has("twins", "twins"): n["одинаковые данные"] = {f"{f}, {r} круг": read("twins", "twins")[f"/{d}/x/обычная/{f}"] for f in ("chimera", "designcraft-cli") for r, d in (("первый", "also"), ("второй", "cache"))}
    if (HERE.parent / "contents.json").exists(): n["содержимое файлов"] = json.loads((HERE.parent / "contents.json").read_text())          # считает contents.py по файлам, которые сохранил повтор спорных вопросов
    n["круги исправлений"] = []
    for j in ("chimera2", "chimera3"):
        if not has(j, "measure"): break
        late, look = read(j, "many"), read(j, "measure"); fixed = {k: {f: v["без неё"] for f, v in t.items()} for k, t in late["размер"].items()}; made = late["химера"]
        n["круги исправлений"].append({"задание": f"onion10_{j}", "химера, байт": fixed["обычная"]["chimera"], "доля": round(fixed["обычная"]["chimera"] / sums, 5), "раздельно из общей базы, байт": sum(fixed["обычная"][f"{c}-cli"] for c in names), "по одной из общей базы, байт": {c: fixed["обычная"][f"{c}-cli"] for c in names}, "закреплённая: химера, байт": fixed["закреплённая"]["chimera"], "части химеры, байт": look["части файла"]["chimera"], "минут сборки": late["сборка"]["минут"], "память": memory(look["память"]), "версий сменено": made["версий поднято"], "собрано с версией, которой нет ни у одной": len(made["собрано с версией, которой нет ни у одной собранной программы"]),
                                       **{f"запуск с {w} адресами, мс [из общей базы, химера]": look["запуск, мс [раздельная, химера]"][k] for w, k in (("закреплёнными", "закреплённая"), ("подвижными", "обычная"))}, "свои копии": {c: {"скопировано пакетов": v["скопировано пакетов"], "своих пакетов на пути": v["своих пакетов на пути"], "адресов переписано у программы": v["адресов переписано у программы"], "спорные": sorted(v["спорные"])} for c, v in late.get("свои копии", {}).items()}})
    n["круги"] = []
    for r in (1, 2, 3):
        if not has(f"judge{r}_{names[0]}", "judge_обычная"): break
        both = {c: [read(f"judge{r}_{c}", f"judge_{k}") for k in ("О", "обычная")] for c in names}; rows = {c: program(x) for c, (_, x) in both.items()}; common = {c: program(o) for c, (o, _) in both.items()}
        joint = {c: noticed(o, x) for c, (o, x) in both.items() if noticed(o, x)}; steady = lambda c: read(f"again{r}_{c}", "again")["всегда иначе, чем у Р"]          # расходится химера, но не та же программа из общей базы — и расходится постоянно, при каждом из пяти повторов
        real = [c for c, qs in joint.items() if not has(f"again{r}_{c}", "again") or set(qs) & (set(steady(c).get("обычная", [])) - set(steady(c).get("О", [])))]
        n["круги"].append({**turn(rows), "негодных вопросов": sum(x["вопросы"]["вопросов"] - x["вопросы"]["годных"] for _, x in both.values()), "с расхождениями из-за самого соединения": len(real), "по программам": rows, "О": {**turn(common), "по программам": common}, "по смыслу иначе у химеры, но не у О": joint})
    three = ("gridcraft", "cadcraft", "soundcraft"); small = {**read("pilot", "many")["размер"], **read("pilot_lto", "many")["размер"]}
    n["три программы"] = {k: {"химера, байт": t["chimera"]["без неё"], "раздельно из общей базы, байт": sum(t[f"{c}-cli"]["без неё"] for c in three), "доля": round(t["chimera"]["без неё"] / sum(t[f"{c}-cli"]["без неё"] for c in three), 4)} for k, t in small.items() if k in ("обычная", "lto")}
    n["три программы"]["обычная"] |= {"раздельно, байт": sum(read(f"one_{c}", "one")["размер"]["без неё"] for c in three)}
    harms = read("harms", "harm"); assert harms["химера, собранная после порч, — та же, что до них"]; harms = harms["порчи"]; found = {}          # первая попытка (onion10_pilot, onion10_harm_*) не в счёт: порчи накапливались
    for h in harms: found[h["номер"]] = {c: len(noticed(read(f"harm2_{c}", "judge_обычная"), read(f"harm2_{c}", f"judge_порча_{h['номер']}"))) for c in three}
    n["порчи"] = {"всего": len(harms), "из скольких": read("harms", "harm")["функций библиотеки во всех"], "замечено": sum(any(v.values()) for v in found.values()), "по порчам": found}; n["слова о поведении"] = words(n["порчи"]["замечено"]); last = n["круги"][-1]
    n["провал"] = failure(len(n["не вошли"]), whole / sums, last, len(n["круги"])); one = n["карта"]["скольким нужен → [кусков, байт]"]["1"][1] / n["карта"]["объединение, байт"]; first = n["круги"][0]
    n["ожидания"] = {"1 войдут все 18": len(names) == 18, "2 не больше половины": whole / sums <= 1 / 2, "3 не больше 2/3": whole / sums <= 2 / 3, "4 куски одной программы — больше половины": one > 1 / 2, "5 подвижные адреса: химера займёт больше памяти": n["память"]["обычная"]["доля"] > 1,
                     "6 закреплённые: меньше": n["память"]["закреплённая"]["доля"] < 1, "7 с первой попытки есть расхождение, вызванное сборкой в один файл": first["с расхождениями из-за самого соединения"] > 0, "8 после исправлений — не больше чем у трёх": n["круги"][:2][-1]["с расхождениями"] <= 3, "9 замечено не меньше 5 порч": n["порчи"]["замечено"] >= 5, "10 сжатые: в 1,3 раза": n["место"]["сжатые раздельные к сжатой химере"]["xz -9, каждая отдельно, Р"] >= 1.3}
    (HERE.parent / "numbers.json").write_text(json.dumps(n, ensure_ascii=False, indent=1) + "\n"); return n
if __name__ == "__main__": print(json.dumps({k: v for k, v in main(Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parents[2] / "gha_out"), *sys.argv[2:3]).items() if k not in ("карта", "запуск, мс")}, ensure_ascii=False, indent=1)[:6000])
