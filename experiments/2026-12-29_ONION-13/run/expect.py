"""ONION-13: 18 ожиданий из PLAN.md, §8 — сбылись или нет. Написано до основных данных, чтобы исход решал код, а не толкование после них.
python3 -B expect.py ПАПКА_gha_out ОТВЕТ_analyse.json — печатает таблицу и ошибку Брайера; тексты и вероятности берутся из самого плана.
Где план не уточнил: «на раннерах» — на всех трёх, если число не названо; служебный процесс — середина кругов памяти группы Р, 300 МБ = 300 000 000 байт; «дольше» и «быстрее» — середина разниц по программам, как в §5."""
import json, re, sys
from pathlib import Path
from statistics import median
import analyse as A, rules as R
PLAN = Path(__file__).resolve().parents[1] / "PLAN.md"

def plan():
    """№ → (текст, вероятность) из таблицы §8."""
    part = PLAN.read_text().split("## 8.")[1].split("## 9.")[0]
    found = {int(m[1]): (m[2].strip(), float(m[3].replace(",", "."))) for m in re.finditer(r"^\| (\d+) \| (.+?) \| (0,\d+) \|$", part, re.M)}
    assert sorted(found) == list(range(1, 19)), sorted(found); return found
def outcomes(out, ms):
    """№ → (что вышло, сбылось ли). out — ответ analyse.py, ms — раннеры командных программ (analyse.machine)."""
    phone, tight, dwarfs = R.IMAGES; size, kinds = {k: v[0] for k, v in out["образы для запуска, байт"].items()}, out["виды"]; mb = lambda x: round(x / 1e6, 1); none = "без заметной задержки"
    later = [median(R.pairs(m["first"]["Х", R.PLAIN], m["first"]["Р", R.PLAIN])) for m in ms]
    sooner = [median(R.pairs(m["first"]["Р", phone], m["first"]["Р", R.PLAIN])) for m in ms]
    server = [median(x) * 1024 for x in out["память, служебный процесс, КБ"][dwarfs]]; windows = out["окна открылись с обычного диска, программ"]
    own = out["место"]["как есть, байт"]["В"]; twins = out["место"]["попутно"]["две сборки химеры"]; helped = [k for k in R.IMAGES if out["запись запуска"][f"Р, {k}"] == "беру"]
    return {1: (mb(size[f"Р, {phone}"]), 500e6 <= size[f"Р, {phone}"] <= 700e6),
            2: (mb(size[f"Р, {dwarfs}"]), size[f"Р, {dwarfs}"] <= 375e6),
            3: (round(kinds[phone]["доля химеры"], 3), 0.6 <= kinds[phone]["доля химеры"] <= 0.8),
            4: (round(kinds[dwarfs]["доля химеры"], 3), 0.65 <= kinds[dwarfs]["доля химеры"] <= 0.9),
            5: (kinds[phone]["запуск"], kinds[phone]["запуск"] == none), 6: (kinds[tight]["запуск"], kinds[tight]["запуск"] == none), 7: (kinds[dwarfs]["запуск"], kinds[dwarfs]["запуск"] == none),
            8: (kinds[phone]["память"], kinds[phone]["память"] == "не больше химеры"), 9: (kinds[dwarfs]["память"], kinds[dwarfs]["память"] == "не больше химеры"),
            10: ([mb(x) for x in server], min(server) > 300e6), 11: (out["решение"], out["решение"] == "химеру ради места бросаю"),
            12: ([round(x, 4) for x in later], min(later) > 0), 13: ([round(x, 4) for x in sooner], sum(x < 0 for x in sooner) >= 2),
            14: (helped or "ни в одном", bool(helped)), 15: (out["запись запуска"][f"Х, {R.PLAIN}"], out["запись запуска"][f"Х, {R.PLAIN}"] == "беру"),
            16: (windows, min(windows) >= 14), 17: (round(size[f"В, {dwarfs}"] / own, 3), size[f"В, {dwarfs}"] < 0.3 * own), 18: (twins["байт"], twins["совпали"])}
def main(base, answer):
    out = json.loads(answer.read_text()); ms = [A.machine(json.loads((base / f"onion13_cli_{x}/cli.json").read_text())) for x in "abc"]; said, got = plan(), outcomes(out, ms); assert sorted(said) == sorted(got)
    print("| № | ожидание | вероятность | что вышло | сбылось |\n|---|---|---|---|---|"); score = 0
    for n, (text, p) in said.items(): seen, fine = got[n]; score += (p - fine) ** 2; print(f"| {n} | {text} | {str(p).replace('.', ',')} | {seen} | {'да' if fine else 'нет'} |")
    print(f"сбылось {sum(f for _, f in got.values())} из {len(got)}; ждал в среднем {sum(p for _, p in said.values()):.1f}; ошибка Брайера {score / len(got):.3f}")
if __name__ == "__main__": main(Path(sys.argv[1]), Path(sys.argv[2]))
