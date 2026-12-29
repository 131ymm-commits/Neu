"""ONION-13: видит ли цепочка на игрушечных программах то, что в них заложено. python3 -B toycheck.py toy.json — печатает каждую проверку; код 1, если хоть одна не сошлась."""
import json, sys
from statistics import median
d = json.load(open(sys.argv[1])); bad = []; KINDS = ["обычный диск", "телефон", "тесный", "DwarFS"]; MB = 1 << 20
def check(what, fine, *seen):
    print("сошлось" if fine else "НЕ СОШЛОСЬ", "·", what, "·", *seen); bad.extend([] if fine else [what])
rows = {}
for turn, g, k, n, *r in d["запуски"]: rows.setdefault((g, k, n), []).append(r)
col = lambda g, k, n, i: [r[i] for r in rows[g, k, n]]                # 0 ответ, 1 инструменты, 2 МБ, 3 и 4 повторы, 5 МБ при повторах, 6–8 то же с подачей
for k in KINDS:
    for g in "РХ":
        cold, warm = col(g, k, "walker", 2), col(g, k, "walker", 5); check(f"{g}, {k}: первый запуск прочёл с диска свои 60 МБ, повторный — почти ничего", min(cold) >= 62 and max(warm) < 2, cold, warm)
        still = col(g, k, "quiet", 2); check(f"{g}, {k}: программа, которая читает одну страницу, лишнего не прочла", max(still) < (3 * 16.8 if k == "DwarFS" else 8), still)          # DwarFS читает блоками по 16 МиБ, «тесный» — кусками по 1 МиБ
        nap = median(col(g, k, "sleeper", 3)) - median(col(g, k, "quiet", 3)); check(f"{g}, {k}: задержка 0,2 с нашлась", 0.19 < nap < 0.26, round(nap, 3))
        fed = d["запись"][f"{g}, {k}, walker"]; check(f"{g}, {k}: до первого запуска файла в памяти нет, после — все прочитанные страницы", fed["до запуска в памяти, страниц"] == 0 and fed["после, страниц"] >= 15360, fed)
        with_feed = col(g, k, "walker", 8); check(f"{g}, {k}: с подачей читается столько же", min(with_feed) >= 62, with_feed)
    late = median(col("В", k, "win2", 0)) - median(col("В", k, "win1", 0)); check(f"В, {k}: окно, которое ждёт 0,3 с, открылось позже на столько же", 0.25 < late < 0.4, round(late, 3))
    check(f"В, {k}: замечено большое окно, а не служебное", d["запись"][f"В, {k}, win1"].get("окно") == ["640", "480"], d["запись"][f"В, {k}, win1"].get("окно"))
    got = d["подача"][k]; check(f"{k}: подача сама приносит записанные страницы", got["просили"] >= 15360 and got["пришло"] >= 0.95 * got["просили"], got)
check("молчащая программа замечена и дальше не спрошена", d["не ответили ни разу, дальше не спрашивали"] == ["Р, mute", "Х, mute"] and not any(n == "mute" for _, _, n in rows), d["не ответили ни разу, дальше не спрашивали"])
check("файлы из каждого образа те же", all(d["файлы те же"].values()) and len(d["файлы те же"]) == 12, len(d["файлы те же"]))
check("содержимое каждого образа то же, что положили", not d["испорчено, не считаю"], d["испорчено, не считаю"])
hurt = d["сборщики на случайных папках"]["испорчено папок"]; old = {k: n for k, n in hurt.items() if k.startswith("прежний")}; print("случайные папки:", d["сборщики на случайных папках"])
check("на случайных папках наши настройки не портят ничего", len(hurt) - len(old) == 9 and not any(n for k, n in hurt.items() if k not in old))
check("прежние две настройки эта же проверка ловит", len(old) == 2 and all(old.values()), old)
w = d["окно упреждения, КБ: само и наше"]; check("окно упреждения у всех одно, 128 КБ", len(w) == 7 and all(v[1] == 128 for v in w.values()), w, "диск, МБ/с:", d["диск отдаёт подряд, МБ/с"])
check("все устройства читают мимо кеша раннера", all(line.split()[-1] == "1" for line in d["мимо кеша"].splitlines()), d["мимо кеша"].split())
for m in d["память"]:
    name, each, own = f"{m['группа']}, {m['вид']}", m["по программам, КБ"], m["служебный процесс, КБ"]; both = (m["доли, КБ"] + own) / 1024, m["убыло свободной, КБ"] / 1024
    check(f"{name}: 100 МБ памяти нашлись у того, кто их занял", 99 <= (each["eater"] - each["quiet"]) / 1024 <= 108, round((each["eater"] - each["quiet"]) / 1024, 1))
    check(f"{name}: оба способа счёта видят 160 МБ и расходятся меньше чем на 15", min(both) >= 150 and abs(both[0] - both[1]) < 15, [round(x) for x in both], "служебный", round(own / 1024))
    check(f"{name}: не ответила только молчащая", [p.rsplit("/", 1)[1] for p in m["не ответили"]] == ["mute"], m["не ответили"])
for k in [k for k in d["поодиночке"] if k.startswith("Р, ")]:
    kind = k[3:]; saved = (sum(d["поодиночке"][k].values()) - d["вместе"][k][0]) / MB; print(f"сложено повторов, МиБ: {kind}: {saved:.2f}; образ {d['вместе'][k][0] / MB:.1f}, химера {d['вместе']['Х, ' + kind][0] / MB:.1f}")
    if kind in ("телефон", "телефон, кусок 4 КиБ"): check(f"{kind}: одинаковый кусок не сложен — эта настройка повторов не ищет", saved < 1, round(saved, 2))
    if kind in ("DwarFS, ищет повторы везде", "тесный, ищет повторы"): check(f"{kind}: одинаковый кусок лежит один раз", saved > 8, round(saved, 2))
print("не сошлось:", len(bad), *bad, sep="\n  "); sys.exit(bool(bad))
