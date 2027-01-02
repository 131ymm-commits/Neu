"""FMM-01 р1: свод двух заходов мутантов → results.md и results.json (итог раунда).
Заход 1 (results_pass1.json): 105 мутантов; самопроверка автора fmm/test_fmm.py, проба поведения, моя самопроверка тогдашней редакции.
Заход 2 (results_pass2.json): 40 живых на моей самопроверке после захода 1, кроме четырёх эквивалентных (V03, H10, H22, P07);
моя расширенная самопроверка; поведение — по её json против исходного кода.
«Меняет поведение» в итоге: да, если да хотя бы в одном заходе или по свойствам A14 (F04, F08); иначе — довод из NOTES.
python3 merge_results.py"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
p1 = {r["id"]: r for r in json.load(open(os.path.join(HERE, "results_pass1.json")))["rows"]}
p2 = {r["id"]: r for r in json.load(open(os.path.join(HERE, "results_pass2.json")))["rows"]}

A14_KILLED = {"F04": "сторож тупика не сбрасывается: путь > 10⁷ попыток объявляется тупиком (A14)",
              "F08": "возврат и при R = BR: текущая подменяется лучшей того же ранга, путь другой (A14)"}
NOTES = {
    "V03": "эквивалентен: parse читает ровно summ['best'] строк лучшей схемы, rank = len(terms) — условие истинно всегда (находка 2)",
    "H10": "эквивалентен: при независимом префиксе сочетание, дающее зависимость, единственно — выбор опорного бита его не меняет",
    "H22": "эквивалентен по выводу: до flip схема несводима, сводимость может появиться только в затронутых группах; меняется время",
    "F10": "эквивалентен: R < BR бывает только после сведения (since = 0 в строке «if (R < before)») или в ветке плюс-перехода, где since = 0 раньше",
    "P07": "эквивалентен при s ≥ 2 (схемы пула ниже стартового ранга); при s = 1 — запись за край буфера на одно слагаемое",
    "V02": "меняет ворота ok только при неисправном способе проверки или на построенной схеме; убит подменой способа (A17)",
    "V04": "то же, что V02",
    "V14": "то же, что V02",
    "P03": "меняет поведение только при каскаде (одно сведение ведёт к следующему, ранг падает на 2 и больше); на пробах каскадов нет",
    "Y04": "безвреден: эталон отдаёт другую схему того же лучшего ранга; flip.py в опыте не работает",
    "Y05": "безвреден: i берётся равновероятно из всех слагаемых, обе упорядоченные пары достижимы и без обмена — множество соседей то же, другие только вероятности",
}

rows = []
for mid, r in p1.items():
    q = p2.get(mid)
    changed = r["changed"] or bool(q and q["changed"]) or mid in A14_KILLED
    if not r["alive_author"]: mine = "—"
    elif r["killed_mine"]: mine = "убит (заход 1)"
    elif q is not None and q["killed_mine"]: mine = "убит (заход 2)"
    else: mine = "**жив**"
    note = NOTES.get(mid) or A14_KILLED.get(mid, "")
    rows.append({"id": mid, "file": r["file"], "what": r["what"], "alive_author": r["alive_author"], "changed": changed,
                 "mine_final": mine, "note": note})

groups = [("правда: scheme.py", "scheme.py"), ("правда: verify.py", "verify.py"), ("перебор: flipcore.h", "flipcore.h"),
          ("перебор: flip.c", "flip.c"), ("перебор: pool.c", "pool.c"), ("эталон: flip.py", "flip.py")]
out = ["# FMM-01 р1 — мутанты, свод двух заходов", "",
       "Предмет — коммит 2a9c9469. Мутанты — `mutants.py` (мои, написаны до просмотра файлов автора; файлов мутантов автора нет). "
       "Раннер — `run_mutants.py`; свод — `merge_results.py`. Заход 1 — `results_pass1.*`, заход 2 — `results_pass2.*`.", "",
       "| Группа | Мутантов | Живы на fmm/test_fmm.py | из них меняют поведение | убиты моей самопроверкой | живы на ней и меняют поведение |",
       "|---|---|---|---|---|---|"]
tot = [0] * 5
for name, f in groups:
    g = [x for x in rows if x["file"] == f]; al = [x for x in g if x["alive_author"]]
    c = [x for x in al if x["changed"]]; k = [x for x in al if x["mine_final"].startswith("убит")]
    live = [x for x in al if x["mine_final"] == "**жив**" and x["changed"] and not NOTES.get(x["id"], "").startswith("эквивалентен")]
    vals = [len(g), len(al), len(c), len(k), len(live)]; tot = [a + b for a, b in zip(tot, vals)]
    out.append(f"| {name} | " + " | ".join(map(str, vals)) + " |")
out.append("| **всего** | " + " | ".join(f"**{v}**" for v in tot) + " |")
out += ["", "«Меняет поведение» здесь — на обычных входах: пробы захода 1, json моей самопроверки захода 2, свойства A14. "
        "V02, V04, V14 и P03 меняют поведение только в особых условиях (столбец «довод»); они не входят в «меняют поведение», "
        "кроме случая, когда это показал один из заходов.", "",
        "| id | файл | правка | жив у автора | меняет поведение | моя самопроверка | довод |", "|---|---|---|---|---|---|---|"]
for x in rows:
    out.append(f"| {x['id']} | {x['file']} | {x['what']} | {'да' if x['alive_author'] else 'нет'} | {'да' if x['changed'] else 'нет'} | "
               f"{x['mine_final']} | {x['note']} |")
open(os.path.join(HERE, "results.md"), "w").write("\n".join(out) + "\n")
json.dump({"rows": rows, "totals": dict(zip(["mutants", "alive_author", "alive_author_changed", "killed_mine", "alive_mine_changed"], tot)),
           "cpu_wall_s": {"pass1": json.load(open(os.path.join(HERE, "results_pass1.json")))["cpu_wall_s"],
                          "pass2": json.load(open(os.path.join(HERE, "results_pass2.json")))["cpu_wall_s"]}},
          open(os.path.join(HERE, "results.json"), "w"), ensure_ascii=False, indent=1)
print(dict(zip(["mutants", "alive_author", "alive_author_changed", "killed_mine", "alive_mine_changed"], tot)))
print("живы на моей:", [x["id"] for x in rows if x["mine_final"] == "**жив**"])
