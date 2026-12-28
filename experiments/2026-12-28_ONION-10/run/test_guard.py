"""Сторож памяти на поддельных компиляторах (процессы с чужим именем, по 60 МБ). python3 -B test_guard.py ПУСТАЯ_ПАПКА"""
import json, os, shutil, signal, subprocess, sys, time
from pathlib import Path
import guard as G
A = (1, 11, False, 3.0, "a"); B = (2, 12, False, 2.0, "b"); C = (3, 13, True, 2.0, "c"); D = (4, 14, True, 9.0, "d")
assert G.turn([], 0.1) is None and G.turn([A], 0.1) is None and G.turn([A, B], 9) is None                                   # один — не трогать; памяти хватает — не трогать
assert G.turn([A, B], 1) == (12, signal.SIGSTOP, "b") and G.turn([A, C], 1) is None                                       # мало памяти — ждёт самый молодой; последний работающий идёт дальше
assert G.turn([A, C, D], 9) == (13, signal.SIGCONT, "c") and G.turn([A, C], 3) is None and G.turn([C, D], 0.1) == (13, signal.SIGCONT, "c")      # свободно или работать некому — идёт самый старый
P = Path(sys.argv[1]); P.mkdir(parents=True); fake = P / "fakerustc"; shutil.copy2(os.path.realpath(sys.executable), fake)
eat = lambda n, secs: subprocess.Popen([str(fake), "-c", f"import time; x = bytearray(60 << 20); x[::4096] = b'1' * len(x[::4096]); time.sleep({secs})", "--crate-name", n], env={**os.environ, "PYTHONHOME": sys.base_prefix})
state = lambda p: Path(f"/proc/{p.pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
old = eat("old", 9); time.sleep(0.6); mid = eat("mid", 3); time.sleep(0.6); new = eat("new", 1); time.sleep(0.8)
guard = subprocess.Popen([sys.executable, "-B", str(Path(__file__).with_name("guard.py")), str(P / "guard.json")], env={**os.environ, "GUARD_NAME": "fakerustc", "GUARD_HEAVY": "0.03", "GUARD_LOW": "100000", "GUARD_HIGH": "200000"})      # памяти «всегда мало»
try:
    time.sleep(3.5); assert [state(p) for p in (old, mid, new)] == ["S", "T", "T"], [state(p) for p in (old, mid, new)]                    # работает один, самый старый
    for p in (old, mid, new): assert p.wait(timeout=30) == 0                                                                           # старый закончил — пошёл следующий; никто не завис и не убит
    time.sleep(1.2); told = json.loads((P / "guard.json").read_text()); assert told["приостановок"] == 2 and set(told["ждали"]) == {"mid", "new"} and set(told["самые тяжёлые пакеты, ГБ"]) == {"old", "mid", "new"}, told
finally: guard.kill()
print("сторож памяти верен")
