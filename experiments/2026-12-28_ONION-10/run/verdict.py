"""ONION-10: числа отчёта — из ответов раннера, по правилам плана (§7). python3 -B verdict.py [папка с ответами] [задание с химерой: chimera или запасное chimera_b] → ../numbers.json
Правила чтения — отдельными функциями; test_verdict.py проверяет их на крайних случаях (замок № 489). Кругов судьи может быть от одного до трёх: первая попытка и не больше двух кругов исправлений."""
import json, re, sys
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
def copies(j):
    """Счёт копий (copies.py) без длинных списков."""
    whole = j["внутри химеры"]; keep = ("точный кусок", "та же подстановка", "исходная функция", "пакет")
    return {"сумма по программам, байт": j["сумма по программам, байт"], **{k: {a: b for a, b in j[k].items()} for k in keep}, "внутри химеры": {k: v for k, v in whole.items() if isinstance(v, int)} | {"доля лишних копий": round(whole["байт в копиях сверх самой большой"] / whole["байт"], 4)}, "самые копируемые": [[k, a, b] for k, a, b in whole["больше всего места в копиях"][:10]]}

def main(base, job="chimera"):
    read = lambda job, name: json.loads((base / f"onion10_{job}" / f"{name}.json").read_text()); has = lambda job, name: (base / f"onion10_{job}" / f"{name}.json").exists()
    many, seen = read(job, "many"), read(job, "measure"); size = {k: {f: v["без неё"] for f, v in t.items()} for k, t in many["размер"].items()}; names = [n for n in T.ORDER if f"{n}-cli" in size["обычная"]]; single = {n: read(f"one_{n}", "one")["размер"]["без неё"] for n in names}
    whole, sums = size["обычная"]["chimera"], sum(single.values()); again = sum(size["обычная"][f"{n}-cli"] for n in names); pack = seen["архив, байт"]; n = {"химера из задания": f"onion10_{job}", "та же химера, собранная ещё раз, байт": {j: read(j, "many")["размер"]["обычная"]["chimera"]["без неё"] for j in ("chimera", "chimera_b", "copies") if j != job and has(j, "many") and "обычная" in read(j, "many").get("размер", {})}, "программ вошло": len(names), "не вошли": [c for c in T.ORDER if c not in names]}
    n["место"] = {"раздельно, байт": sums, "химера, байт": whole, "доля": round(whole / sums, 4), "вывод": by_place(whole / sums), "раздельно из общей базы, байт": again, "химера к ним": round(whole / again, 4), "нижняя граница": round(max(single.values()) / sums, 4), "по программам, байт": single}
    n["место"] |= {f"{k}: химера, байт": t["chimera"] for k, t in size.items() if k != "обычная"} | {"сжатые раздельные к сжатой химере": {how: round(pack[f"раздельные, {how}"] / pack[f"химера, {how}"], 3) for how in ("xz -9", "zstd с памятью 2 ГБ")}}
    n["место"] |= {"из общей базы по программам, байт": {c: size["обычная"][f"{c}-cli"] for c in names}, "из общей базы к раздельным": round(again / sums, 4), "архив, байт": pack, "части химеры, байт": seen["части файла"]["chimera"]}; n["сборка"] = {k: many["сборка"][k] for k in ("минут", "кусков собрано")}
    n["строк ради входа"] = {c: v["добавлено"] + v["изменено"] for c, v in many["химера"]["вход"].items()}; n["память"] = memory(seen["память"]); other = {"chimera": "chimera_b", "chimera_b": "chimera"}[job]
    if has(other, "measure"): n["память, та же химера на другой машине"] = memory(read(other, "measure")["память"])
    n["копии"] = {k: copies(read(j, "copies")) for k, j in (("все", "recount"), ("три", "recount_3")) if has(j, "copies")}
    n["вопросы"] = {c: asked(read(f"ask_{c}", "said")) for c in names}; n["карта"] = {k: v for k, v in seen["карта"].items() if k != "самые большие общие"}; n["запуск, мс"] = seen["запуск, мс [раздельная, химера]"]
    n["круги"] = []
    for r in (1, 2, 3):
        if not has(f"judge{r}_{names[0]}", "judge_обычная"): break
        both = {c: [read(f"judge{r}_{c}", f"judge_{k}") for k in ("О", "обычная")] for c in names}; rows = {c: program(x) for c, (_, x) in both.items()}; common = {c: program(o) for c, (o, _) in both.items()}
        n["круги"].append({**turn(rows), "по программам": rows, "О": {**turn(common), "по программам": common}, "по смыслу иначе у химеры, но не у О": {c: noticed(o, x) for c, (o, x) in both.items() if noticed(o, x)}})
    three = ("gridcraft", "cadcraft", "soundcraft"); small = {**read("pilot", "many")["размер"], **read("pilot_lto", "many")["размер"]}
    n["три программы"] = {k: {"химера, байт": t["chimera"]["без неё"], "раздельно из общей базы, байт": sum(t[f"{c}-cli"]["без неё"] for c in three), "доля": round(t["chimera"]["без неё"] / sum(t[f"{c}-cli"]["без неё"] for c in three), 4)} for k, t in small.items() if k in ("обычная", "lto")}
    n["три программы"]["обычная"] |= {"раздельно, байт": sum(read(f"one_{c}", "one")["размер"]["без неё"] for c in three)}
    harms = read("harms", "harm"); assert harms["химера, собранная после порч, — та же, что до них"]; harms = harms["порчи"]; found = {}          # первая попытка (onion10_pilot, onion10_harm_*) не в счёт: порчи накапливались
    for h in harms: found[h["номер"]] = {c: len(noticed(read(f"harm2_{c}", "judge_обычная"), read(f"harm2_{c}", f"judge_порча_{h['номер']}"))) for c in three}
    n["порчи"] = {"всего": len(harms), "замечено": sum(any(v.values()) for v in found.values()), "по порчам": found}; n["слова о поведении"] = words(n["порчи"]["замечено"]); last = n["круги"][-1]
    n["провал"] = failure(len(n["не вошли"]), whole / sums, last, len(n["круги"])); one = n["карта"]["скольким нужен → [кусков, байт]"]["1"][1] / n["карта"]["объединение, байт"]; first = n["круги"][0]
    n["ожидания"] = {"1 войдут все 18": len(names) == 18, "2 не больше половины": whole / sums <= 1 / 2, "3 не больше 2/3": whole / sums <= 2 / 3, "4 куски одной программы — больше половины": one > 1 / 2, "5 подвижные адреса: химера займёт больше памяти": n["память"]["обычная"]["доля"] > 1,
                     "6 закреплённые: меньше": n["память"]["закреплённая"]["доля"] < 1, "7 с первой попытки есть расхождение": first["с расхождениями"] > 0, "8 после исправлений — не больше чем у трёх": last["с расхождениями"] <= 3, "9 замечено не меньше 5 порч": n["порчи"]["замечено"] >= 5, "10 сжатые: в 1,3 раза": n["место"]["сжатые раздельные к сжатой химере"]["xz -9"] >= 1.3}
    (HERE.parent / "numbers.json").write_text(json.dumps(n, ensure_ascii=False, indent=1) + "\n"); return n
if __name__ == "__main__": print(json.dumps({k: v for k, v in main(Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parents[2] / "gha_out"), *sys.argv[2:3]).items() if k not in ("карта", "запуск, мс")}, ensure_ascii=False, indent=1)[:6000])
