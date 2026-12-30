"""Большая папка из мелких файлов: среда укладывает её, остужает и трижды отдаёт подряд; всё сверяется с исходным.
sudo python3 -B uia/big.py ПАПКА ПРОГРАММА [ПРЕЖНЯЯ_ПРОГРАММА]. Файлов столько же, сколько в исходниках Linux 6.12, размеры похожи, а внутри —
случайные куски текстов, какие нашлись на машине: похожее разбросано как попало, для раскладки это худший случай."""
import hashlib, math, os, random, shutil, signal, subprocess, sys, time
from pathlib import Path
T, EXE, *OLD = Path(sys.argv[1]), *sys.argv[2:]; COUNT = int(os.environ.get("BIG", 86_618)); FIRST, DAYS = min(15_000, COUNT // 2), 4000; src = T / "src"  # BIG — для пробы самого сценария
def say(*x): print(time.strftime("%H:%M:%S", time.gmtime()), *x, flush=True)

def make():
    rng = random.Random(7); pool = bytearray()
    for base in ("/usr/lib/python3", "/usr/include", "/usr/share/perl", Path(__file__).resolve().parents[1] / "docs", "/root/.cargo/registry/src", *sorted(Path("/home").glob("*/.cargo/registry/src"))):
        for p in sorted(Path(base).rglob("*")):
            if p.suffix in (".rs", ".py", ".h", ".md", ".c", ".pl", ".pm") and p.is_file() and not p.is_symlink(): pool += p.read_bytes()
    for i in range(COUNT):
        d = src / f"d{i % 97:02}" / f"e{i % 5600:04}"; d.mkdir(parents=True, exist_ok=True)
        n = min(int(rng.lognormvariate(math.log(6200), 1.4)), 4_000_000); at = rng.randrange(max(1, len(pool) - n)); (d / f"f{i}.c").write_bytes(pool[at:at + n])
    return len(pool)
def run(*a, exe=EXE):
    """Команда среды: её слова, секунд, секунд процессора, пик памяти КБ."""
    began = time.time(); p = subprocess.Popen([exe, *map(str, a)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); said = p.stdout.read(); _, status, r = os.wait4(p.pid, 0)
    code = os.waitstatus_to_exitcode(status); assert code == 0, f"{a[0]}: код {code}: {said[-400:]}"
    return " ".join(said.split())[-200:], round(time.time() - began, 1), round(r.ru_utime + r.ru_stime, 1), r.ru_maxrss
def place(store): return sum(p.stat().st_blocks * 512 for p in store.iterdir())
def copy(a, b): shutil.rmtree(b, ignore_errors=True); subprocess.run(["cp", "-r", "--sparse=always", a, b], check=True); return b

def read(exe, store, names, turns=3):
    """Прочесть файлы подряд, каждый раз забыв всё прочитанное. Ответ: по заходу — секунд, уроков после него, места. В последний раз ещё и сверить."""
    rows, at, out = [], T / "view", T / "said.txt"; at.mkdir(exist_ok=True)
    for turn in range(turns):
        os.sync(); Path("/proc/sys/vm/drop_caches").write_text("3")
        with out.open("w") as f: p = subprocess.Popen([exe, "mount", str(store), str(at)], stdout=f, stderr=f)
        lines = lambda: out.read_text(errors="replace").count("\n")
        while not lines():
            assert p.poll() is None, out.read_text(); time.sleep(0.01)
        began = time.time()
        for n in names:
            with open(at / n, "rb", buffering=0) as f:
                while f.read(1 << 20): pass
        took = round(time.time() - began, 1); was, end = -1, time.time() + 300
        while time.time() < end and (now := lines()) != was: was = now; time.sleep(5)
        if turn == turns - 1:
            wrong = [n for n in names if hashlib.sha256((at / n).read_bytes()).digest() != hashlib.sha256((src / n).read_bytes()).digest()]; assert not wrong, f"не то же: {wrong[:5]}"
        p.send_signal(signal.SIGTERM); code = p.wait(180); assert code == 0, f"не сняла папку, код {code}: {out.read_text()[-400:]}"
        rows.append([took, was - 1, place(store)])
    return rows

shutil.rmtree(T, ignore_errors=True); T.mkdir(parents=True); pool = make(); names = sorted(p.relative_to(src) for p in src.rglob("*") if p.is_file())
say("запас текстов, байт", pool, "файлов", len(names), "байт", sum((src / n).stat().st_size for n in names))
say("уложено", run("pack", T / "home", src), "место", place(T / "home")); say(run("check", T / "home", src))
deep = copy(T / "home", T / "deep"); say("остыла", run("tick", deep, DAYS), "место", place(deep)); say(run("check", deep, src))
for name, store in (("дом", T / "home"), ("глубина", deep)):
    for exe in OLD: say(f"{name}, прежняя программа, первые {FIRST} файлов: секунд, уроков, место —", read(exe, copy(store, T / "try"), names[:FIRST]))
    if OLD: say(f"{name}, эта программа, первые {FIRST} файлов: секунд, уроков, место —", read(EXE, copy(store, T / "try"), names[:FIRST]))
    work = copy(store, T / "try"); say(f"{name}, все файлы: секунд, уроков, место —", read(EXE, work, names)); say(run("check", work, src))
say("готово")
