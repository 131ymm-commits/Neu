"""ONION-13: правила чтения из PLAN.md, §5 и §6, дословно в код. Ни одного числа, кроме границ плана, здесь нет.
Вход verdict(): sizes — {вид: {"Р": байт, "Х": байт}} и raw — несжатая химера; machines — по словарю на раннер:
  first, again: {(группа, вид): {программа: секунды или None}} — середины повторов (None — ответила меньше чем в половине кругов);
  memory: {(группа, вид): [первый способ, второй способ]}, в одних единицах, служебный процесс уже прибавлен."""
from statistics import median, quantiles
SLOW, HALF, TENTH = 0.1, 0.5, 0.1          # секунды; доля места; доля первого запуска
PLAIN, IMAGES = "обычный диск", ("телефон", "тесный", "DwarFS")

def agree(flags, yes, no):
    """Все раннеры за — yes, все против — no, вразнобой — «на границе»."""
    flags = list(flags); assert flags
    return yes if all(flags) else no if not any(flags) else "на границе"

def pairs(a, b):
    """Разницы по программам, у которых есть оба времени."""
    return [a[p] - b[p] for p in a if a[p] is not None and b.get(p) is not None]
def lost(m, group, kind):
    """Программы, которые с обычного диска отвечают, а из образа нет."""
    return sorted(p for turn in ("first", "again") for p, t in m[turn][group, PLAIN].items() if t is not None and m[turn][group, kind].get(p) is None)
def delays(m, kind, group="Р", rivals=("Х",)):
    """Насколько типичная программа из образа дольше: чем она же с обычного диска и чем соперник из того же образа и с обычного диска."""
    found = {}
    for turn in ("first", "again"):
        mine = m[turn][group, kind]
        for g, k in [(group, PLAIN), *((r, k) for r in rivals for k in (kind, PLAIN))]:
            d = pairs(mine, m[turn][g, k]); assert d, (turn, g, k)
            found[turn, g, k] = median(d)
    return found
def launch(machines, kind, group="Р", rivals=("Х",)):
    if any(lost(m, group, kind) for m in machines): return "с задержкой"
    return agree((max(delays(m, kind, group, rivals).values()) <= SLOW for m in machines), "без заметной задержки", "с задержкой")

def memory(machines, kind):
    fits = []
    for m in machines:
        for way in (0, 1): fits.append(m["memory"]["Р", kind][way] <= min(m["memory"]["Х", kind][way], m["memory"]["Х", PLAIN][way]))
    return agree(fits, "не больше химеры", "больше")

def verdict(sizes, raw, machines):
    """Решение о химере и ответ по каждому виду образа."""
    rows = {}
    for k in IMAGES:
        a, b, share = launch(machines, k), memory(machines, k), sizes[k]["Х"] / sizes[k]["Р"]
        small, light = sizes[k]["Р"] < raw, share > HALF
        rows[k] = {"запуск": a, "память": b, "доля химеры": share, "меньше несжатой химеры": small, "химера не легче вдвое": light,
                   "итог": "проходит" if a == "без заметной задержки" and b == "не больше химеры" and small and light else
                           "нет" if a == "с задержкой" or b == "больше" or not small or not light else "на границе"}
    ends = [r["итог"] for r in rows.values()]
    return ("химеру ради места бросаю" if "проходит" in ends else "не решено" if "на границе" in ends else "химера ради места остаётся"), rows

def record(machines):
    """Запись запуска. machines — на раннер {программа: (повторы без подачи, повторы с подачей)}, секунды."""
    good = []
    for m in machines:
        rows = [(median(a), median(b), (lambda q: q[2] - q[0])(quantiles(a, n=4))) for a, b in m.values() if len(a) >= 3 and len(b) >= 3]; assert rows
        gain, spread, share = median(a - b for a, b, _ in rows), median(s for _, _, s in rows), median((a - b) / a for a, b, _ in rows)
        good.append(gain > spread and share >= TENTH)
    return agree(good, "беру", "бросаю")
