"""ONION-13, внутри контейнера без сети: запускает программы и меряет. Читает задания строками JSON, отвечает строками JSON; чужой код работает только здесь.
Запуск программы меряется от первого действия (с подачей страниц, если она есть) до ответа на initialize или до появления окна."""
import ctypes, json, os, re, shutil, signal, subprocess, sys, time
from collections import Counter
from pathlib import Path
sys.path.insert(0, "/e/2026-12-28_ONION-10/run")
from talk import Talk
PAGE, CHUNK = 4096, 128 * 1024          # система за один совет читает не больше своего окна упреждения (128 КБ, его ставит host.py), поэтому подаём кусками
HOME = Path("/run13/home"); ENV = {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "HOME": str(HOME), "LANG": "C.UTF-8", "DISPLAY": ":7", "LIBGL_ALWAYS_SOFTWARE": "1", "XDG_RUNTIME_DIR": "/run13/xdg"}
libc = ctypes.CDLL(None, use_errno=True); libc.mmap.restype = ctypes.c_void_p; libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]; libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]

def resident(path):
    """Какие страницы файла лежат в памяти: строка из 0 и 1. Сама ничего с диска не поднимает, кроме сведений о файле."""
    fd = os.open(path, os.O_RDONLY); size = os.fstat(fd).st_size; n = (size + PAGE - 1) // PAGE; at = libc.mmap(None, size, 1, 1, fd, 0); os.close(fd)
    assert at not in (None, ctypes.c_void_p(-1).value), ctypes.get_errno(); vec = (ctypes.c_ubyte * n)(); code = libc.mincore(at, size, vec); libc.munmap(at, size); assert code == 0, ctypes.get_errno()
    return bytes(vec).translate(bytes(b & 1 for b in range(256)))
def ranges(bits):
    """Поднятые страницы — участками [начало, длина] в байтах; просветы до 16 страниц закрываются."""
    return [[m.start() * PAGE, (m.end() - m.start()) * PAGE] for m in re.finditer(rb"\x01(?:\x00{0,16}\x01+)*", bits)]
def give(path, feed):
    """Подать системе записанные участки заранее; ждать их не будем."""
    fd = os.open(path, os.O_RDONLY)
    for start, length in feed:
        for at in range(start, start + length, CHUNK): os.posix_fadvise(fd, at, min(CHUNK, start + length - at), os.POSIX_FADV_WILLNEED)
    return fd

def family(pid):
    """Процесс и его потомки (как в ONION-10)."""
    kids = {}
    for p in Path("/proc").glob("[0-9]*/stat"):
        try: t = p.read_text().rsplit(")", 1)[1].split(); kids.setdefault(int(t[1]), []).append(int(p.parent.name))
        except (OSError, IndexError): pass
    found, line = [], [pid]
    while line: p = line.pop(); found.append(p); line += kids.get(p, [])
    return found
def kill(pids):
    for x in pids:
        try: os.kill(x, signal.SIGKILL)
        except ProcessLookupError: pass
def strays():
    """Потомки, которые отцепились от своей программы: их файл лежит в образе или в копии."""
    found = []
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if os.readlink(p / "exe").startswith(("/img/", "/run13/warm/")): found.append(int(p.name))
        except OSError: pass
    return found
def stop(p, sweep=True):
    kill(family(p.pid)[::-1]); p.wait(); end = time.time() + 5
    while sweep and (left := strays()) and time.time() < end: kill(left); time.sleep(0.02)
def memory(pid):
    got = Counter()
    for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
        if m := re.match(r"(Pss|Private_Dirty|Rss|Pss_File|Pss_Anon):\s+(\d+) kB", line): got[m[1]] += int(m[2])
    return got

def fresh():
    shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True, exist_ok=True); shutil.rmtree("/run13/xdg", ignore_errors=True); Path("/run13/xdg").mkdir(mode=0o700, exist_ok=True)
def cli(path, words): return Talk([path, *(w.replace("{r}", str(HOME)) for w in words)], ENV, HOME, 60)
def launch(q):
    """Один запуск. words — командная программа, иначе программа с окном."""
    fresh(); path = q["path"]; found = {}; fd = None
    if q.get("before"): found["было в памяти, страниц"] = resident(path).count(1)
    began = time.perf_counter()
    if q.get("feed") is not None: fd = give(path, q["feed"])
    if q.get("words") is not None:
        t = cli(path, q["words"]); p = t.p
        if t.hello: found["ответ, с"] = time.perf_counter() - began; tools = t.tools(); found["инструменты, с"] = time.perf_counter() - began if tools is not None else None
        else: found["нет"] = "не ответила за минуту или закончилась"
    else:
        p = subprocess.Popen(["/run13/firstwin", "30", path], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ENV, cwd=HOME, text=True, start_new_session=True); line = p.stdout.readline().strip()
        if line.startswith("открыла"): found["ответ, с"] = time.perf_counter() - began; found["окно"] = line.split()[2:]
        else: found["нет"] = line
    if q.get("pages"): bits = resident(path); found["страницы"] = ranges(bits); found["в памяти, страниц"] = bits.count(1)
    stop(p); fd is not None and os.close(fd); return found
crowd = []
def gather(q):
    """Все программы разом; ждут просьбы. Сумма долей памяти по процессам."""
    fresh(); quiet = []
    for path, words in q["programs"]:
        t = cli(path, words); crowd.append((path, t)); quiet += [] if t.hello else [path]
    time.sleep(q["rest"]); total, each = Counter(), {}
    for path, t in crowd:
        for pid in family(t.p.pid):
            try: got = memory(pid)
            except (OSError, ProcessLookupError): continue
            total.update(got); each[path.rsplit("/", 1)[1]] = each.get(path.rsplit("/", 1)[1], 0) + got["Pss"]
    return {"КБ": dict(total), "по программам, КБ": each, "не ответили": quiet}
def scatter(q):
    while crowd: stop(crowd.pop()[1].p, sweep=not crowd)
    return {}
def feedonly(q):
    """Проверка подачи: сколько записанных страниц оказалось в памяти без запуска программы."""
    fd = give(q["path"], q["feed"]); time.sleep(q["rest"]); bits = resident(q["path"]); os.close(fd); want = sum(n // PAGE for _, n in q["feed"])
    return {"просили": want, "пришло": sum(bits[a // PAGE:(a + n) // PAGE].count(1) for a, n in q["feed"])}
if __name__ == "__main__":
    for line in sys.stdin:
        q = json.loads(line)
        try: r = {"launch": launch, "gather": gather, "scatter": scatter, "feedonly": feedonly, "resident": lambda q: {"страниц": resident(q["path"]).count(1)}}[q["do"]](q)
        except Exception as e: r = {"сбой": f"{type(e).__name__}: {e}"[:300]}
        print(json.dumps(r, ensure_ascii=False), flush=True)
