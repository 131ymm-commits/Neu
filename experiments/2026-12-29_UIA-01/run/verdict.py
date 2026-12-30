"""УИА-01: правила чтения из PLAN.md, §5, дословно в код. Ни одного числа, кроме границ плана, здесь нет; граница запуска 0,1 с — из правил ONION-13, оттуда же и её проверка.
machines — по словарю на раннер:
  first, again: {(состояние, вид): {программа: секунды или None}} — середины повторов (None — ответила меньше чем в половине кругов); у готового вида бывает вторая рука: вид + RECORD;
  place: {готовый вид: байт}; store: {состояние: байт, самое большое за круги}; same: все ли байты совпали."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "2026-12-29_ONION-13/run"))
from rules import PLAIN, SLOW, agree, delays, launch, lost
UIA, RECORD, STATES = "УИА", ", с записью", ("знакомая", "остывшая")
# готовые виды выбрала разведка gha_out/uia_rivals* по правилу из плана, §3: у каждого взятого нет замены — такой, что и не больше, и не медленнее. Сверх правила — два: brotli с мелкими повторами и SquashFS; почему — там же.
# «cut» — образ DwarFS в два шага: -W — от скольких байт (степень двойки) искать повторы по всему набору, -S — кусок; остальное — настройки сборщиков DwarFS и SquashFS
LZMA = ["-C", "lzma:level=9:extreme:binary=x86"]
def brotli(window, bits): return ["cut", f"-W{window}", f"-S{bits}", "-C", f"brotli:quality=11:lgwin={bits}"]
MORE = {"DwarFS, LZMA, 512 КиБ": ["cut", "-W10", "-S19", *LZMA], "DwarFS, LZMA, 1 МиБ": ["cut", "-W12", "-S20", *LZMA], "DwarFS, brotli, 1 МиБ, мелкие повторы": brotli(10, 20), "DwarFS, brotli, 1 МиБ": brotli(12, 20), "DwarFS, brotli, 512 КиБ": brotli(12, 19), "DwarFS, brotli, 256 КиБ": brotli(12, 18),
        "SquashFS": ["-comp", "zstd", "-b", "1M", "-Xcompression-level", "22"]}
READY = ("телефон", "DwarFS", *MORE)
FAST, EDGE, LATE = "без заметной задержки", "на границе", "с задержкой"
NEAR, WORTH = 1.1, 0.01          # «лучше» и «хуже» — разница больше десятой части; догадка окупается с одной сотой места

def opened(machines, kind, state):
    """Каков запуск против обычного диска в том же состоянии."""
    return launch(machines, kind, state, ())
def ready(machines, kind):
    """Лучшее, на что способен готовый вид: сам по себе или с записью прошлого запуска. От состояния среды он не зависит."""
    ends = [opened(machines, kind + arm, "знакомая") for arm in ("", RECORD) if all(("знакомая", kind + arm) in m["first"] for m in machines)]
    return next(e for e in (FAST, EDGE, LATE) if e in ends)
def answer(machines, state):
    """Ответ по одному состоянию и то, из чего он сложился. Место среды берётся наибольшее, место готового вида — наименьшее."""
    us, place = opened(machines, UIA, state), max(m["store"][state] for m in machines)
    rivals = {k: (ready(machines, k), min(m["place"][k] for m in machines)) for k in READY}
    smaller = [e for e, size in rivals.values() if size <= place]
    end = "нет" if not all(m["same"] for m in machines) or us == LATE or FAST in smaller else "на границе" if us == EDGE or EDGE in smaller else "да"
    passing = {k: size for k, (e, size) in rivals.items() if e == FAST}; best = min(passing, key=passing.get) if passing else None
    return end, {"запуск": us, "место": place, "готовые": rivals, "лучший годный": best, "меньше его на": None if best is None else 1 - place / passing[best]}
NONE = "не даёт, беру готовый вид"
def verdict(machines):
    """Решение по обоим состояниям."""
    rows = {s: answer(machines, s) for s in STATES}; a, b = (rows[s][0] for s in STATES)
    return {("да", "да"): "среда даёт больше готового", ("нет", "да"): "даёт, только когда остыла", ("да", "нет"): "даёт, только пока ею пользуются", ("нет", "нет"): NONE}.get((a, b), "не решено"), rows

def side(pairs):
    """Обязательный список: pairs — на раннер (у среды, у соперника), меньше — лучше."""
    r = [a / b for a, b in pairs]; assert r
    return "хуже" if min(r) > NEAR else "лучше" if max(r) < 1 / NEAR else "наравне" if max(r) <= NEAR and min(r) >= 1 / NEAR else "вразнобой"

def universal(places, new):
    """places — {набор: {вид: байт}}. Среда «всеядна», если ни на одном новом наборе она, только что уложенная, не больше DwarFS с его умолчаниями. Чужие байты (места нет) — тоже «больше». Ответ, наборы, где это не так, и наборы, которых не сняли: пока такие есть, «всеядна» не говорю."""
    missing = [s for s in new if s not in places or UIA not in places[s] or places[s][UIA] is not None and places[s].get("DwarFS") is None]
    bad = [s for s in new if s not in missing and (places[s][UIA] is None or places[s][UIA] > places[s]["DwarFS"])]; return "не всеядна" if bad else "не решено" if missing else "всеядна", bad, missing
def guesses(places, new):
    """Доля места, которую даёт каждая догадка, — среднее по двум порядкам включения. Догадка остаётся, если хотя бы на одном новом наборе это не меньше сотой."""
    found = {}
    for s in new:
        none, form, near, both = (places[s][k] for k in (f"{UIA}, без догадок", f"{UIA}, только вид", f"{UIA}, только соседи", UIA))
        found[s] = {"вид": ((none - form) + (near - both)) / 2 / none, "соседи": ((none - near) + (form - both)) / 2 / none}
    return {g: "оставляю" if any(f[g] >= WORTH for f in found.values()) else "убираю" for g in ("вид", "соседи")}, found

# ---------- жизнь ----------
def lived(places, delays, rival):
    """Жизнь по расписанию; один раннер, поэтому в решение не входит. places — байт за каждые сутки, наибольшее из «до ночи» и «после», delays — {род запусков: середина задержки против диска, с}, rival — место лучшего годного готового вида (None — такого нет)."""
    slow = [k for k, d in delays.items() if d > SLOW]; big = rival is not None and max(places) >= rival; return "нет" if slow or big else "да", {"с задержкой": slow, "наибольшее место": max(places), "место готового": rival}
# дальше — счёт по измеренным ценам, а не замер
def spent(days, end, copy, lifts, price, keep):
    """Во что обошлась одна программа к суткам end, нс. Быстрые упаковки занимают на copy байт больше плотных и лежат после запуска keep(перерыв, последний ли он) суток, но не дольше перерыва; lifts — подъём без них и с ними, нс; price — нс за байт в сутки. Последний перерыв тянется до конца счёта, запуска после него нет."""
    total = lifts[0] if days else 0
    for a, b in zip(days, [*days[1:], None]):
        gap = (end if b is None else b) - a; lies = min(keep(gap, b is None), gap); total += copy * price * lies + (0 if b is None else lifts[1] if lies == gap else lifts[0])
    return total
def policies(plan, end, copies, lifts, price):
    """Порядки на одном расписании, секунды: правило среды; быстрые упаковки всегда; никогда; срок 7 и 30 суток; всезнающий — для каждого перерыва выбирает лучшее, зная его длину. copies — на сколько байт быстрые упаковки программы больше плотных."""
    def worth(n): return max(lifts[n][0] - lifts[n][1], 0) / (copies[n] * price)          # столько суток лежание копии дешевле подъёма без неё
    ways = {"правило среды": lambda n: lambda gap, last: worth(n), "быстрые всегда": lambda n: lambda gap, last: gap, "быстрых никогда": lambda n: lambda gap, last: 0, "срок 7 суток": lambda n: lambda gap, last: 7, "срок 30 суток": lambda n: lambda gap, last: 30,
            "всезнающий": lambda n: lambda gap, last: gap if not last and gap <= worth(n) else 0}
    return {k: sum(spent(d, end, copies[n], lifts[n], price, way(n)) for n, d in plan.items() if d) / 1e9 for k, way in ways.items()}
