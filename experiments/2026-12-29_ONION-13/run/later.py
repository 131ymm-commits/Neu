"""Дополнение к отчёту: готовые виды, измеренные позже, в разведке опыта УИА-01 (gha_out/uia_rivals_*, один раннер на часть, три круга). Правила опыта от этих чисел не меняются.
Мера та же, что в rules.py: насколько типичная из восемнадцати программ отвечает позже, чем с обычного диска без записи запуска."""
import json
from pathlib import Path
from statistics import median
import rules as R
OUT = Path(__file__).resolve().parents[3] / "gha_out"; FIRST, AGAIN = 4, 7          # столбцы: первый ответ и повторный
def part(x): return json.loads((OUT / f"uia_rivals_{x}/answer.json").read_text())
def late(x, kind, arm="сам", col=FIRST):
    """На сколько мс дольше обычного диска; программа, ответившая меньше чем в половине кругов, — ошибка: таких не было."""
    def typical(arm, kind):
        rows = {}
        for r in part(x)["запуски"]:
            if (r[1], r[2]) == (arm, kind): rows.setdefault(r[3], []).append(r[col])
        assert len(rows) == 18; out = {}
        for n, v in rows.items(): good = [t for t in v if t is not None]; assert 2 * len(good) >= len(v), (x, kind, n); out[n] = median(good)
        return out
    return 1000 * median(R.pairs(typical(arm, kind), typical("сам", R.PLAIN)))
def text():
    ms = lambda *a, **k: f"{late(*a, **k):.0f}".replace("-", "−"); image = lambda x, kind: part(x)["образы"][kind]; mb = lambda *a: f"{image(*a)[0] / 1e6:.0f}"; sec = lambda *a: image(*a)[1]
    small, firm = ("b", "-S20 -B2048"), ("e", "тесный, lzma"); assert max(late(*small), late(*small, col=AGAIN)) <= 1000 * R.SLOW < min(late(*firm), late(*firm, arm="с записью"))
    quick, dense = ("d", "SquashFS, zstd, 1 МиБ"), ("d", "SquashFS, xz, 1 МиБ"); assert max(late(*quick), late(*quick, col=AGAIN)) <= 1000 * R.SLOW < late(*dense)
    return f"""## 13. Дополнение 30.12.2026: о чём отчёт промолчал

Готовя следующий опыт, УИА-01, я ещё раз измерил готовые виды на тех же восемнадцати программах: три круга, по одному раннеру на часть (`gha_out/uia_rivals_*`, считает `run/later.py`). **Ответ опыта не меняется: химеру ради места не делаю,** доводов стало больше. Но четыре вещи отчёт должен был сказать сам.

- **DwarFS распаковывал в два потока** на машине с четырьмя ядрами. Это его умолчание, а отчёт об этом молчит. Проверил: {ms("a", "DwarFS, два потока")} мс сверх обычного диска с двумя потоками и {ms("a", "DwarFS")} с четырьмя. Разницы нет.
- **«С задержкой» — это о настройках DwarFS, а не о нём самом.** С куском 1 МиБ вместо 16 он занимает {mb(*small)} МБ и границу проходит: {ms(*small)} мс сверх диска. Это меньше «тесного», а собирается он {sec(*small) / 60:.0f} минут вместо 30–47.
- **«Тесный, lzma» стоял только в таблице мест, я его не запускал.** Он занимает {mb(*firm)} МБ и собирается за {sec(*firm) / 60:.0f} минуты, но открывает программы на {ms(*firm)} мс дольше диска, а с записью запуска — на {ms(*firm, arm="с записью")}. Границу не проходит.
- **SquashFS в плане назван, а в опыте не мерился.** С быстрой распаковкой (zstd, кусок 1 МиБ) — {mb(*quick)} МБ, {ms(*quick)} мс сверх диска, сборка {sec(*quick) / 60:.0f} минуты. С плотной (xz, 1 МиБ) — {mb(*dense)} МБ, но {ms(*dense)} мс.

**Что из этого следует.** Из готового для обычного диска я теперь взял бы не «тесный», а SquashFS с zstd, если важнее запуск, или DwarFS с куском 1 МиБ, если важнее место. Это разведка на одном раннере, а не повтор опыта. Память этих видов здесь не мерена."""
def short():
    size = part("b")["образы"]["-S20 -B2048"][0]; return f"Это о его настройках. С куском 1 МиБ вместо 16 он в позднейшей разведке занял {size / 1e6:.0f} МБ и границу прошёл — §13."
if __name__ == "__main__": print(text())
