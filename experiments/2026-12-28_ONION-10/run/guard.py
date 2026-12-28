"""ONION-10: сторож памяти — на раннере, рядом с контейнером. Не даёт сборке задушить машину: раннер, у которого кончилась память, теряет связь, и журнал пропадает.
Раз в секунду смотрит, сколько памяти свободно. Мало — приостанавливает самый молодой из тяжёлых компиляторов; освободилась или работать некому — отпускает самый старый.
Последний работающий не останавливается никогда. На сами файлы это не влияет: компилятор просто ждёт. Что и сколько ждало — в файле, названном первым словом.  sudo python3 -B guard.py ФАЙЛ"""
import json, os, re, signal, sys, time
from pathlib import Path
NAME = os.environ.get("GUARD_NAME", "rustc"); HEAVY, LOW, HIGH = (float(os.environ.get(k, v)) for k, v in (("GUARD_HEAVY", "1"), ("GUARD_LOW", "2"), ("GUARD_HIGH", "5")))      # гигабайты

def free(): return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) / 2 ** 20
def heavy():
    """Тяжёлые компиляторы от старого к молодому: (начало, номер, стоит ли, гигабайт вместе с выгруженным, пакет)."""
    found = []
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if (p / "comm").read_text().strip() != NAME: continue
            t = (p / "stat").read_text().rsplit(")", 1)[1].split(); size = sum(int(x) for x in re.findall(r"^Vm(?:RSS|Swap):\s+(\d+)", (p / "status").read_text(), re.M)) / 2 ** 20
            words = (p / "cmdline").read_bytes().decode("utf-8", "replace").split("\0"); name = words[words.index("--crate-name") + 1] if "--crate-name" in words else "?"
        except (OSError, IndexError, ValueError): continue
        if size >= HEAVY: found.append((int(t[19]), int(p.name), t[0] in "Tt", round(size, 1), name))
    return sorted(found)
def turn(now, room):
    """Что сделать: (номер, сигнал, пакет) или None."""
    works, waits = [x for x in now if not x[2]], [x for x in now if x[2]]
    if waits and (not works or room > HIGH): return waits[0][1], signal.SIGCONT, waits[0][4]
    if room < LOW and len(works) > 1: return works[-1][1], signal.SIGSTOP, works[-1][4]
    return None

if __name__ == "__main__":
    out, seen = Path(sys.argv[1]), {"приостановок": 0, "меньше всего свободно, ГБ": 1e9, "самые тяжёлые пакеты, ГБ": {}, "ждали": {}}
    for tick in range(10 ** 9):
        now, room = heavy(), free(); act = turn(now, room); seen["меньше всего свободно, ГБ"] = round(min(seen["меньше всего свободно, ГБ"], room), 2)
        for x in now: seen["самые тяжёлые пакеты, ГБ"][x[4]] = max(x[3], seen["самые тяжёлые пакеты, ГБ"].get(x[4], 0))
        if act:
            try: os.kill(act[0], act[1])
            except ProcessLookupError: pass
            if act[1] == signal.SIGSTOP: seen["приостановок"] += 1; seen["ждали"][act[2]] = seen["ждали"].get(act[2], 0) + 1
        if act or tick % 30 == 0: out.write_text(json.dumps({**seen, "самые тяжёлые пакеты, ГБ": dict(sorted(seen["самые тяжёлые пакеты, ГБ"].items(), key=lambda x: -x[1])[:15])}, ensure_ascii=False, indent=1) + "\n")
        time.sleep(1)
