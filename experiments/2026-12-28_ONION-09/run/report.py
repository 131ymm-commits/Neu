"""ONION-09: собирает REPORT.md; все числа — из ответов в gha_out и файлов опыта. python3 -B run/report.py [--check]"""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from kinds import complaints, load as patches, sort
from read import FIRST, HEAVY, load
from statistics import median
ROOT = HERE.parents[2]; OUT = ROOT / "gha_out"; r = load(); T = r["клоны"]; get = lambda f, d: json.loads(f.read_text()) if f.exists() else d
old = json.loads((ROOT / "experiments/2026-12-26_ONION-07/summary.json").read_text()); size = {c: v["строк"] for c, v in json.loads((ROOT / "experiments/2026-12-26_ONION-05/results/analysis.json").read_text())["клоны"].items()}
plan = json.loads((HERE / "layers.json").read_text()); causes = json.loads((HERE / "causes.json").read_text()); theirs = get(HERE.parent / "results/publisher.json", {}); read_by_eye = get(HERE / "publisher_read.json", {})
m = lambda x, n=1: f"{x:.{n}f}".replace(".", ","); k = lambda x: f"{x:,}".replace(",", " "); names = lambda c: ", ".join(c)
moved, run, seen = r["переведены"], r["сравнены"], r["судья"]; lines = {c: T[c]["строк"] for c in T}; broke, ran = r["сломалось"], r["проходило"]; wait = [c for c in T if "проверки" not in T[c]]
dates = {}
for f in OUT.glob("onion07_*/matrix.json"):
    for s, i in json.loads(f.read_text()).get("ревизии", {}).items(): dates[s] = i["дата"]
born = lambda c: (lambda d: f"{d[8:10]}.{d[5:7]}")(next((v for s, v in dates.items() if plan["клоны"][c]["ревизии"][0].startswith(s) or s.startswith(plan["клоны"][c]["ревизии"][0])), "????-??-??"))
def checks(c):
    t = T[c].get("проверки")
    return "ждёт" if not t else f"{t['сломалось']} из {k(t['проходило'])}" if t["сравнены"] else "не сравнить"
def noticed(c):
    j = T[c].get("судья"); return "—" if c == "texturecraft" else "ждёт" if not j else ("да" if j["замечена"] else "нет") if j["измерен"] else "не измерено"
rows = "\n".join(f"| {c} | {born(c)} | {' → '.join(map(str, T[c]['ошибок по кругам']))} | {T[c]['строк'] - T[c]['из них в проверках']} / {T[c]['из них в проверках']} / {T[c]['строк в зависимостях']} | {T[c]['файлов']} | {checks(c)} | {noticed(c)} |" for c in FIRST + HEAVY if c in T)
kinds = sort(patches()); total = [sum(x[i] for c in kinds.values() for x in c.values()) for i in (0, 1)]; order = sorted(kinds, key=lambda n: -sum(x[0] for x in kinds[n].values())); top = sum(sum(x[0] for x in kinds[n].values()) for n in order[:3])
what = "\n".join(f"| {n} | {sum(x[0] for x in kinds[n].values())} | {sum(x[1] for x in kinds[n].values())} | {names(kinds[n]) if len(kinds[n]) < 4 else str(len(kinds[n]))} |" for n in order)
first, every = sum(T[c]["ошибок по кругам"][0] for c in T), sum(T[c]["ошибок всего"] for c in T); listed = {c: v["полный слой"][0] for c, v in old["цена на свежей"]["клоны"].items() if c in T}
clean = [c for c in run if T[c]["проверки"]["сломалось"] == 0]; share = lambda a, b: m(100 * a / b, 2) if b else "—"; merged = {c: T[c]["строк слияния"] for c in T if T[c]["строк слияния"]}
six = [c for c in FIRST if c in moved]; seen6 = [seen[c] for c in FIRST if c in seen]
yes = lambda b: "ждёт" if b is None else "да" if b else "нет"
# Проверяющий, круг исправлений (†) и причины, проверенные опытом
review = json.loads((HERE / "review.json").read_text()); found, weak = review["находки"], review["проверки"]; touched = sorted({c for f in found for c in f["клоны"]}); quiet = [f for f in found if not f["моя правка на этом месте"]]
broken_rule = sorted({c for w in weak[:3] for c in w["клоны"]}); strict = [c for c in moved if c not in broken_rule]; stand = len(old["layer"]["на свежей"]) + len(strict)                # строгое чтение плана: правило 2 нарушено — клон не стоит
slug = lambda c: c.replace("-", "_"); again = {c: (get(OUT / f"onion09_fixed_{slug(c)}/movefixed.json", {}), next((x for part in ("tests_fixed2", "tests_fixed") if (x := get(OUT / f"onion09_{part}_{slug(c)}/testsfixed.json", {})).get("сравнение")), {})) for c in touched}
def after(c):
    """Клон после исправлений: собрался ли, строк в коде и проверках, сломалось, проходило."""
    a, b = again.get(c, ({}, {})); built = bool(a) and a["код"]["код"] == a["проверки"]["код"] == 0 and not a["запрещённое"]; x = b.get("сравнение") or {}
    return built if a else None, sum(a["цена"][z][y] for z in ("код", "проверки") for y in ("добавлено", "убрано")) if a else None, x.get("сломались"), x.get("проверок, проходящих на своей")
final = {c: after(c) for c in touched}; ready = all(v[0] is not None and v[2] is not None for v in final.values()); cost2 = {c: final[c][1] if c in final and final[c][1] is not None else lines[c] for c in moved}
broke2 = {c: final[c][2] if c in final else T[c]["проверки"]["сломалось"] for c in run} if ready else {}; built2 = [c for c in moved if c not in final or final[c][0]]
healed = {c: sorted(set(T[c]["проверки"]["какие"]) - set(again[c][1]["сравнение"]["какие сломались"])) for c in run if c in again and again[c][1].get("сравнение")}; fresh_red = {c: sorted(set(again[c][1]["сравнение"]["какие сломались"]) - set(T[c]["проверки"]["какие"])) for c in healed}
shaky = {c: T[c]["проверки"]["то так, то эдак"] for c in run if T[c]["проверки"]["то так, то эдак"]}      # эти проверки на общем слое один раз прошли, другой нет
sure, plain, unknown, by_fix = [], [], [], []
for c in run:
    asked = {k: v for part in ("cause", "cause2") for k, v in get(OUT / f"onion09_{part}_{slug(c)}/cause.json", {}).get("причины", {}).items() if isinstance(v, dict)}; before = asked.get("как есть", {})      # cause2 — возвраты из DEVIATIONS.md, п. 8
    for test in T[c]["проверки"]["какие"]:
        kind, undo = causes["проверки"].get(c, {}).get(test.split(" ", 1)[1], [None, None]); back = asked.get(undo, {}) if undo else {}; back = back if isinstance(back, dict) else {}
        if kind and test in healed.get(c, []): by_fix.append(test)
        (sure if undo and before.get(test) is False and back.get(test) is True or kind and test in healed.get(c, []) else plain if kind else unknown).append((c, test, kind))
his = {c: get(OUT / f"onion09_theirs_{c}/theirs.json", {}).get("у издателя", {}).get("проверки", {}) for c in ("effectcraft", "filmcraft", "materialcraft")}
line = {}
for f in sorted(OUT.glob("onion09_when_*/when.json")): line.update(json.loads(f.read_text() or "{}").get("промежутки", {}))
same_place = [q for v in theirs.values() if v.get("ревизия библиотеки у снимка") != v.get("ревизия библиотеки сейчас") for q in v["места"] if q["у издателя"] != "не правил"]; apart = sum(len(v) for v in read_by_eye["расходится"].values()); twin = len(same_place) - apart
hopes = [("первая шестёрка встанет вся", 0.75, all(c in strict for c in FIRST)), ("у пяти и больше из шести — не больше 50 строк", 0.7, sum(lines[c] <= 50 for c in FIRST) >= 5), ("ошибок за все круги у первой шестёрки больше 14", 0.6, sum(T[c]["ошибок всего"] for c in FIRST) > 14),
         ("на одной ревизии встанет не меньше 15 клонов из 20", 0.75, stand >= 15), ("встанут все 20", 0.25, stand == 20), ("медиана цены — не больше 50 строк", 0.6, r["медиана строк"] <= 50),
         ("у половины и больше переведённых не сломается ни одной проверки", 0.5, None if wait else len(clean) * 2 >= len(run)), ("проверки заметят меньше половины неверных правок первой шестёрки", 0.65, None if any(c not in seen for c in FIRST if c not in ("texturecraft", "lightcraft")) else sum(seen[c] for c in FIRST if c in seen) * 2 < len([c for c in FIRST if c in seen])),
         ("моя правка совпадёт с правкой издателя по смыслу хотя бы в половине случаев", 0.7, twin * 2 >= len(same_place))]
group = {}
for c, test, kind in sure: undo = test not in by_fix and causes["проверки"][c][test.split(" ", 1)[1]][1]; group.setdefault(undo, []).append(c)
undone = "\n".join(f"| {causes['возвраты'].get(u, 'вылечило моё исправление')} | {len(v)} | {names(sorted(set(v)))} |" for u, v in sorted(group.items(), key=lambda x: -len(x[1])))
spots = "\n".join(f"| {f['номер']} | {names(f['клоны'])} | {f['что']} ({f['где видно']}) | {'да' if f['моя правка на этом месте'] else 'нет'} | {f.get('у издателя', '—')} | {f['решение']} |" for f in found)
came_why = " " + causes["покраснели после исправлений"] if causes.get("покраснели после исправлений") else ""; dead = sum(1 for v in seen.values() if not v); word = lambda q: sum(1 for x in same_place if x["у издателя"] == q); few = lambda n, one, two, many: one if n % 10 == 1 and n % 100 != 11 else two if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many
dearest = max(moved, key=lambda c: lines[c]); sum2 = sum(cost2.values()); more = [c for c in broke2 if broke2[c] != T[c]["проверки"]["сломалось"]] if ready else []
gone, came = [(c, t) for c in healed for t in healed[c]], [(c, t) for c in fresh_red for t in fresh_red[c]]; bare = lambda t: t.split("::")[-1]
why2 = "".join([f" Позеленели: {names(f'`{bare(t)}` ({c})' for c, t in gone)}." if gone else "", f" {'Покраснела' if len(came) == 1 else 'Покраснели'}: {names(f'`{bare(t)}` ({c})' for c, t in came)}." if came else "", came_why if came else ""])
fixes = "ждёт прогонов" if not ready else f"""Исправленные клоны собраны и проверены заново. Компилятор принимает {len(built2)} из {len(moved)}. Строк в правках стало {sum2} вместо {sum(lines[c] for c in moved)}, медиана — {m(median(cost2.values()))}. Своих проверок сломано {sum(broke2.values())} вместо {broke}""" + (": " + ", ".join(f"у {c} {broke2[c]} вместо {T[c]['проверки']['сломалось']}" for c in more) if more else ", те же") + "." + why2
passes = {c: [t.split(" ", 1)[1] for t, ok in v.items() if ok] for c, v in his.items()}; fails = {c: [t.split(" ", 1)[1] for t, ok in v.items() if not ok] for c, v in his.items()}
# Причины поломок по видам; что из них заметит человек — суждение моё, а не измерение
felt = ("клавиатура", "файлы", "другое событие", "ошибка слоя", "новый вид"); every60 = [(*x, how) for how, part in (("опыт", sure), ("чтение", plain), ("нет", unknown)) for x in part]; by = {}
for c, test, kind, how in every60: by.setdefault(kind, []).append((c, how))
def reason(kinds): return "\n".join(f"| {causes['виды'][n]} | {len(by[n])} | {sum(h == 'опыт' for _, h in by[n])} | {names(sorted({c for c, _ in by[n]}))} |" for n in sorted((x for x in kinds if x in by), key=lambda n: -len(by[n])))
people, others = sum(len(by.get(n, [])) for n in felt), sum(len(v) for n, v in by.items() if n and n not in felt); table_people, table_others = reason(felt), reason([n for n in by if n and n not in felt])
# Издатель: цена его переезда той же линейкой; исправленные проверки под судом (DEVIATIONS.md, п. 9)
cost_his = get(HERE.parent / "results/publisher_price.json", {}); spent = {c: {k: x["добавлено"] + x["убрано"] for k, x in v["цена"].items()} for c, v in cost_his.items()}; whole = {c: sum(v.values()) for c, v in spent.items()}
red = {"filmcraft": ["a_dragged_guide_takes_the_guide_colour_in_every_look", "paused_meters_repaint_without_input_and_settle_after_release"], "soundcraft": ["a_theme_file_with_the_accents_earlier_names_still_imports", "craft_ui_accent_ink_reads_as_it_did_in_the_suite_theme"]}
court = {c: next((x["судья"].get("покраснели и во второй раз") for x in (get(OUT / f"onion09_judge_fixed_{c}/judgefixed.json", {}), again[c][1]) if x.get("судья")), None) for c in red}; caught = {c: [t for t in v if any(x.endswith(t) for x in court[c])] for c, v in red.items() if court[c] is not None}
cured = [f for f in found if f["решение"] == "исправлено"]; partly = [f for f in found if f["решение"].startswith("исправлено частично")]; third = review["третий читатель"]; in_log = [f for f in found if f.get("в журнале библиотеки")]; tests_saw = [f for f in found if f.get("заметили проверки")]; second = review["второй читатель"]; second_cured = [f for f in second if f["решение"].startswith("исправлено")]; moves = get(HERE.parent / "results/publisher_moves.json", [])
spots2 = "\n".join(f"| {f['клон']} | {f['что']} | {f['решение']} |" for f in second); w_code = sum(size[c] for c in moved); his_same = [f for f in found if "так же, как у меня" in f.get("у издателя", "") or "оставил" in f.get("у издателя", "")]; his_other = [f for f in found if f.get("у издателя", "—") != "—" and f not in his_same]
rows2 = "\n".join(f"| {c} | {born(c)} | {' → '.join(map(str, T[c]['ошибок по кругам']))} | {T[c]['строк'] - T[c]['из них в проверках']} / {T[c]['из них в проверках']} / {T[c]['строк в зависимостях']} | {T[c]['файлов']} | {checks(c)} | {noticed(c)} | {f'{cost2[c]}, {broke2[c]}' if ready and c in final else '—' if ready else 'ждёт'} |" for c in T)
trial = "ждёт прогонов" if len(caught) < 2 else f"да, на поддельной ошибке оба раза покраснели все {sum(map(len, red.values()))}." if all(len(caught[c]) == len(red[c]) for c in red) else f"на поддельной ошибке покраснели {sum(map(len, caught.values()))} из {sum(map(len, red.values()))}" + (", не покраснели: " + names(t for c in red for t in red[c] if t not in caught[c]) + ".")
part_of = {}
for c in T: part_of.setdefault(T[c].get("проверки", {}).get("доля"), []).append(c)
word_part = {"1/2": "половина", "1/3": "треть", "1/4": "четверть", "1/5": "пятая часть"}; partial = [c for q, v in part_of.items() if q in word_part for c in v]
parts = ", ".join(f"у {names(v[:-1]) + ' и ' + v[-1] if len(v) > 1 else v[0]} {word_part[q]}" for q, v in sorted(part_of.items(), key=lambda x: str(x[0])) if q in word_part)
# Что третий читатель попросил сказать вслух: сколько всего уцелело, оценка на все проверки, работа сценария, счёт со слиянием, смена линейки ошибок, места, которых издатель не правил
raw = {c: json.loads((OUT / f"onion09_tests_{slug(c)}/tests.json").read_text()) for c in T}; alive = ran - broke - sum(T[c]["проверки"]["исчезло"] for c in run) - sum(shaky.values())
every_test = sum(d["своя"]["всего проверок"] for d in raw.values()); scaled = sum(T[c]["проверки"]["сломалось"] * int(T[c]["проверки"]["доля"].split("/")[1]) for c in run)
swapped, lifted = sum(len(d["общая"]["подмен добавлено"]) for d in raw.values()), sum(d["общая"]["поднялось"] for d in raw.values()); too_many = re.search(r"Starting (\d+) tests", json.dumps(raw["lightcraft"]["судья"]))[1]
with_merge = {c: lines[c] + merged.get(c, 0) for c in moved}; over = [c for c in strict if with_merge[c] > 300]; stand2, median2 = stand - len(over), median(with_merge.values())
in_tests = sum(json.loads(f.read_text())["ошибок только в проверках"] for c in FIRST for f in (OUT / f"onion09_{slug(c)}").glob("move*.json"))
untouched = sum(1 for v in theirs.values() if v.get("ревизия библиотеки у снимка") != v.get("ревизия библиотеки сейчас") for q in v["места"] if q["у издателя"] == "не правил"); rewrote = json.loads((HERE.parent / "results/publisher_tests.json").read_text())
base = re.search(r"сломалось (\d+) проверки из ([\d ]+) \(([\d,]+) %\)", (HERE.parent / "PLAN.md").read_text()); clock = json.loads((HERE.parent / "results/times.json").read_text()); hm = lambda s: int(s[11:13]) * 60 + int(s[14:16])
began, ended = (clock[x][1] for x in ("план отправлен", "последняя правка по плану")); told = causes["не разобраны"]; steady = [t for f in OUT.glob("onion09_cause*_*/cause.json") for t, ok in (json.loads(f.read_text()).get("причины", {}).get("как есть") or {}).items() if ok is True]
dark = "\n".join(f"| {c} | `{bare(test)}` | {told[c][test.split(' ', 1)[1]][0]} | {told[c][test.split(' ', 1)[1]][1]} |" for c, test, _ in unknown); far = sum(ok is False for f in OUT.glob("onion09_cause2_filmcraft/cause.json") for name, ok in json.loads(f.read_text())["причины"]["как есть"].items() if any(name.endswith(x) for x in causes["из другой половины"]["filmcraft"]))
seen_t = len([u for u in group if u]) + len(tests_saw); both = len(tests_saw); union = seen_t + len(found) - both; chapman = (seen_t + 1) * (len(found) + 1) / (both + 1) - 1  # оценка Чепмена по двум отловам
upper = chapman + 1.96 * ((seen_t + 1) * (len(found) + 1) * (seen_t - both) * (len(found) - both) / ((both + 1) ** 2 * (both + 2))) ** 0.5
surely = sum(told[c][test.split(" ", 1)[1]][1] == "да" for c, test, _ in unknown)
spots3 = "\n".join(f"| {f['клон']} | {f['что']} | {f['решение']} |" for f in third)
text = f"""# ONION-09. Цена переезда на один внутренний слой: отчёт

**Слова автора, 28.12.2026:** «Начать в понедельник» — ответ на вопрос, править ли код остальных клонов, чтобы они встали на общий слой.
План — `PLAN.md`, отправлен до правок (коммит {clock["план отправлен"][0]}). Что решено позже — `DEVIATIONS.md`; знак † стоит у того, что добавлено после взгляда на данные. Вердикта нет, в реестр утверждений ничего не вносится. Файл собирает `run/report.py`: числа — из `gha_out/onion09_*` и из файлов опыта.

## 1. Итог

**Сначала мои ошибки.**
- В filmcraft я переписал одну проверку так, что покраснеть она уже не могла, и этим скрыл потерю: направляющая, пока её тянут, стала серой вместо синей. План это запрещал. Заметил я это только по правке издателя.
- Ещё {len(found) - 1} мест, где программы стали вести себя иначе, нашёл независимый проверяющий, а не я. В моих исправлениях второй нашёл ещё {len(second)} недочётов, третий — ещё {len(third)}.
- Журнал изменений библиотеки я до правок не прочёл. {len(in_log)} из этих {len(found)} мест в нём описаны, вместе со способом оставить прежнее.

**Ответ.**
1. **Один слой на всех возможен, если программы править.** Компилятор принимает на одной ревизии библиотеки все {r["стоят всего"]} клонов, каждый по отдельности. По строгому чтению плана — {stand}: в {' и '.join(broken_rule)} я ослабил проверки. Порог был 15. Условие провала {'сработало' if r['провал'] else 'не сработало'}.
2. **Собрать — дёшево.** Медиана — {m(r["медиана строк"], 0)} строк на клон, всего {sum(lines[c] for c in moved)} на {m(w_code / 1e6)} млн своих; вместе с исправлениями из §6 † — {m(median(cost2.values()))} и {sum2}. По правилу плана это «мелкая». Но это цена сборки, а не прежнего поведения: сломанных проверок я не чинил.
3. **Сохранить программу прежней — вот где трудно: ни один судья в одиночку всего не видит.** Сломалось {broke} проверок из {k(ran)} ({share(broke, ran)} %), ни у кого не больше 1 %, но и без поломок не остался никто. В ONION-07, где код не правился, было {base[3]} %. Из {len(seen)} заведомо неверных правок проверки заметили {len(seen) - dead}. По правилу плана при таком судье можно сказать только «{k(alive)} {few(alive, 'проверка уцелела', 'проверки уцелели', 'проверок уцелело')}», а не «программы работают как прежде». Проверяющий, который читал код на местах правок, нашёл {len(found)} перемен в поведении †; проверки заметили из них {len(tests_saw)}. Зато самые большие потери (п. 4) нашли проверки, а не чтение. В {len(quiet)} местах из {len(found)} я не менял ни строки: под старым именем библиотека стала делать другое.
4. **Среди сломанного есть настоящие потери †.** На общем слое, пока это не починить: Enter на галочке жмёт главную кнопку окна, а не галочку ({', '.join(sorted({c for c, _ in by['клавиатура']}))}); окно плагинов soundcraft, открывшись, забирает клавиатуру себе; файл, брошенный в окно materialcraft или texturecraft, до программы не доходит; щелчок от программы для незрячих не действует в fontcraft и в части панелей filmcraft.
5. **Издатель прошёл той же дорогой.** Там, где он сам перевёл клон и правил то же место, моя правка совпала с его по смыслу в {twin} местах из {len(same_place)}. Все {sum(len(v) for v in passes.values())} проверок, сломанных у меня в трёх его клонах, на его версии проходят, но в {len(rewrote["поправил проверку"])} из них он поправил саму проверку.

## 2. Как делал

- Двенадцать клонов, которые в ONION-07 на свежей ревизии `2490dbda` без правок не собрались. Код правил я, библиотеку не трогал. Каждый клон собирался отдельно; вместе их ещё никто не собирал.
- Часть работы сделал сценарий, и в цену она не входит: он сменил номера ревизий, добавил {swapped} подмен чужих пакетов и поднял {lifted} их версий. План это разрешал.
- Судьи: компилятор (все пакеты, проверки и примеры клона) и собственные проверки клона, по два раза на его ревизии и на общей. У больших клонов — постоянная доля проверок, выбранная по имени: {parts}.
- Судья под сомнением: на том же месте делал заведомо неверную правку и смотрел, покраснеет ли хоть одна проверка. Измерено у {len(seen)} клонов. У texturecraft моей правки в коде нет, а у lightcraft от правленого куска зависят {k(int(too_many))} проверок, на них не хватило времени. Одну из {len(seen)}, у craft-anything, на Linux заметить почти нельзя: она касается Windows. Без неё — {len(seen) - dead} из {len(seen) - 1}.
- Смысл всех правок прочёл независимый проверяющий †. Он нашёл {len(found)} мест, которых не видно сборке: {len(cured)} я исправил, {len(partly)} — частично. Исправления прочёл второй: ещё {len(second)} недочётов, {len(second_cured)} исправлено вторым кругом. Второй круг и черновик этого отчёта прочёл третий: 15 замечаний, разбор — `review/report-check.md`. Числа по плану считаются по первым правкам, числа после исправлений стоят рядом.

## 3. Клоны

| клон | его ревизия от | ошибок по кругам | строк: код / проверки / зависимости | файлов | сломалось своих проверок | неверную правку заметили | † после исправлений: строк, сломалось |
|---|---|---|---|---|---|---|---|
{rows2}

- Первый список ошибок занижает работу: он назвал {first}, а за все круги их вышло {every}. За первой ошибкой стоит следующая. Из прибавки {in_tests} — смена линейки: у первых шести клонов первый список взят из ONION-07, где ошибки в проверках не считались.
- У craft-anything моих строк нет: сценарий подтянул его собственную копию чужого куска до ревизии слоя, это {k(merged["craft-anything"])} строк слияния. План ограничивал правку 300 строками. По моему счёту клон переведён, вместе со слиянием — нет: тогда строго стоят {stand2}, а медиана — {m(median2)}. Пороги плана пройдены в обоих счётах.
- effectcraft стоит только рядом с моим исправленным filmcraft: восемь пакетов он берёт из него.
- {fixes}
- Исправленный filmcraft собрался не с первого раза: одна ошибка в проверке, которую я писал заново.
- Умеют ли исправленные проверки краснеть †: {trial}

## 4. Что меняла библиотека †

| что изменилось | мест | строк | клоны |
|---|---|---|---|
{what}

Правок {total[0]}, а видов у них {len(kinds)}: по словам в правке их разложил `run/kinds.py`. На первые три вида приходится {top}. Это одна и та же работа, повторённая в разных программах. Сюда входят только места, которые пришлось править; о том, что сменилось молча, — §5 и §6.

## 5. Что сломалось и почему †

Причину считаю проверенной опытом, если проверка снова стала зелёной: от возврата одной перемены в библиотеке ({len(sure) - len(by_fix)}) или от моего исправления из §6 ({len(by_fix)}). Так подтверждено {len(sure)} из {broke}; ещё {len(plain)} названы по ответу проверки или по правке издателя, {len(unknown)} не разобраны. У {len(line)} проверок texturecraft, где пропадают брошенные файлы, ту же причину дал и второй способ — поиск ревизии, на которой они сломались: перемена попала в найденный промежуток, 22.12.

**Заметит человек** — {people} (делить на «заметит» и «не заметит» — моё суждение):

| почему | проверок | из них опытом | клоны |
|---|---|---|---|
{table_people}

**Видит только проверка или агент** — {others}:

| почему | проверок | из них опытом | клоны |
|---|---|---|---|
{table_others}

**Причина не найдена** — {len(unknown)}. Что теряется, видно по самим проверкам; человек наверняка заметит ещё {surely}:

| клон | проверка | что не так | заметит человек |
|---|---|---|---|
{dark}

- Чинить эти {broke} я не стал: иначе «сколько сломалось» зависело бы от того, сколько раз я подгонял правку.
- У {len(partial)} клонов запускалась только доля проверок. Если умножить на доли, на все {k(every_test)} вышло бы около {scaled} сломанных (оценка).
- «Уцелела» не всегда значит «проверяет». В {len(weak[3]["клоны"])} клонах половина проверки «без согласия человека никто не слушает» стала пустой: связь поднимается теперь в фоне, и сразу её нет в любом случае. Править такие проверки план запрещал.
- Есть и шаткие: {sum(shaky.values())} проверка на общем слое раз прошла, раз нет, и в «сломалось» не вошла; {len(steady)} из {broke} сломанных при повторе прошла (`{bare(steady[0]) if steady else ''}`, gridcraft).

## 6. Что нашло чтение кода †

После моих правок компилятор не видит ни одного из этих мест. Запущенные проверки заметили {len(tests_saw)}: {' и '.join('№ ' + str(f['номер']) for f in tests_saw)} (§5). № 5 они заметили бы тоже, если бы я не переписал проверку.

| № | клоны | что стало иначе | я менял это место | у издателя сейчас | решение |
|---|---|---|---|---|---|
{spots}

**Исправления прочёл второй проверяющий.** Он назвал ещё {len(second)} мест; я сверил каждое с кодом, все верны.

| клон | что не так с моим исправлением | решение |
|---|---|---|
{spots2}

Три проверки из первой строки в запущенную треть не попали (доля выбирается по имени, я посчитал её заново), поэтому среди сломанных их нет. По коду они должны покраснеть.

**Второй круг прочёл третий проверяющий:**

| клон | что не так | решение |
|---|---|---|
{spots3}

Чтение глазами за один круг не сходится: {len(found)} мест в правках, {len(second)} в исправлениях, ещё {len(third)} во втором круге. Сказать «найдены все» я не могу.

**Сколько перемен не нашёл никто †.** Проверки и чтение видят почти разное. Проверки нашли {seen_t} разных перемен, подтверждённых опытом, чтение — {len(found)}, совпали {len(tests_saw)}, вместе {union}. По такому совпадению оценивают, сколько всего рыбы в пруду, если её ловили дважды: вышло бы около {m(chapman, 0)}, с разбросом от уже найденных {union} до {m(upper, 0)}. Верить тут можно только порядку: совпадений мало, а два взгляда не независимы — чтение смотрело на места моих правок, проверки запускались долей. В какую сторону это сдвигает число, я не проверял.

## 7. Как те же места поправил издатель

За эти дни он сам перевёл filmcraft, effectcraft и materialcraft на ещё более новую ревизию.

- **Правки.** Из {len(same_place)} мест, которые правили мы оба, {word("дословно")} совпали дословно, ещё {twin - word("дословно")} — по смыслу (сверял один я), {apart} разошлись. Ещё {untouched} моих места он не правил вовсе; существенно одно: в effectcraft он сменил номер ревизии соседа, а я взял соседа из папки.
- **Цена †.** Переезд filmcraft занял у него {whole.get("filmcraft")} строк против моих {lines["filmcraft"]}: он сохранял и то, что я потерял, писал новые проверки и заодно принял новую общую страницу вида. У materialcraft первый коммит переезда — {whole.get("materialcraft")} строк против моих {lines["materialcraft"]}.
- **Поведение †.** Отдельный его коммит так и называется: «Keep FilmCraft's behavior on the newer Craft Libs revision» (`42cb557d`, 27.12). Но в {len(his_same)} из {len(his_same) + len(his_other)} мест таблицы §6 поведение у него сейчас такое, какое было у меня до исправлений. Намеренно ли, не знаю. Из другой половины проверок filmcraft он поправил ещё три; я запустил их отдельно, и {'все три' if far == 3 else far} сломаны и у меня: опорная точка Corner Pin, фокус окна корзины и снова имя фейдера. В счёт {broke} они не входят.
- **Проверки †.** В {len(rewrote["поправил проверку"])} из {sum(len(v) for v in passes.values())} он поправил саму проверку: четырём велел поднимать связь с агентами сразу, двум дал новое имя фейдера, в одной принял новое поведение. Значит, часть «сломалось» — это проверки, которым пора измениться, а не потери. Список — `results/publisher_tests.json`.
- **Он уже делает то, что вы назвали «переварить» †.** {"; ".join(f"{q['клон']}: коммит «{q['заголовок']}» ({q['дата'][8:]}.{q['дата'][5:7]}) убрал {k(q['убрано'])} строк своей программы и добавил {k(q['добавлено'])}" for q in moves)}. По заголовкам, этот код берётся теперь из библиотеки.

## 8. Мои ожидания

| ожидание | вероятность | вышло |
|---|---|---|
""" + "\n".join(f"| {a} | {str(p).replace('.', ',')} | {yes(x)} |" for a, p, x in hopes) + f"""

## 9. Что это значит для замысла [вывод]

1. **Один слой на все программы — вопрос работы, а не возможности.** Правки всех двенадцати программ заняли у меня {hm(ended) - hm(began)} минуты (от плана в {began[11:16]} до последней в {ended[11:16]} UTC, по времени коммитов). Проверки и два круга исправлений — остаток дня.
2. **«Собралось и проверки зелёные» — ещё не «переварено».** Слой меняет поведение молча. Проверки и чтение видят почти разное (§6), а в исправлениях снова нашлись ошибки. Нужен судья, который сравнивает саму программу до и после: что она показывает и что делает.
3. **К четырём правилам слоёв просится пятое: перемена слоя несёт с собой рецепт** — что стало иначе и как оставить прежнее, а лучше готовую правку. Издатель это уже делает, но не всегда. В журнале его библиотеки описаны {len(in_log)} места из {len(found)} и самая частая причина поломок, связь в фоне. Enter, брошенные файлы и щелчок для незрячих я там по словам не нашёл. Рецепт пишется один раз, а нужен каждой программе; и читать его надо до правок, чего я не сделал.

**Кто раньше.** Что собственные проверки видят не все поломки, пришедшие с библиотекой, известно: у 262 программ на Java они ловили в среднем 47 % подсаженных ошибок ([Hejderup и Gousios](https://arxiv.org/abs/2109.11921), полный текст). Рецепт вместе с библиотекой — тоже мысль не новая: так советует [OpenRewrite](https://docs.openrewrite.org/authoring-recipes/automate-breaking-changes) (выдержка в поиске). Оценивать ненайденное по совпадениям двух проверяющих придумано давно ([Briand и соавторы, 2000](https://pure.ul.ie/en/publications/a-comprehensive-evaluation-of-capture-recapture-models-for-estima/), выдержка). Остальное — `docs/PRIORITY.md`, блок 2026-12-28.

## 10. Границы

- Только Linux. `cargo check` проверяет типы, но программу не собирает; окон и видеокарты я не видел. Проверки из документации не запускались.
- Молчаливые перемены искали только в этих двенадцати клонах. Восемь, которые стоят без правок, никто так не читал, а библиотека под ними сменилась та же.
- Проверяющие читали код и ничего не запускали; их находки я сверил с кодом, но на экране не видел.
- Все клоны от одного издателя, и снимки, а не сегодняшние версии. На программы разных издателей это не переносится.

## 11. Что дальше

**ONION-10, бесплатно.** Теперь можно проверить саму идею выгоды: собрать несколько клонов вместе, из одного общего слоя, и сравнить место на диске и в памяти с теми же клонами по отдельности. Это первая настоящая «химера»: один файл, внутри несколько программ, а общий код в нём один раз. Судить есть чем: у 11 из 12 клонов есть версия для командной строки, и одни и те же команды должны дать одни и те же файлы. Рекомендую начать с этого. Судья «до и после» — следующим шагом.
"""
if __name__ == "__main__" and "--numbers" in sys.argv:
    print("строго", stand, "собралось", r["стоят всего"], "| медиана", r["медиана строк"], "по строгим", median(lines[c] for c in strict), "после", median(cost2.values()), "сумма", sum(lines[c] for c in moved), "после", sum(cost2.values()))
    print("сломалось", broke, "из", ran, share(broke, ran), "| подтверждено", len(sure), "видно из ответа", len(plain), "не разобрано", len(unknown), "| с издателем одинаково", twin, "из", len(same_place)); [print(yes(b), h, q) for h, q, b in hopes]
    print("после исправлений", final); print("ждут", wait, [c for c, v in his.items() if not v], "деление пополам", len(line)); print({c: sum(1 for x in unknown if x[0] == c) for c in run})
elif __name__ == "__main__":
    f = HERE.parent / "REPORT.md"
    if "--check" in sys.argv: assert f.read_text() == text, "отчёт расходится с данными"; print("отчёт совпадает с данными")
    else: f.write_text(text); (HERE.parent / "summary.json").write_text(json.dumps({**{k: v for k, v in r.items()}, "строго стоят всего": stand, "после исправлений †": final, "причины †": {str(n): len(v) for n, v in by.items()}, "подтверждено опытом †": len(sure)}, ensure_ascii=False, indent=1) + "\n"); print("строк", len(text.splitlines()), "ждут", wait, "исправления", "готовы" if ready else "ждут")
