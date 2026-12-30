"""УИА-01: ожидания из PLAN.md, §8 — сбылись или нет. Написано до основных данных: исход решает код, а не толкование после них.
python3 -B expected.py ОТВЕТ_analyse.json — печатает таблицу и ошибку Брайера; тексты и вероятности берутся из самого плана."""
import json, re, sys
from pathlib import Path
from statistics import StatisticsError, median
import verdict as V
PLAN, N = Path(__file__).resolve().parents[1] / "PLAN.md", 20

def plan():
    """№ → (текст, вероятность) из таблицы §8."""
    part = PLAN.read_text().split("## 8.")[1].split("## 9.")[0]; found = {int(m[1]): (m[2].strip(), float(m[3].replace(",", "."))) for m in re.finditer(r"^\| (\d+) \| (.+?) \| (0,\d+) \|$", part, re.M)}
    assert sorted(found) == list(range(1, N + 1)), sorted(found); return found
def outcomes(out):
    """№ → (что вышло, сбылось ли). out — ответ analyse.py. Где план говорит «на раннерах» без числа — на всех трёх; «хуже» и «лучше» — слова обязательного списка. Числа нет, потому что среда отказала или замер не снят, — ожидание не сбылось."""
    def seen(f):
        try: return f()
        except (KeyError, TypeError, StatisticsError): return "числа нет", False
    mb = lambda x: round(x / 1e6, 1); state = lambda s: out["состояния"][s]; how = lambda k: out["запуск"][f"знакомая, {k}"]["по правилу"]; arms = lambda k: [how(k), how(k + V.RECORD)]; same = lambda x, want: (x, x == want)
    less = lambda s, least: (state(s)["меньше его на"], state(s)["меньше его на"] is not None and state(s)["меньше его на"] >= least); against = lambda k, what, want: same(out["против"][k][what][0], want); bytes_ = lambda s, k: out["наборы"]["место, байт"][s][k]; pair = lambda f: [f(V.UIA), f("DwarFS")]
    fresh = lambda: max(out["место, байт"]["УИА, новая"]); night = lambda: [{r[0]: r[2] for r in out["жизнь"]["место по суткам"]}[90], min(out["место, байт"]["DwarFS"])]; wait = lambda: [out["жизнь"]["ждали всего, с"][k] for k in (V.UIA, V.PLAIN)]; guess = lambda g: same(out["наборы"]["догадки"][g], "оставляю")
    flow = lambda k: median(out["наборы"]["подряд, МБ/с"]["programs"][k]); page = lambda k: median(x[0] for x in out["наборы"]["вразброс, мс: середина и девять из десяти"]["programs"][k]); intact = lambda: out["все байты на месте"]
    under = lambda x, by=1: ([round(v, 2) if v < 1e5 else mb(v) for v in x], x[0] < by * x[1])
    found = {1: lambda: same(out["решение"], "среда даёт больше готового"), 2: lambda: less("знакомая", 0.05), 3: lambda: less("остывшая", 0.12), 4: lambda: (mb(fresh()), 335e6 <= fresh() <= 375e6),
             5: lambda: (arms("DwarFS"), set(arms("DwarFS")) == {V.LATE}), 6: lambda: same(state("знакомая")["лучший годный"], "DwarFS, brotli, 1 МиБ"), 7: lambda: (arms("DwarFS, LZMA, 512 КиБ"), V.FAST not in arms("DwarFS, LZMA, 512 КиБ")),
             8: lambda: against("DwarFS", "первый запуск новой программы", "хуже"), 9: lambda: against("DwarFS", "новое дело знакомой программы", "хуже"), 10: lambda: against("DwarFS", "память, первый способ", "лучше"), 11: lambda: against(V.PLAIN, "память, первый способ", "хуже"),
             12: lambda: (under(pair(lambda k: bytes_("text", k)))[0], bytes_("text", V.UIA) > bytes_("text", "DwarFS")), 13: lambda: under(pair(lambda k: bytes_("weights", k)), 0.9), 14: lambda: guess("вид"), 15: lambda: guess("соседи"),
             16: lambda: under(pair(flow)), 17: lambda: under(pair(page)), 18: lambda: under(wait()), 19: lambda: under(night()),
             20: lambda: ([f"{k}: {x}" for k, x in intact().items() if x != "да"] or "всюду", out["заданий"][0] == out["заданий"][1] and set(intact().values()) == {"да"})}
    return {n: seen(f) for n, f in found.items()}
def main(answer):
    out = json.loads(answer.read_text()); said, got = plan(), outcomes(out); assert sorted(said) == sorted(got)
    print("| № | ожидание | вероятность | что вышло | сбылось |\n|---|---|---|---|---|"); score = 0
    for n, (text, p) in said.items(): seen, fine = got[n]; score += (p - fine) ** 2; print(f"| {n} | {text} | {str(p).replace('.', ',')} | {seen} | {'да' if fine else 'нет'} |")
    print(f"сбылось {sum(f for _, f in got.values())} из {len(got)}; ждал в среднем {sum(p for _, p in said.values()):.1f}; ошибка Брайера {score / len(got):.3f}")
if __name__ == "__main__": main(Path(sys.argv[1]))
