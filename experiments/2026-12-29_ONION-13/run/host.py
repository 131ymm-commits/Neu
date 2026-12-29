"""ONION-13, на раннере (root): раскладывает группы программ, собирает образы, показывает их контейнеру, заставляет систему забыть прочитанное и пишет ответ.
python3 -B host.py toy|trial|look|speed|place|cli|gui ПАПКА_ВЫВОДА [ЗЕРНО]; для place — ещё в окружении GROUPS13 (буквы R X O V), KINDS (виды для всей группы разом) и OWN (виды, где каждая программа в своём образе), буквы CODE. Сами программы запускает только inner.py внутри контейнера без сети."""
import hashlib, json, mmap, os, random, re, select, shutil, stat, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
W = Path("/mnt/o13"); SRC, IMG, VIEW, STORE = W / "src", W / "img", W / "view", W / "store"; HERE = Path(__file__).resolve().parent; REPO = HERE.parents[2]
CACHES = Path(os.environ.get("CACHES", "/home/runner/neu-cache-all")); DW = Path("/opt/dwarfs")
CLONES = "photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
PLAIN, PHONE, TIGHT, DWARFS, TIDY = "обычный диск", "телефон", "тесный", "DwarFS", "DwarFS, чистит кеш"
FOLDER = {PLAIN: "plain", PHONE: "phone", TIGHT: "tight", DWARFS: "dwarfs", TIDY: "dwarfs"}; KINDS = [PLAIN, PHONE, TIGHT, DWARFS]
DENSE = ["-C1048576", "-Efragments"]          # без ztailpacking: вместе с fragments erofs-utils 1.9.1 портит несжимаемый хвост последнего файла (проверено на заглушках 29.12.2026, исправлено в 1.9.3; DEVIATIONS.md). Без dedupe: с ним сборщик работает в один поток (compress.c, z_erofs_mt_init); с all-fragments поиска повторов не было бы вовсе (там же, z_erofs_compress_dedupe)
SEEK = ["-C1048576", "-Efragments,dedupe"]
EROFS = {PHONE: ["-zlz4hc,9", "-C262144"], "телефон, кусок 4 КиБ": ["-zlz4hc,9"], "телефон, кусок 4 КиБ, ищет повторы": ["-zlz4hc,9", "-Ededupe,fragments"], TIGHT: ["-zzstd,level=22", *DENSE], "тесный, ищет повторы": ["-zzstd,level=22", *SEEK], "тесный, lzma": ["-zlzma,level=9", *DENSE]}
# «ищет повторы» — только вместе с fragments: без неё erofs-utils 1.9.1 после первого несжимаемого файла молча теряет все следующие (проверено на заглушках 29.12.2026, DEVIATIONS.md)
LEVEL = {DWARFS: [], "DwarFS, ищет повторы везде": ["-S26", "-B64"], "DwarFS, предел": ["-l9"]}          # по умолчанию DwarFS ищет повторы только в текущем блоке, 16 МиБ
CODE = dict(zip("p4rtTldD9", [PHONE, "телефон, кусок 4 КиБ", "телефон, кусок 4 КиБ, ищет повторы", TIGHT, "тесный, ищет повторы", "тесный, lzma", DWARFS, "DwarFS, ищет повторы везде", "DwarFS, предел"]))
ALONE = "тесный, ищет повторы", "телефон, кусок 4 КиБ, ищет повторы"          # собираются в один поток
NAME = {"R": "Р", "X": "Х", "O": "О", "V": "В"}
TIDYING = ["-o", "tidy_strategy=time,tidy_interval=1s,tidy_max_age=3s"]

def sh(*cmd, **kw): return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True, **kw).stdout.strip()
def note(*a): print(time.strftime("%H:%M:%S", time.gmtime()), *a, flush=True)
def files(d): return sorted(p for p in d.rglob("*") if p.is_file() and not p.is_symlink())
def weight(d): return sum({p.stat().st_ino: p.stat().st_size for p in files(d)}.values())          # второе имя того же файла места не занимает
def owned(d):
    """Папка, куда пишет и чужой сборщик DwarFS: он работает от имени пользователя без прав."""
    d.mkdir(parents=True, exist_ok=True); shutil.chown(d, "dwarf", "dwarf"); return d
def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()
def prints(d):
    """Отпечаток каждого файла папки; второе имя того же файла второй раз не читается. Файл, который не открылся, вместо отпечатка получает текст ошибки."""
    seen, found = {}, {}
    for at, _, names in os.walk(d):
        for p in (Path(at, n) for n in names):
            try:
                s = p.lstat()
                if not stat.S_ISREG(s.st_mode): continue
                if s.st_ino not in seen: seen[s.st_ino] = digest(p)
                found[str(p.relative_to(d))] = seen[s.st_ino]
            except OSError as e: found[str(p.relative_to(d))] = f"не читается: {e.strerror}"
    return found

# ---------- программы ----------
def words(n): return json.loads((REPO / f"gha_out/onion10_one_{n}/look.json").read_text())["разговор"]["слова"]
def commands(names):
    """Р, Х, О — готовые файлы ONION-10. Ответ: группа → программа → (путь внутри группы, слова запуска)."""
    for g in "RXO": (SRC / g).mkdir(parents=True)
    mixed = CACHES / "o10-chimera3/x/обычная"; shutil.copy2(mixed / "chimera", SRC / "X/chimera")
    for n in names: a = f"{n}-cli"; shutil.copy2(CACHES / f"o10-{n}/p/{a}", SRC / "R" / a); shutil.copy2(mixed / a, SRC / "O" / a); os.link(SRC / "X/chimera", SRC / "X" / a)
    return {g: {n: (f"{n}-cli", words(n)) for n in names} for g in "RXO"}
def releases(names):
    """В — выпуски издателя папками, как скачаны; адреса и контрольные суммы записаны до плана."""
    list_ = json.loads((REPO / "gha_out/onion13_scout2/scout2.json").read_text()); found = {}; (W / "aside").mkdir(exist_ok=True)
    def one(n):
        r, f, d = list_[n], W / f"{n}.tar.gz", SRC / "V" / n; d.mkdir(parents=True); sh("curl", "-fsSL", "--retry", "3", "-o", f, r["адрес"]); assert digest(f) == r["sha256"], n; sh("tar", "xzf", f, "-C", d, "--no-same-owner"); f.unlink()
        if n == "photocraft":
            top = next(d.iterdir()); [shutil.move(str(p), str(d / p.name)) for p in top.iterdir()]; top.rmdir(); shutil.move(str(d / "bin/photocraft-cli"), str(W / "aside/photocraft-cli"))
        return n, (f"{n}/bin/photocraft" if n == "photocraft" else f"{n}/{n}-bin", None)
    with ThreadPoolExecutor(4) as pool: found = dict(pool.map(one, names))
    for n, (p, _) in found.items(): assert (SRC / "V" / p).is_file(), p
    return {"V": found}
def toys():
    """Игрушки собираются в контейнере; что они делают — в toy.c и toywin.c."""
    o = W / "out/toy"; o.mkdir(parents=True); rnd = random.Random(13); (o / "own1").write_bytes(b"one and the same line, over and over\n" * 56000); (o / "twin").write_bytes(rnd.randbytes(10 << 20).hex().encode())          # общий кусок сжимается примерно вдвое, остальное — случайные байты
    for f, mb in (("own2", 60), ("own3", 1), ("own4", 1), ("own5", 1), ("own6", 1), ("win1.bin", 10), ("win2.bin", 10)): (o / f).write_bytes(rnd.randbytes(mb << 20))
    names = ["quiet", "walker", "sleeper", "eater", "twin1", "twin2", "mute"]; T = "/e/2026-12-29_ONION-13/run"
    sh("docker", "exec", "-w", "/out/toy", "box", "bash", "-ec", " && ".join([*(f"gcc -O1 -DONLY={i + 1} {T}/toy.c -o {n}" for i, n in enumerate(names)), f"gcc -O1 {T}/toy.c -o chimera", *(f"gcc -O1 -DOWN='\"win{i}.bin\"' -DNAP={nap} {T}/toywin.c -lX11 -o win{i}" for i, nap in ((1, 0), (2, 300000)))]))
    for g in "RXV": (SRC / g).mkdir(parents=True)
    shutil.copy2(o / "chimera", SRC / "X/chimera")
    for n in names: shutil.copy2(o / n, SRC / "R" / n); os.link(SRC / "X/chimera", SRC / "X" / n)
    for n in ("win1", "win2"): (SRC / "V" / n).mkdir(); shutil.copy2(o / n, SRC / "V" / n / n)
    return {**{g: {n: (n, []) for n in names} for g in "RX"}, "V": {n: (f"{n}/{n}", None) for n in ("win1", "win2")}}
def tidy():
    sh("chown", "-R", "root:root", SRC); sh("chmod", "-R", "a+rX", SRC)

# ---------- образы ----------
BEGAN, HOUR = time.time(), 3600          # шагу на раннере отпущено 5 часов 35 минут: сборке — не больше пяти, запускам — до четырёх от начала
def build(src, out, kind, limit=5 * HOUR):
    """Собрать образ. Ответ: байты, секунды по часам, секунды процессора. Байт None — не собрался за предел времени."""
    out.unlink(missing_ok=True); mk = next(p for p in DW.rglob("mkdwarfs") if p.is_file() or p.is_symlink())
    cmd = ["mkfs.erofs", "-b4096", *EROFS[kind], "-T0", "-Uclear", "--all-root", "--quiet", out, src] if kind in EROFS else [mk, "-i", src, "-o", out, *LEVEL[kind], "--set-owner=0", "--set-group=0", "--set-time=0", "--no-create-timestamp", "--no-history", "--no-progress", "--log-level=error"]
    who = {} if kind in EROFS else {"user": "dwarf", "group": "dwarf", "extra_groups": [], "env": {"PATH": "/usr/bin:/bin"}}
    began = time.time(); p = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, cwd="/", **who); late = threading.Timer(limit, p.kill); late.start(); err = p.stderr.read(); _, status, use = os.wait4(p.pid, 0); late.cancel()
    if status and time.time() - began >= limit: return [None, round(time.time() - began, 1), round(use.ru_utime + use.ru_stime, 1)]
    assert status == 0, (kind, src, err[-600:])
    if err.strip(): note("сборщик сказал:", kind, src.name, err.strip()[-300:])
    return [out.stat().st_size, round(time.time() - began, 1), round(use.ru_utime + use.ru_stime, 1)]
LOOP = {}
AHEAD, WINDOW = 128, {}          # КБ, сколько система читает наперёд: умолчание ядра. На раннерах с быстрым диском она сама ставит больше, и прочитанные мегабайты зависели бы от машины (третья игрушка, DEVIATIONS.md)
def ahead(dev): return int(Path(f"/sys/block/{Path(dev).name}/queue/read_ahead_kb").read_text())
def attach(f, write=False):
    """Файл как диск: мимо кеша раннера (иначе сжатый файл лежал бы в памяти ещё раз) и с одинаковым у всех окном упреждения."""
    d = sh("losetup", "--direct-io=on", *([] if write else ["--read-only"]), "--find", "--show", f); WINDOW[d] = ahead(d); sh("blockdev", "--setra", 2 * AHEAD, d); return d
def pace(dev):
    """Сколько мегабайт в секунду диск отдаёт подряд: у раннеров это отличается в разы. Число попутное: если не вышло, в ответе стоит текст ошибки, а замер идёт дальше."""
    try:
        room, got, fd, began = mmap.mmap(-1, 4 << 20), 0, os.open(dev, os.O_RDONLY | os.O_DIRECT), time.time()          # память от mmap выровнена, как того требует чтение мимо кеша
        while got < 256 << 20 and (n := os.readv(fd, [room])): got += n
        os.close(fd); return round(got / 1e6 / (time.time() - began))
    except Exception as e: return f"{type(e).__name__}: {e}"
def show(groups, answer):
    """Собрать образы для запуска и смонтировать. Обычные файлы и образы DwarFS лежат на одном разделе ext4, у каждого EROFS — своё устройство; все устройства — файлы на том же диске."""
    owned(IMG); STORE.mkdir(exist_ok=True); answer["образы"] = {}
    for g in groups:
        for k in (PHONE, TIGHT, DWARFS): answer["образы"][f"{NAME[g]}, {k}"] = build(SRC / g, IMG / f"{g}.{FOLDER[k]}", k)
        note("образы", g, "готовы")
    size = sum(weight(SRC / g) + (IMG / f"{g}.dwarfs").stat().st_size for g in groups); disk = W / "store.img"; sh("fallocate", "-l", int(size * 1.1) + (256 << 20), disk); sh("mkfs.ext4", "-q", "-O", "^has_journal", "-m", "0", disk)
    d = attach(disk, True); sh("mount", "-o", "noatime", d, STORE); (STORE / "plain").mkdir()
    for g in groups: sh("cp", "-a", SRC / g, STORE / "plain"); shutil.copy2(IMG / f"{g}.dwarfs", STORE / f"{g}.dwarfs"); (STORE / f"{g}.dwarfs").chmod(0o644)
    sh("sync"); sh("umount", STORE); sh("losetup", "-d", d); d = attach(disk); sh("mount", "-o", "ro,noatime", d, STORE)
    for v in ("plain", "phone", "tight", "dwarfs"): (VIEW / v).mkdir(exist_ok=True)
    sh("mount", "--bind", STORE / "plain", VIEW / "plain")
    for g in groups:
        LOOP[PLAIN, g] = LOOP[DWARFS, g] = LOOP[TIDY, g] = d; at = VIEW / "dwarfs" / g; at.mkdir(); shutil.chown(at, "dwarf", "dwarf")
        for k in (PHONE, TIGHT): at = VIEW / FOLDER[k] / g; at.mkdir(); LOOP[k, g] = attach(IMG / f"{g}.{FOLDER[k]}"); sh("mount", "-t", "erofs", "-o", "ro", LOOP[k, g], at)
    answer["мимо кеша"] = sh("losetup", "-n", "-O", "NAME,DIO"); same = {}; ours = sorted(set(LOOP.values())); answer["окно упреждения, КБ: само и наше"] = {x: [WINDOW[x], ahead(x)] for x in ours}; answer["диск отдаёт подряд, МБ/с"] = pace(LOOP[PLAIN, next(iter(groups))])
    for g in groups:                                                                # из каждого образа читается ровно то, что положили
        want = prints(SRC / g)
        for k in KINDS:
            if k == DWARFS: serve(g)
            got = prints(VIEW / FOLDER[k] / g); same[f"{NAME[g]}, {k}"] = got == want; calm()
            if got != want: note("не те же файлы:", NAME[g], k, [p for p in want.keys() | got.keys() if want.get(p) != got.get(p)][:5])
    answer["файлы те же"] = same; assert all(same.values()), same; note("смонтировано, файлы те же")
def read(kind, g): return int(Path(f"/sys/block/{Path(LOOP[kind, g]).name}/stat").read_text().split()[2]) * 512
def drop():
    os.sync(); Path("/proc/sys/vm/drop_caches").write_text("3")

def raise_dwarfs(image, at, more=()):
    """Служебный процесс DwarFS — от имени отдельного пользователя без прав."""
    exe = next(p for p in DW.rglob("dwarfs") if p.is_file() and os.access(p, os.X_OK))
    p = subprocess.Popen([str(exe), str(image), str(at), "-f", "-o", "allow_other", *more], user="dwarf", group="dwarf", extra_groups=[], cwd="/", env={"PATH": "/usr/bin:/bin"}, stdout=subprocess.DEVNULL, stderr=open(W / "dwarfs.log", "a")); end = time.time() + 30
    while not os.path.ismount(at): assert p.poll() is None and time.time() < end, "DwarFS не поднялся: " + (W / "dwarfs.log").read_text()[-500:]; time.sleep(0.005)
    return p
def let_go(at, p=None, patience=180):
    """Снять образ. Восемнадцать закрытых разом программ отпускают его не сразу: на раннере 2 пяти секунд не хватило, и память осталась снята на один круг из трёх."""
    began = time.time()
    while subprocess.run(["umount", str(at)], capture_output=True).returncode:
        if time.time() - began > patience: raise RuntimeError(f"папка занята: {at}")
        time.sleep(0.1)
    if (took := time.time() - began) > 3: note("папка освободилась не сразу:", at, round(took, 1), "с")
    if p: p.wait(60)
daemon = None
def serve(g, more=()):
    global daemon
    calm(); at = VIEW / "dwarfs" / g; daemon = (raise_dwarfs(STORE / f"{g}.dwarfs", at, more), at)
def calm():
    global daemon
    if daemon: let_go(daemon[1], daemon[0]); daemon = None
@contextmanager
def opened(image, kind):
    """Образ, собранный только ради места, — на минуту как папка."""
    at = owned(image.with_name(image.name + ".at")); p = None
    if kind in EROFS: sh("mount", "-t", "erofs", "-o", "loop,ro", image, at)
    else: p = raise_dwarfs(image, at)
    try: yield at
    finally: let_go(at, p); at.rmdir()
def spoiled(a, b):
    """Где разошлись два файла: первый и последний другой байт."""
    try: a, b = a.read_bytes(), b.read_bytes()
    except OSError as e: return f"не читается: {e.strerror}"
    n, step = min(len(a), len(b)), 4096; parts = [i for i in range(0, n, step) if a[i:i + step] != b[i:i + step]]
    if not parts: return {"байт": len(a), "в образе": len(b)}
    other = lambda i: [j for j in range(i, min(i + step, n)) if a[j] != b[j]]; start = other(parts[0])[0]
    return {"байт": len(a), "в образе": len(b), "первый другой": start, "последний другой": other(parts[-1])[-1], "от первого до конца": len(a) - start}
def flaws(image, kind, src):
    """Чем содержимое образа отличается от папки, из которой он собран. Пустой ответ — ничем. Для первых пяти испорченных файлов — где именно."""
    want = prints(src)
    with opened(image, kind) as at: got = prints(at); other = [p for p, h in want.items() if got.get(p, h) != h]; where = {p: spoiled(src / p, at / p) for p in other[:5]}
    return {} if got == want else {"файлов положили": len(want), "нет в образе": sum(p not in got for p in want), "другие байты": len(other), "лишние": sum(p not in want for p in got), "где": where}
OLD = {"прежний тесный": ["-zzstd,level=3", "-C1048576", "-Eztailpacking,fragments"], "прежний, кусок 4 КиБ, ищет повторы": ["-zlz4hc,9", "-Ededupe"]}          # обе настройки теряли байты, и сборщик молчал
def shake(answer, sets=40):
    """Проверка самих сборщиков: случайные маленькие папки, у многих файлов несжимаемый хвост. Две прежние настройки идут рядом: их проверка обязана поймать."""
    owned(IMG); body = Path("/usr/bin/python3").resolve().read_bytes(); EROFS.update(OLD); hurt = dict.fromkeys([*CODE.values(), *OLD], 0); total = 0; f = IMG / "shake.img"
    for seed in range(sets):
        r = random.Random(seed); d = owned(W / "shake" / str(seed)); common = r.randbytes(40000); tail = r.random() < 0.6
        for i in range(r.randrange(1, 9)):
            parts = []
            for _ in range(r.randrange(1, 6)): n, at = int(10 ** r.uniform(0.5, 5.2)), r.randrange(len(body) - 200000); parts.append(r.choice([body[at:at + n], body[at:at + n], r.randbytes(n), bytes(n), common[:n], b"one line of a text\n" * (n // 19 + 1)]))
            (d / f"f{i}").write_bytes(b"".join(parts) + (r.randbytes(r.randrange(1, 9000)) if tail else b"")); total += 1
        for k in hurt: build(d, f, k); hurt[k] += bool(flaws(f, k, d)); f.unlink()
        shutil.rmtree(d)
    for k in OLD: del EROFS[k]
    answer["сборщики на случайных папках"] = {"папок": sets, "файлов": total, "испорчено папок": hurt}; note("сборщики на случайных папках", answer["сборщики на случайных папках"])

# ---------- контейнер ----------
class Box:
    def __init__(self): self.p = subprocess.Popen(["docker", "exec", "-i", "box", "python3", "-B", "-u", "/e/2026-12-29_ONION-13/run/inner.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def ask(self, wait=300, **q):
        self.p.stdin.write(json.dumps(q) + "\n"); self.p.stdin.flush(); ready, _, _ = select.select([self.p.stdout], [], [], wait); assert ready, ("контейнер молчит", q["do"], q.get("path"))
        r = json.loads(self.p.stdout.readline()); assert "сбой" not in r, (r, q["do"], q.get("path")); return r
box = None
def start(groups, programs):
    """Копии программ — в память контейнера: запуск оттуда поднимает всё, кроме самого файла программы."""
    global box
    sh("docker", "exec", "box", "bash", "-ec", "rm -rf /run13/warm; mkdir -p /run13/warm; " + "; ".join(f"cp -a /src/{g} /run13/warm/" for g in groups))
    subprocess.Popen(["docker", "exec", "-d", "box", "Xvfb", ":7", "-screen", "0", "1600x1000x24", "-nolisten", "tcp"]); sh("docker", "exec", "box", "gcc", "-O2", "/e/2026-12-29_ONION-13/run/firstwin.c", "-lX11", "-o", "/run13/firstwin"); time.sleep(2); box = Box()
def where(kind, g, path): return f"/img/{FOLDER[kind]}/{g}/{path}"
def first(kind, g, path, how, **more):
    """Первый запуск: всё забыто, системные файлы снова подняты запуском копии из памяти, файл программы холодный. Ответ контейнера и мегабайты с диска."""
    calm(); drop()
    if kind in (DWARFS, TIDY): serve(g)
    box.ask(do="launch", path=f"/run13/warm/{g}/{path}", words=how); a = read(kind, g); r = box.ask(do="launch", path=where(kind, g, path), words=how, **more); r["МБ"] = round((read(kind, g) - a) / 1e6, 2); return r

def launches(programs, rounds, seed, answer, save, until=BEGAN + 4 * HOUR):
    """Круг 0 записывает поднятые страницы, дальше — круги замеров: первый запуск, два повторных, первый запуск с подачей записи."""
    rng = random.Random(seed); every = [(g, k, n) for g, it in programs.items() for n in it for k in KINDS]; feeds, rows, notes, silent = {}, [], {}, set()
    answer["строка"] = "круг, группа, вид, программа, ответ с, инструменты с, МБ с диска, повтор 1 с, повтор 2 с, МБ при повторах, с подачей: ответ с, инструменты с, МБ"; answer["запуски"], answer["запись"], answer["заметки"] = rows, {}, notes
    sec = lambda r, k="ответ, с": None if r.get(k) is None else round(r[k], 5)
    for turn in range(rounds + 1):
        order = [x for x in every if (x[0], x[2]) not in silent]; rng.shuffle(order)
        for g, k, n in order:
            path, how = programs[g][n]; key = f"{NAME[g]}, {k}, {n}"
            if turn == 0:
                r = first(k, g, path, how, pages=True, before=True); feeds[key] = r.get("страницы") if "ответ, с" in r else None
                answer["запись"][key] = {"до запуска в памяти, страниц": r["было в памяти, страниц"], "после, страниц": r.get("в памяти, страниц"), "участков": len(feeds[key] or []), "МБ с диска": r["МБ"], **({"нет": r["нет"]} if "нет" in r else {}), **({"окно": r["окно"]} if "окно" in r else {})}
                continue
            row = {}
            for arm in rng.sample(["без", "с"], 2):
                if arm == "без": a = first(k, g, path, how); m = read(k, g); again = [box.ask(do="launch", path=where(k, g, path), words=how) for _ in range(2)]; row["без"] = [sec(a), sec(a, "инструменты, с"), a["МБ"], *map(sec, again), round((read(k, g) - m) / 1e6, 2)]; "нет" in a and notes.setdefault(key, []).append(a["нет"])
                else: b = first(k, g, path, how, feed=feeds[key]) if feeds[key] else {"МБ": None}; row["с"] = [sec(b), sec(b, "инструменты, с"), b["МБ"]]
            rows.append([turn, NAME[g], k, n, *row["без"], *row["с"]])
        if turn == 0:                                                               # восемь попыток, ни одного ответа — дальше не спрашиваем: каждый запуск стоил бы до минуты
            silent = {(g, n) for g, it in programs.items() for n in it if all(feeds[f"{NAME[g]}, {k}, {n}"] is None for k in KINDS)}; answer["не ответили ни разу, дальше не спрашивали"] = sorted(f"{NAME[g]}, {n}" for g, n in silent)
        save(); note("круг", turn, "из", rounds, "готов")
        if time.time() > until: note("время вышло"); break
    calm(); return feeds
def free():
    """Свободная память, КБ, вместе с запасом ядер процессора: только что освобождённые страницы система держит там и в MemFree не считает (на игрушке из-за этого пропадало до 200 МБ)."""
    drop(); time.sleep(1); drop(); held = sum(map(int, re.findall(r"^\s+count:\s+(\d+)", Path("/proc/zoneinfo").read_text(), re.M))) * 4; return held + next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemFree"))
def memories(programs, rounds, seed, answer, save, groups="RX"):
    """Все программы группы разом. Первый способ — сумма долей, у DwarFS плюс служебный процесс; второй — убыль свободной памяти с очищенным кешем. Всё в КБ."""
    rng = random.Random(seed * 1000 + 1); answer["память"] = []
    for turn in range(rounds):
        every = [(g, k) for g in groups for k in (*KINDS, TIDY)]; rng.shuffle(every)
        for g, k in every:
            calm(); a = free()
            if k in (DWARFS, TIDY): serve(g, TIDYING if k == TIDY else ())
            r = box.ask(do="gather", programs=[[where(k, g, p), how] for p, how in programs[g].values()], rest=10, wait=1500); own = 0
            if daemon: own = next(int(l.split()[1]) for l in Path(f"/proc/{daemon[0].pid}/smaps_rollup").read_text().splitlines() if l.startswith("Pss:"))
            b = free(); box.ask(do="scatter"); answer["память"].append({"круг": turn, "группа": NAME[g], "вид": k, "доли, КБ": r["КБ"]["Pss"], "служебный процесс, КБ": own, "убыло свободной, КБ": a - b, "подробно, КБ": r["КБ"], "по программам, КБ": r["по программам, КБ"], "не ответили": r["не ответили"]}); save()
        note("память, круг", turn, "готов")
    calm()

def place(groups, kinds, own, programs, answer, save):
    """Место: все программы группы в одном образе и (виды own) каждая в своём; рядом — сколько образ собирался: секунды по часам на четырёх ядрах и секунды процессора. По очереди собираются многопоточные, по четыре сразу — однопоточные."""
    owned(IMG); owned(W / "one"); answer["строка места"] = "байт, секунд по часам, секунд процессора"; answer["вместе"], answer["поодиночке"], answer["испорчено, не считаю"] = {}, {}, {}; one = lambda g, n: SRC / g / (n if g == "V" else programs[g][n][0])
    answer["как есть, байт"] = {NAME[g]: weight(SRC / g) for g in groups}; answer["как есть по программам, байт"] = {NAME[g]: {n: weight(one(g, n)) if g == "V" else one(g, n).stat().st_size for n in programs[g]} for g in groups if g != "X"}; save()
    def whole(g, k):
        f = IMG / f"{g}.{list(CODE.values()).index(k)}.all"; r = build(SRC / g, f, k); bad = r[0] and flaws(f, k, SRC / g); f.unlink(missing_ok=True); key = f"{NAME[g]}, {k}"
        if bad: answer["испорчено, не считаю"][key] = {"байт": r[0], **bad}; r[0] = None
        answer["вместе"][key] = r; save(); note("вместе", key, r, bad or "содержимое то же" if r[0] or bad else "не собрался")
    def alone(g, n, k):
        d = W / "one" / f"{g}.{n}.{list(CODE.values()).index(k)}"; d.mkdir(); sh("cp", "-al", one(g, n), d / one(g, n).name); f = d.with_name(d.name + ".img"); r = build(d, f, k); bad = flaws(f, k, d); f.unlink(); shutil.rmtree(d)
        if bad: answer["испорчено, не считаю"][f"{NAME[g]}, {k}, {n}"] = {"байт": r[0], **bad}; note("испорчен", NAME[g], k, n, bad)
        answer["поодиночке"].setdefault(f"{NAME[g]}, {k}", {})[n] = None if bad else r[0]
    for k in kinds:
        if k not in ALONE: [whole(g, k) for g in groups]
    with ThreadPoolExecutor(4) as pool: [f.result() for f in [pool.submit(whole, g, k) for k in kinds if k in ALONE for g in groups]]
    with ThreadPoolExecutor(4) as pool: [f.result() for f in [pool.submit(alone, g, n, k) for k in own for g in groups if g != "X" for n in programs[g]]]
    save(); note("поодиночке готово")

def speed(programs, answer, save):
    """Диагностика: сколько идёт каждая сборка и каждый запуск. Числа в ответ не берутся."""
    owned(IMG); answer["сборка"], answer["запуск"] = {}, []
    for g in "RX":
        for k in CODE.values(): r = answer["сборка"][f"{NAME[g]}, {k}"] = build(SRC / g, IMG / "speed.img", k, 240); save(); note("сборка", NAME[g], k, r)
    few = {g: programs[g] for g in "RV"}; show(few, answer); save(); start(few, few)
    for k in KINDS:
        for g, it in few.items():
            for n, (path, how) in it.items():
                began = time.time(); r = first(k, g, path, how, pages=True, before=True); took = round(time.time() - began, 2); r.pop("страницы", None); answer["запуск"].append([k, NAME[g], n, took, r]); save(); note("запуск", k, NAME[g], n, "всего", took, r)
    calm()

if __name__ == "__main__":
    what, out, seed = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1; answer = {"что": what, "зерно": seed, "машина": sh("bash", "-c", "uname -r; nproc; grep -m1 'model name' /proc/cpuinfo | cut -d: -f2; mkfs.erofs --version 2>&1 | head -1").splitlines()}
    def save(): (out / f"{what}.json").write_text(json.dumps(answer, ensure_ascii=False, separators=(",", ":")).replace("],[", "],\n[") + "\n")
    SRC.mkdir(parents=True, exist_ok=True); note("начало", what, "зерно", seed)
    if what in ("toy", "speed"): programs = toys()
    elif what == "trial": programs = {**commands(["loopcraft", "boxcraft", "soundcraft"]), **releases(["loopcraft", "boxcraft", "soundcraft"])}
    elif what == "place": want = os.environ["GROUPS13"]; programs = {**(commands(CLONES) if set(want) - {"V"} else {}), **(releases(CLONES) if "V" in want else {})}
    elif what == "look": programs = releases(["loopcraft"])
    elif what in ("cli", "mem"): programs = commands(CLONES)
    elif what == "gui": programs = releases(CLONES)
    tidy(); note("программы на месте:", {g: len(v) for g, v in programs.items()})
    if what == "place":
        answer["попутно"] = {f"photocraft-cli {whose}, байт": f.stat().st_size for whose, f in (("издателя", W / "aside/photocraft-cli"), ("наша", SRC / "R/photocraft-cli")) if f.exists()}
        names = "o10-chimera-52354161989", "o10-chimera-b-52359108535"; two = [CACHES / d / "x/обычная/chimera" for d in names]          # с номером прогона: на просьбу «o10-chimera» кеш отдаёт и «o10-chimera-b», и файл сравнился бы сам с собой
        if all(f.exists() for f in two): keys = dict(l.split() for l in (CACHES / "found.txt").read_text().splitlines()); assert len({keys[n] for n in names}) == 2, keys; answer["попутно"]["две сборки химеры"] = {"байт": [f.stat().st_size for f in two], "совпали": digest(two[0]) == digest(two[1]), "кеши": [keys[n] for n in names]}
        kinds = [CODE[c] for c in os.environ["KINDS"]]; place(want, kinds, [CODE[c] for c in os.environ["OWN"]], programs, answer, save)
    elif what == "speed": speed(programs, answer, save)
    elif what == "look":                                                            # тот самый образ, который в пробе вышел испорченным: прежняя настройка и новая
        owned(IMG); EROFS.update({**OLD, "новый тесный": ["-zzstd,level=3", *DENSE]}); f = IMG / "look.img"
        for k in ("прежний тесный", "новый тесный"): answer[k] = {"собран": build(SRC / "V", f, k), "испорчено": flaws(f, k, SRC / "V") or "ничего"}; note(k, answer[k])
    else:
        quick = [k for k in CODE.values() if k != ALONE[0]]          # «тесный, ищет повторы» на случайных байтах игрушки собирается со скоростью 100 МБ в час (первая попытка, 29.12.2026)
        if what == "toy": shake(answer); place("RXV", quick, quick, programs, answer, save)
        if what == "trial": EROFS[TIGHT][0] = "-zzstd,level=3"; place("RV", quick, [PHONE, TIGHT, DWARFS], programs, answer, save)          # слабое сжатие: проверяется цепочка, а не числа
        shown = {g: v for g, v in programs.items() if g != "O"}; show(shown, answer); save(); start(shown, programs)
        feeds = launches(shown, {"toy": 3, "trial": 2, "cli": 7, "gui": 5}[what], seed, answer, save) if what != "mem" else None          # mem — только память: добор кругов, которые сорвались на снятии образа
        if what == "toy":                                                           # приносит ли подача записанные страницы сама по себе
            answer["подача"] = {}
            for k in KINDS:
                calm(); drop(); k == DWARFS and serve("R"); answer["подача"][k] = box.ask(do="feedonly", path=where(k, "R", "walker"), feed=feeds[f"Р, {k}, walker"], rest=1.5)
            calm()
        if what != "gui": memories(shown, {"toy": 1, "trial": 1, "cli": 3, "mem": 3}[what], seed, answer, save)
    save(); note("готово")
