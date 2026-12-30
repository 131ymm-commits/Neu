"""УИА-01: ожидания из PLAN.md, §8 — сбылись или нет. Написано до основных данных: исход решает код, а не толкование после них.
python3 -B expected.py ОТВЕТ_analyse.json — печатает таблицу и ошибку Брайера; тексты и вероятности берутся из самого плана."""
import json, re, sys
from pathlib import Path
from statistics import median
import verdict as V
PLAN, N = Path(__file__).resolve().parents[1] / "PLAN.md", 20

def plan():
    """№ → (текст, вероятность) из таблицы §8."""
    part = PLAN.read_text().split("## 8.")[1].split("## 9.")[0]; found = {int(m[1]): (m[2].strip(), float(m[3].replace(",", "."))) for m in re.finditer(r"^\| (\d+) \| (.+?) \| (0,\d+) \|$", part, re.M)}
    assert sorted(found) == list(range(1, N + 1)), sorted(found); return found
def outcomes(out):
    """№ → (что вышло, сбылось ли). out — ответ analyse.py. Где план говорит «на раннерах» без числа — на всех трёх; «хуже» и «лучше» — слова обязательного списка."""
    mb, state, how, sets, live, against = lambda x: round(x / 1e6, 1), out["состояния"], lambda k: out["запуск"][f"знакомая, {k}"]["по правилу"], out["наборы"], out["жизнь"], out["против"]
    arms = lambda k: [how(k), how(k + V.RECORD)]; less = lambda s: state[s]["меньше его на"]; fresh = max(out["место, байт"]["УИА, новая"]); w, text = (sets["место, байт"][x] for x in ("weights", "text")); own = lambda table, k, pick: median(pick(x) for x in sets[table]["programs"][k])
    flow, page = [own("подряд, МБ/с", k, lambda x: x) for k in (V.UIA, "DwarFS")], [own("вразброс, мс: середина и девять из десяти", k, lambda x: x[0]) for k in (V.UIA, "DwarFS")]; night = {r[0]: r[2] for r in live["место по суткам"]}[90]; theirs = min(out["место, байт"]["DwarFS"]); wait = live["ждали всего, с"]
    return {1: (out["решение"], out["решение"] == "среда даёт больше готового"),
            2: (less("знакомая"), less("знакомая") is not None and less("знакомая") >= 0.05), 3: (less("остывшая"), less("остывшая") is not None and less("остывшая") >= 0.12),
            4: (mb(fresh), 335e6 <= fresh <= 375e6),
            5: (arms("DwarFS"), set(arms("DwarFS")) == {V.LATE}), 6: (state["знакомая"]["лучший годный"], state["знакомая"]["лучший годный"] == "DwarFS, brotli, 1 МиБ"), 7: (arms("DwarFS, LZMA, 512 КиБ"), V.FAST not in arms("DwarFS, LZMA, 512 КиБ")),
            8: (against["DwarFS"]["первый запуск новой программы"][0], against["DwarFS"]["первый запуск новой программы"][0] == "хуже"), 9: (against["DwarFS"]["новое дело знакомой программы"][0], against["DwarFS"]["новое дело знакомой программы"][0] == "хуже"),
            10: (against["DwarFS"]["память, первый способ"][0], against["DwarFS"]["память, первый способ"][0] == "лучше"), 11: (against[V.PLAIN]["память, первый способ"][0], against[V.PLAIN]["память, первый способ"][0] == "хуже"),
            12: ([mb(text[V.UIA]), mb(text["DwarFS"])], text[V.UIA] > text["DwarFS"]), 13: ([mb(w[V.UIA]), mb(w["DwarFS"])], w[V.UIA] <= 0.9 * w["DwarFS"]),
            14: (sets["догадки"]["вид"], sets["догадки"]["вид"] == "оставляю"), 15: (sets["догадки"]["соседи"], sets["догадки"]["соседи"] == "оставляю"),
            16: (flow, flow[0] < flow[1]), 17: (page, page[0] < page[1]),
            18: ([round(wait[k], 2) for k in (V.UIA, V.PLAIN)], wait[V.UIA] < wait[V.PLAIN]), 19: ([mb(night), mb(theirs)], night < theirs),
            20: ([f"{k}: {x}" for k, x in out["все байты на месте"].items() if x != "да"] or "всюду", out["заданий"][0] == out["заданий"][1] and set(out["все байты на месте"].values()) == {"да"})}
def main(answer):
    out = json.loads(answer.read_text()); said, got = plan(), outcomes(out); assert sorted(said) == sorted(got)
    print("| № | ожидание | вероятность | что вышло | сбылось |\n|---|---|---|---|---|"); score = 0
    for n, (text, p) in said.items(): seen, fine = got[n]; score += (p - fine) ** 2; print(f"| {n} | {text} | {str(p).replace('.', ',')} | {seen} | {'да' if fine else 'нет'} |")
    print(f"сбылось {sum(f for _, f in got.values())} из {len(got)}; ждал в среднем {sum(p for _, p in said.values()):.1f}; ошибка Брайера {score / len(got):.3f}")
if __name__ == "__main__": main(Path(sys.argv[1]))
