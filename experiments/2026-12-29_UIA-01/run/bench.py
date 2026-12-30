"""УИА-01, на раннере (root): место на разных данных, чтение подряд, запуск программ, память и жизнь по расписанию. python3 -B bench.py trial|launch|life|sets|rivals-a…j|place-НАБОР ПАПКА_ВЫВОДА ЗЕРНО
Контейнер, диски, образы соперников и сами запуски — из ONION-13 (host.py, inner.py): там они проверены игрушкой с известными ответами."""
import json, os, random, re, shutil, signal, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[2]; sys.path.insert(0, str(REPO / "experiments/2026-12-29_ONION-13/run"))
import host as h
from host import sh, note
from verdict import LZMA, MORE, READY          # LZMA — самое сильное сжатие DwarFS; машинный код он, как и среда, пробует преобразовать и берёт, что меньше
UIA, DEEP, SPLIT, EXE = "УИА", "УИА, в глубине", "DwarFS, сам делит по видам", Path("/mnt/uia-target/release/uia")
PHASES, WORKS = ["новая", "знакомая", "остывшая"], ["новое дело, из глубины", "новое дело", "то же дело"]
RIVALS = [h.PLAIN, *READY]; DAYS = [1, 3, 7, 14, 30, 60, 120, 365, 4000]
ASKS, LIFE, LATER = 12, 90, [120, 150, 180, 240, 300, 365]          # просьб в деле; суток жизни по расписанию; сутки, когда среду уже не трогают, а только смотрят на неё
FAIR, FEW = ["-o", f"workers={os.cpu_count()},clone_fd"], "DwarFS, два потока"          # распаковывать DwarFS дают столько же потоков, сколько берёт среда; сам он взял бы два, так и было в ONION-13
BCJ = ["-Xbcj", "x86", "-Xdict-size", "100%"]          # то же у SquashFS: каждый кусок пробуется и с преобразованием машинного кода, и без него
SQUASH, CUT = {}, {}          # образы SquashFS: ни в ONION-13, ни в первых разведках их не было. CUT — образы DwarFS в два шага: вид → окно поиска повторов
def cut(window, bits, *how): return ["cut", f"-W{window}", f"-S{bits}", *how]
TRIED = {"a": {h.DWARFS: [], FEW: [], "-S24 -B128": ["-S24", "-B128"], "-S26 -B64": ["-S26", "-B64"]}, "b": {"-S23 -B256": ["-S23", "-B256"], "-S22 -B512": ["-S22", "-B512"], "-S21 -B1024": ["-S21", "-B1024"], "-S20 -B2048": ["-S20", "-B2048"]},
    "c": {"-S20 -B2048, LZMA": ["-S20", "-B2048", *LZMA], "-S18 -B8192, LZMA": ["-S18", "-B8192", *LZMA], "тесный, lzma": h.EROFS["тесный, lzma"], "тесный, lzma, 256 КиБ": ["-zlzma,level=9", "-C262144", "-Efragments"]},          # последние два — EROFS
    "d": {"SquashFS": ["-comp", "gzip"], "SquashFS, xz, 1 МиБ": ["-comp", "xz", "-b", "1M", *BCJ], "SquashFS, xz, 256 КиБ": ["-comp", "xz", "-b", "256K", *BCJ], "SquashFS, zstd, 1 МиБ": ["-comp", "zstd", "-b", "1M", "-Xcompression-level", "22"]},
    "e": {"-S20 -B2048, LZMA": ["-S20", "-B2048", *LZMA], "тесный, lzma": h.EROFS["тесный, lzma"], "тесный, lzma, 256 КиБ": ["-zlzma,level=9", "-C262144", "-Efragments"]},          # то же, что «c», но без самого долгого вида: ответ нужен раньше
    "f": {"-S20 -B2048, brotli": ["-S20", "-B2048", "-C", "brotli:quality=11:lgwin=20"], "-S21 -B1024, brotli": ["-S21", "-B1024", "-C", "brotli:quality=11:lgwin=21"]},          # разведка соперников, до плана
    # после «e»: LZMA с куском 1 МиБ оказалась у самой границы — значит, надо смотреть куски мельче. DwarFS с умолчаниями здесь — общая точка отсчёта
    "g": {h.DWARFS: [], "512 КиБ, LZMA": cut(12, 19, *LZMA), "256 КиБ, LZMA": cut(12, 18, *LZMA)},
    "h": {h.DWARFS: [], "1 МиБ, LZMA, повторы от 1 КиБ": cut(10, 20, *LZMA), "512 КиБ, LZMA, повторы от 1 КиБ": cut(10, 19, *LZMA)},
    "i": {h.DWARFS: [], "512 КиБ, brotli": cut(12, 19, "-C", "brotli:quality=11:lgwin=19"), "256 КиБ, brotli": cut(12, 18, "-C", "brotli:quality=11:lgwin=18")},
    "j": {h.DWARFS: [], "1 МиБ, LZMA, в два шага": cut(12, 20, *LZMA), "512 КиБ, zstd": cut(12, 19)},
    # поиск повторов от одного КиБ вернул у LZMA по 11–12 МБ («h»); у brotli граница дальше — вдруг пройдёт и с ним
    "k": {h.DWARFS: [], "1 МиБ, brotli, повторы от 1 КиБ": cut(10, 20, "-C", "brotli:quality=11:lgwin=20"), "2 МиБ, brotli, повторы от 1 КиБ": cut(10, 21, "-C", "brotli:quality=11:lgwin=21")}}
SAME = {"DwarFS, brotli, 1 МиБ", "DwarFS, brotli, 512 КиБ", "DwarFS, brotli, 256 КиБ"}          # на программах они больше, чем brotli с мелкими повторами, и нужны только ради скорости запуска; там, где меряется место, их нет
PLAINER = {"без догадок": (256, 180, "file", "blind"), "только вид": (256, 180, "file"), "только соседи": (256, 180, "base", "blind")}          # та же среда без того, что она решает сама: сколько места дают сами догадки
DISK, SHELF = h.W / "uia.img", h.W / "shelf"; WORK, CLEAN, KEPT, COLD = SHELF / "work", SHELF / "clean", SHELF / "kept", SHELF / "cold"
def known(kinds, name):
    """Новые готовые виды: имя → настройки сборщика. «-z…» — образ EROFS, «-comp» — SquashFS, «cut» — DwarFS в два шага, остальное — DwarFS."""
    for n, (k, how) in enumerate(kinds.items(), 1):
        if how and how[0] == "cut": CUT[k] = how[1]; how = ["--change-block-size", *how[2:]]
        if k != h.DWARFS: (h.EROFS if how and how[0].startswith("-z") else SQUASH if how and how[0] == "-comp" else h.LEVEL)[k] = how; h.FOLDER[k] = f"{name}{n}"
known(MORE, "more"); h.LEVEL[SPLIT] = ["--categorize"]; h.FOLDER.update({UIA: "uia", DEEP: "deep"})

BASES = {}
class Refused(Exception):
    """Отказала сама среда: упала, молчит, не поднялась, не сняла папку, не довела работу до конца. Это ответ «нет», а не поломка стенда."""
PATIENCE = 7200          # секунд на одну работу среды. Дольше всех в пробах шла глубина: на 212 МБ Silesia — полторы минуты
def uia(*a): return dear(*a)[0]
def base(src, out, kind):
    """Первый шаг образа в два шага: повторы ищутся по всему набору при больших кусках — так быстро, — а потом готовое режется на мелкие: так советует описание DwarFS, «Virtual Block Size». Одна основа — на все виды с тем же окном поиска."""
    name = "основа " + CUT[kind]; at = out.with_name(name.replace(" ", ""))
    if at not in BASES: h.LEVEL[name] = ["-S26", "-B32", CUT[kind], "-C", "null"]; BASES[at] = h.build(src, at, name); note(name, BASES[at])
    return at
def beside(src, kinds):
    """Во втором шаге mkdwarfs сжимает LZMA и brotli в один поток: в разведках секунд процессора у них столько же, сколько прошло по часам, у brotli — 47 минут на образ. Поэтому такие образы собираются рядом, друг другу они не мешают. Ответ: вид → сборка."""
    slow = [k for k in kinds if k in CUT and any(x.startswith(("lzma", "brotli")) for x in h.LEVEL[k])]; [base(src, image(k), k) for k in slow]
    with ThreadPoolExecutor(4) as pool: return dict(zip(slow, pool.map(lambda k: build(src, image(k), k), slow)))
def build(src, out, kind):
    """Собрать образ любого готового вида. Ответ — байты, секунды, секунды процессора."""
    if kind in CUT: at = base(src, out, kind); made = h.build(at, out, kind); return [made[0], *(round(a + b, 1) for a, b in zip(made[1:], BASES[at][1:]))]          # в цене сборки — оба шага
    if kind not in SQUASH: return h.build(src, out, kind)
    out.unlink(missing_ok=True); began = time.time(); p = subprocess.Popen(["mksquashfs", str(src), str(out), *SQUASH[kind], "-noappend", "-all-root", "-no-xattrs", "-mkfs-time", "0", "-no-progress", "-quiet"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True); err = p.stderr.read(); _, code, use = os.wait4(p.pid, 0); p.returncode = code; assert code == 0, (kind, err[-600:])
    return [out.stat().st_size, round(time.time() - began, 1), round(use.ru_utime + use.ru_stime, 1)]
def raise_squash(dev, at): sh("mount", "-t", "squashfs", "-o", "ro,threads=percpu", dev, at)          # сам он распаковывал бы в один поток; так — по одному на ядро, как у среды
@contextmanager
def opened(image, kind, old=h.opened):
    if kind not in SQUASH:
        with old(image, kind) as at: yield at
        return
    at = h.owned(image.with_name(image.name + ".at")); d = h.attach(image); raise_squash(d, at)
    try: yield at
    finally: h.let_go(at); sh("losetup", "-d", d); at.rmdir()
h.opened = opened          # сверка содержимого (h.flaws) открывает образ через неё
@contextmanager
def reading(kind):
    """Из папки среды не читается, не запускается, контейнер от неё не дождался ответа — это её отказ: перед этим та же программа запустилась копией из памяти, а в замере памяти все разом — с обычного диска. Замолчала посреди чтения — в срок служба снимается, чтение обрывается, и это тоже отказ."""
    ours = kind in (UIA, DEEP); late = threading.Timer(PATIENCE, live.p.kill if ours else print, () if ours else ("долго:", kind)); late.daemon = True; late.start()
    try: yield
    except (OSError, AssertionError) as e:
        if ours: raise Refused(f"из папки не вышло: {type(e).__name__}: {str(e)[:300]}; служба: {'жива' if live and live.p.poll() is None else 'мертва'}{'' if live is None else ', ' + live.log.read_text()[-300:]}") from e
        raise
    finally: late.cancel()
def dear(*a):
    """Одна работа среды и её цена: вывод, секунд, секунд процессора, пик памяти в КБ. Не кончила в срок — отказ; не хватило места на диске — поломка стенда, а не ответ среды."""
    began = time.time(); log = h.W / "uia.err"
    with log.open("w") as err: p = subprocess.Popen([str(EXE), *map(str, a)], stdout=subprocess.PIPE, stderr=err, text=True)
    late = threading.Timer(PATIENCE, p.kill); late.start(); said = p.stdout.read(); _, code, r = os.wait4(p.pid, 0); late.cancel(); p.returncode = os.waitstatus_to_exitcode(code); why = log.read_text()[-500:]
    assert "os error 28" not in why and "ночная работа ждёт" not in said, ("стенд дал среде мало места", a[0], why or said)
    if code: raise Refused(f"{a[0]}: код {p.returncode}: {why or 'не кончила в срок'}")
    return said.strip(), round(time.time() - began, 1), round(r.ru_utime + r.ru_stime, 1), r.ru_maxrss
def intact(store, src):
    """Сверка каждого файла хранилища с исходным, словами среды. Всё, что не «совпало файлов: N», правила читают как «нет», поэтому стенд здесь не падает."""
    try: p = subprocess.run([str(EXE), "check", str(store), str(src)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=PATIENCE)
    except subprocess.TimeoutExpired: return "сверка не кончилась в срок"
    return p.stdout.strip()[-400:] or f"молчит, код {p.returncode}"
def figures(text):
    """«место [0, 1, 2], подъём [3, 4, 5]» → два списка."""
    return [json.loads(x) for x in re.findall(r"\[[^\]]*\]", text)]

class Live:
    """Живая среда: служебный процесс, который показывает хранилище папкой и учится на запусках."""
    def __init__(self, store, name):
        self.at = h.VIEW / name / "R"; self.at.mkdir(parents=True, exist_ok=True); self.log = h.W / "uia.log"; out = h.W / "uia.out"; began = time.perf_counter()
        self.p = subprocess.Popen([str(EXE), "mount", str(store), str(self.at)], stdout=out.open("w"), stderr=self.log.open("a")); self.said = out.open(); self.half = ""
        if self.line(120) != "готово": raise Refused("не поднялась за две минуты: " + self.log.read_text()[-500:])
        self.took = round(time.perf_counter() - began, 4)
    def alive(self):
        if self.p.poll() is not None: raise Refused(f"упала, код {self.p.returncode}: {self.log.read_text()[-500:]}")
    def line(self, wait):
        """Следующая строка среды; None — молчит дольше wait секунд."""
        end = time.time() + wait
        while True:
            self.half += self.said.readline()
            if self.half.endswith("\n"): s, self.half = self.half.strip(), ""; return s
            self.alive()
            if time.time() > end: return None
            time.sleep(0.003)
    def learned(self):
        """Дождаться, пока среда запомнит последний запуск и переложит страницы."""
        s, n = self.line(300), 1
        if not s: raise Refused(f"молчит 300 секунд: {self.log.read_text()[-500:]}")
        while more := self.line(0.3): s, n = more, n + 1          # программа могла открыть себя дважды
        assert s.startswith("выучил"), s; place, lift = figures(s); return {"строк": n, "касаний": int(re.search(r"касаний (\d+)", s)[1]), "ступень": int(re.search(r"ступень (\d+)", s)[1]), "место, байт": place, "подъём, мкс": lift}
    def quiet(self, still, limit):
        """Дождаться, пока среда не доучит всё, что накопилось: still секунд без новых строк. Ответ: сколько уроков и успела ли."""
        n, end = 0, time.time() + limit
        while time.time() < end:
            if self.line(still) is None: return [n, True]
            n += 1
        return [n, False]
    def memory(self):
        self.alive(); t = Path(f"/proc/{self.p.pid}/status").read_text(); return [int(re.search(rf"^{k}:\s+(\d+)", t, re.M)[1]) for k in ("VmRSS", "VmHWM")]
    def work(self):
        """Сколько секунд процессора служебный процесс истратил с начала."""
        self.alive(); t = Path(f"/proc/{self.p.pid}/stat").read_text().rsplit(")", 1)[1].split(); return round((int(t[11]) + int(t[12])) / os.sysconf("SC_CLK_TCK"), 2)
    def stop(self):
        self.p.send_signal(signal.SIGTERM)
        try: code = self.p.wait(180)
        except subprocess.TimeoutExpired: code = "нет"
        if code != 0: raise Refused(f"не сняла папку, код {code}: {self.log.read_text()[-500:]}")
live = None
def calm():
    global live
    h.calm()
    if live: was, live = live, None; was.stop()
def up(kind):
    """Поднять служебный процесс, если виду он нужен. Ответ: сколько секунд прошло, пока папка появилась."""
    global live
    calm(); began = time.perf_counter()
    if kind in (UIA, DEEP): live = Live(WORK if kind == UIA else SHELF / "deep", h.FOLDER[kind]); return live.took
    if kind not in h.LEVEL and kind != h.TIDY: return 0
    at = h.VIEW / h.FOLDER[kind] / "R"; h.daemon = (h.raise_dwarfs(h.STORE / f"R.{h.FOLDER[kind]}", at, () if kind == FEW else [*FAIR, *(h.TIDYING if kind == h.TIDY else ())]), at); return round(time.perf_counter() - began, 4)
def renew(): calm(); copy(CLEAN, WORK)
def taken(d=WORK): return sum(p.stat().st_blocks * 512 for p in d.iterdir())
def night(days):
    """Ночь: среда наводит порядок. Ответ: секунд, секунд процессора, пик памяти КБ и сколько места она занимала в худший миг: новое укладывается раньше, чем освобождается старое."""
    top, over = [taken()], threading.Event()
    def look():
        while not over.wait(0.05):
            try: top[0] = max(top[0], taken())
            except FileNotFoundError: pass          # журнал как раз переписывался
    t = threading.Thread(target=look); t.start()
    try: _, *price = dear("tick", WORK, days)
    finally: over.set(); t.join()
    return [*price, top[0]]
def copy(a, b): shutil.rmtree(b, ignore_errors=True); sh("cp", "-a", "--sparse=always", a, b); sh("sync")
def image(kind): return h.IMG / f"R.{h.FOLDER[kind]}"

def asks(n):
    """Дело — первые просьбы из списка ONION-10: каждый инструмент программы без параметров. Там на все был ответ."""
    d = json.loads((REPO / f"experiments/2026-12-28_ONION-10/run/ask/{n}.json").read_text())["разговоры"][0]; return [x[0] for x in d["просьбы"][:ASKS]]
class Room(h.Box):
    def __init__(self): self.p = subprocess.Popen(["docker", "exec", "-i", "box", "python3", "-B", "-u", "/e/2026-12-29_UIA-01/run/inside.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
def programs(names):
    """Р — восемнадцать готовых программ ONION-10; слова запуска — оттуда же."""
    (h.SRC / "R").mkdir(parents=True); [shutil.copy2(h.CACHES / f"o10-{n}/p/{n}-cli", h.SRC / "R" / f"{n}-cli") for n in names]; h.tidy(); return {n: (f"{n}-cli", h.words(n)) for n in names}

def lay_out(src, kinds, answer):
    """Готовые образы и хранилища (h.IMG/R.*) — на диски с одинаковым окном чтения. Обычные файлы и образы DwarFS лежат на одном разделе, у «телефона» и «тесного» — свои устройства, у хранилищ — раздел, куда среда может писать."""
    ours, theirs = [k for k in kinds if k in (UIA, DEEP)], [k for k in kinds if k in h.LEVEL]; every = sum(1 for _ in src.rglob("*")); h.STORE.mkdir(exist_ok=True); SHELF.mkdir()
    size = h.weight(src) + sum(image(k).stat().st_size for k in theirs) + 4096 * every; disk = h.W / "store.img"; sh("fallocate", "-l", int(size * 1.1) + (256 << 20), disk); sh("mkfs.ext4", "-q", "-O", "^has_journal", "-m", "0", "-N", 2 * every + 1000, disk)
    d = h.attach(disk, True); sh("mount", "-o", "noatime", d, h.STORE); (h.STORE / "plain").mkdir(); sh("cp", "-a", src, h.STORE / "plain/R")
    for k in theirs: to = h.STORE / image(k).name; shutil.copy2(image(k), to); to.chmod(0o644)
    sh("sync"); sh("umount", h.STORE); sh("losetup", "-d", d); d = h.attach(disk); sh("mount", "-o", "ro,noatime", d, h.STORE); (h.VIEW / "plain").mkdir(exist_ok=True); sh("mount", "--bind", h.STORE / "plain", h.VIEW / "plain")
    for k in kinds: at = h.VIEW / h.FOLDER[k] / "R"; at.exists() or at.mkdir(parents=True)
    for k in (h.PLAIN, h.TIDY, *theirs): h.LOOP[k, "R"] = d
    for k in theirs: shutil.chown(h.VIEW / h.FOLDER[k] / "R", "dwarf", "dwarf")
    for k in kinds:
        if k not in h.EROFS and k not in SQUASH: continue
        own, at = h.attach(image(k)), h.VIEW / h.FOLDER[k] / "R"; h.LOOP[k, "R"] = own
        if k in SQUASH: raise_squash(own, at)
        else: sh("mount", "-t", "erofs", "-o", "ro", own, at)
    sh("fallocate", "-l", 4 * sum(taken(image(k)) for k in ours) + (2 << 30), DISK); sh("mkfs.ext4", "-q", "-m", "0", DISK); d = h.attach(DISK, True); sh("mount", "-o", "noatime", d, SHELF)
    for k in ours: h.LOOP[k, "R"] = d; sh("cp", "-a", "--sparse=always", image(k), CLEAN if k == UIA else SHELF / "deep")
    if ours: renew()
    answer["мимо кеша"] = sh("losetup", "-n", "-O", "NAME,DIO"); answer["окно упреждения, КБ: само и наше"] = {x: [h.WINDOW[x], h.ahead(x)] for x in sorted(set(h.LOOP.values()))}; answer["диск отдаёт подряд, МБ/с"] = h.pace(h.LOOP[h.PLAIN, "R"])

def show(kinds, answer, ours=(UIA,)):
    """Собрать соперников и хранилище, разложить и проверить, что отовсюду читается одно и то же. В разведке соперников своей среды нет: ours пуст."""
    src = h.SRC / "R"; h.owned(h.IMG); answer["образы"] = {}; done = beside(src, kinds)
    for k in kinds:
        if k == FEW: shutil.copy2(image(h.DWARFS), image(k))
        elif k in h.LEVEL or k in h.EROFS or k in SQUASH: answer["образы"][k] = done.get(k) or build(src, image(k), k); note("образ", k, answer["образы"][k])
    for k in ours: _, took, work, most = dear("pack", image(k), src); answer["образы"][k] = [taken(image(k)), took, work, most]; note("образ", k, answer["образы"][k])
    lay_out(src, [*kinds, *ours], answer); want = h.prints(src)
    for k in (*kinds, *ours):
        up(k)
        with reading(k): same = h.prints(h.VIEW / h.FOLDER[k] / "R") == want
        assert same or k in ours, k
        if k in ours: answer["сверки"] = [["показана папкой", f"совпало файлов: {len(want)}" if same else "из папки читается не то"]]          # чужие байты у среды — ответ «нет», а не остановка
    if ours: renew(); answer["сверки"].append(["уложено", intact(WORK, src)])
    note("разложено", answer.get("сверки", "файлы те же"))

# ---------- запуск ----------
def launch_one(kind, path, how, feed=None, keep=False):
    """Первый запуск: всё забыто, системные файлы подняты запуском копии из памяти, файл программы холодный. Потом повторный.
    feed — запись прошлого запуска, её подаёт системе стенд; keep — записать, что подняло этот запуск, для следующего."""
    calm(); h.drop(); took = up(kind)
    h.box.ask(do="launch", path=f"/run13/warm/R/{path}", words=how); a = h.read(kind, "R")
    with reading(kind): r = h.box.ask(do="launch", path=h.where(kind, "R", path), words=how, **({"feed": feed} if feed else {}))
    mb = round((h.read(kind, "R") - a) / 1e6, 2); extra = {}
    if live: extra["память сразу, КБ"] = live.memory(); extra["процессор: до ответа и с уроком, с"] = [live.work()]; extra["урок"] = live.learned(); extra["процессор: до ответа и с уроком, с"].append(live.work())
    with reading(kind): s = h.box.ask(do="launch", path=h.where(kind, "R", path), words=how, **({"pages": True} if keep else {}))
    if live: live.learned(); extra["память потом, КБ"] = live.memory()
    sec = lambda x, k="ответ, с": None if x.get(k) is None else round(x[k], 5); return [sec(r), sec(r, "инструменты, с"), mb, sec(s), took], extra, s.get("страницы")

def rivals(them, kinds, rounds, seed, answer, save):
    """Разведка соперников, до плана: первый и повторный запуск каждой программы, сперва сам по себе, потом с записью прошлого запуска. Своей среды здесь нет."""
    rng = random.Random(seed); answer["строка"] = "круг, рука, вид, программа, ответ с, инструменты с, МБ с диска, повторный с, подъём папки с"; rows = answer["запуски"] = []; feeds = {}
    for turn in range(1, rounds + 1):
        for arm in ("сам", "с записью"):
            order = [(k, n) for k in kinds for n in them]; rng.shuffle(order)
            for k, n in order:
                row, _, pages = launch_one(k, *them[n], feed=feeds[k, n] if arm == "с записью" else None, keep=arm == "сам"); rows.append([turn, arm, k, n, *row])
                if pages: feeds[k, n] = pages
            calm(); save(); note("круг", turn, arm, "готово")
def work_one(kind, path, how, plan):
    """То же, но программа не только здоровается, а делает дело. Копия из памяти сперва делает его же: системные файлы подняты."""
    calm(); h.drop(); took = up(kind); q = {"do": "work", "words": how, "asks": plan}
    h.box.ask(wait=900, path=f"/run13/warm/R/{path}", **q); a = h.read(kind, "R")
    with reading(kind): r = h.box.ask(wait=900, path=h.where(kind, "R", path), **q)
    mb = round((h.read(kind, "R") - a) / 1e6, 2); lesson = live.learned() if live else None
    return [*(None if r.get(k) is None else round(r[k], 5) for k in ("ответ, с", "последний ответ, с")), mb, r["ответила раз"], took], lesson

def launches(them, kinds, rounds, seed, answer, save):
    """Круг: новая среда — все программы по разу; ночь; ещё по разу; потом «прошло столько-то суток» и снова по разу; потом дело, которого среда не видела, — из глубины; то же дело в среде, где программы знакомы, а ничего ещё не остыло; и ещё раз оно же.
    У знакомой программы у соперников есть и вторая рука: то же преимущество, что у среды, — запись прошлого запуска. От состояния среды соперники не зависят, поэтому рядом с остывшей идёт только обычный диск."""
    rng = random.Random(seed); answer["строка"] = "круг, состояние, вид, программа, ответ с, инструменты с, МБ с диска, повторный с, подъём папки с"; rows = answer["запуски"] = []; more = answer["среда"] = []; answer["место среды, байт"] = []; nights = answer["первая ночь: секунд, секунд процессора, пик памяти КБ"] = []
    answer["строка дела"] = "круг, состояние, вид, программа, приветствие с, последний ответ с, МБ с диска, ответила раз, подъём папки с"; works = answer["дела"] = []; plans = {n: asks(n) for n in them}
    arms = {"новая": [(k, "") for k in (*kinds, UIA)], "знакомая": [(k, a) for k in kinds for a in (("",) if k == h.PHONE else ("", ", с записью"))] + [(UIA, "")], "остывшая": [(h.PLAIN, ""), (UIA, "")]}
    for turn in range(1, rounds + 1):
        renew(); places, feeds = {"до запусков": taken()}, {}
        for phase in PHASES:
            if phase == "знакомая": *price, top = night(1); nights.append(price); places["посреди первой ночи"], places["после ночи"] = top, taken()
            if phase == "остывшая":
                copy(WORK, KEPT)
                if turn == 1:          # остывает среда один раз на раннере: это долго; остальные круги начинают с её копии
                    tops = []
                    for days in DAYS: tops.append(night(days)[3]); places[f"прошло суток: {days}"] = taken()
                    places["посреди ночи, самое большее, пока остывала"] = max(tops)
                    copy(WORK, COLD)
                else: copy(COLD, WORK)
            order = [(k, n, arm) for k, arm in arms[phase] for n in them]; rng.shuffle(order)
            for k, n, arm in order:
                row, extra, pages = launch_one(k, *them[n], feed=feeds[k, n] if arm else None, keep=phase == "новая" and k not in (UIA, h.PHONE)); rows.append([turn, phase, k + arm, n, *row])
                if pages: feeds[k, n] = pages
                if extra: more.append([turn, phase, n, extra])
            calm(); places[phase] = taken(); save(); note("круг", turn, phase, "готово")
        for phase, by in zip(WORKS, ([UIA], [*kinds, UIA], [UIA])):
            if phase == "новое дело": answer["сверки"].append([f"круг {turn}, остывшая", intact(WORK, h.SRC / "R")]); copy(KEPT, WORK)
            order = [(k, n) for k in by for n in them]; rng.shuffle(order)
            for k, n in order:
                row, lesson = work_one(k, *them[n], plans[n]); works.append([turn, phase, k, n, *row])
                if lesson: more.append([turn, phase, n, {"урок": lesson}])
            calm(); places[phase] = taken(); save(); note("круг", turn, phase, "готово")
        answer["сверки"].append([f"круг {turn}, знакомая", intact(WORK, h.SRC / "R")]); answer["место среды, байт"].append(places); save()

# ---------- жизнь ----------
def schedule(names, seed, days):
    """Кто в какие сутки запускается: двое каждый день, четверо раз в неделю, четверо раз в месяц, пятеро однажды, остальные ни разу. Кто есть кто, решает зерно."""
    order = sorted(names); random.Random(seed).shuffle(order); part = lambda a, b: list(enumerate(order[a:b]))
    return {**{n: list(range(1, days + 1)) for _, n in part(0, 2)}, **{n: list(range(1 + i, days + 1, 7)) for i, n in part(2, 6)}, **{n: list(range(2 + 3 * i, days + 1, 30)) for i, n in part(6, 10)}, **{n: [3 + i] for i, n in part(10, 15)}, **{n: [] for _, n in part(15, None)}}
def life(them, seed, days, later, answer, save):
    """Среда живёт по расписанию: часы у неё спешат, остальное настоящее. Каждый запуск холодный, рядом — он же с обычного диска. Ночью среда наводит порядок. Потом её не трогают."""
    rng = random.Random(seed); plan = answer["расписание"] = schedule(them, seed, days); rows = answer["жизнь"] = []; answer["строка жизни"] = "сутки, программа, вид, ответ с, МБ с диска"; places = answer["место по суткам"] = []; answer["строка места"] = "сутки, байт до ночи, байт после, порядок наводился: секунд, секунд процессора, пик памяти КБ, байт посреди ночи — самое большее"; more = answer["уроки"] = []
    renew()
    for day in [*range(1, days + 1), *later]:
        os.environ["UIA_DAYS"] = str(day); today = [n for n in them if day in plan[n]]; rng.shuffle(today)
        for n in today:
            for k in rng.sample([h.PLAIN, UIA], 2):
                row, extra, _ = launch_one(k, *them[n]); rows.append([day, n, k, row[0], row[2]])
                if extra: more.append([day, n, extra["урок"]["ступень"], extra["урок"]["место, байт"], extra["урок"]["подъём, мкс"]])
        calm(); before = taken(); price = night(0); places.append([day, before, taken(), *price]); save()
        if day in (1, days) or day % 10 == 0: answer.setdefault("устройство", {})[day] = uia("show", WORK).splitlines(); note("сутки", day, places[-1])
    os.environ.pop("UIA_DAYS"); answer["сверки"].append(["прожито", intact(WORK, h.SRC / "R")]); save()

def crowds(them, kinds, rounds, seed, answer, save):
    """Память: все программы разом, запущены и ждут. Среде они к этому времени знакомы. Способы — как в ONION-13: сумма долей со служебным процессом и убыль свободной памяти."""
    rng = random.Random(seed * 1000 + 1); rows = answer["память"] = []; gather = lambda k: h.box.ask(do="gather", programs=[[h.where(k, "R", p), how] for p, how in them.values()], rest=10, wait=1500)
    up(h.PLAIN); mute = gather(h.PLAIN)["не ответили"]; h.box.ask(do="scatter"); assert len(mute) <= 3, ("с обычного диска не отвечают", mute)          # вхолостую: не поднимутся все разом с обычного диска — сломан стенд, а не среда
    for turn in range(1, rounds + 1):
        every = [*kinds, h.TIDY, UIA]; rng.shuffle(every)
        for k in every:
            calm(); a = h.free(); up(k)
            with reading(k): r = gather(k)
            p = live.p if live else h.daemon[0] if h.daemon else None; live and live.alive()
            own = next(int(l.split()[1]) for l in Path(f"/proc/{p.pid}/smaps_rollup").read_text().splitlines() if l.startswith("Pss:")) if p else 0
            b = h.free(); h.box.ask(do="scatter"); rows.append({"круг": turn, "вид": k, "доли, КБ": r["КБ"]["Pss"], "служебный процесс, КБ": own, "убыло свободной, КБ": a - b, "не ответили": r["не ответили"]}); save()
        note("память, круг", turn, "готово")
    calm()

# ---------- чтение подряд ----------
def stream(at, names):
    """Прочесть файлы подряд, один за другим, по мегабайту. Ответ: байт, секунд."""
    room, n, began = bytearray(1 << 20), 0, time.perf_counter()
    for name in names:
        with open(at / name, "rb", buffering=0) as f:
            while k := f.readinto(room): n += k
    return [n, round(time.perf_counter() - began, 3)]
def readings(src, kinds, turns, seed, answer, save):
    """Каждый заход: всё забыто, папка поднята заново. Среда между заходами доучивается, поэтому первый заход у неё «новый», третий и дальше — «знакомые»."""
    rng = random.Random(seed); names = [p.relative_to(src) for p in h.files(src)]; rows = answer["чтение подряд"] = []; answer["строка чтения"] = "заход, вид, байт, секунд, МБ с диска, [уроков, успела ли], память среды КБ: сейчас и пик"
    for turn in range(1, turns + 1):
        every = kinds[:]; rng.shuffle(every)
        for k in every:
            calm(); h.drop(); up(k); a = h.read(k, "R")
            with reading(k): n, took = stream(h.VIEW / h.FOLDER[k] / "R", names)
            rows.append([turn, k, n, took, round((h.read(k, "R") - a) / 1e6, 1), *((live.quiet(5, 300), live.memory()) if live else (None, None))]); save()
        note("чтение, заход", turn, [r[1:4] for r in rows if r[0] == turn])
    calm()

def poke(at, places):
    """Прочесть по одной странице из названных мест, каждый раз открывая файл заново. Ответ: миллисекунды."""
    took = []
    for name, off in places:
        began = time.perf_counter()
        with open(at / name, "rb", buffering=0) as f: os.pread(f.fileno(), 4096, off)
        took.append(round((time.perf_counter() - began) * 1000, 3))
    return took
def pokes(src, kinds, turns, count, seed, answer, save):
    """Доступ вразброс: одни и те же случайные страницы, крупным файлам — по весу. Перед каждым заходом всё забыто. Среда учится только на втором чтении, поэтому первые два захода у неё «новые», третий — «знакомый»."""
    rng = random.Random(seed * 1000 + 2); all_ = h.files(src); sizes = [p.stat().st_size for p in all_]; rows = answer["чтение вразброс"] = []; answer["строка вразброс"] = "заход, вид, мс: середина, девять из десяти быстрее, худшая, МБ с диска"
    places = [(p.relative_to(src), rng.randrange((p.stat().st_size + 4095) // 4096) * 4096) for p in rng.choices(all_, sizes, k=count)]
    for turn in range(1, turns + 1):
        every = kinds[:]; rng.shuffle(every)
        for k in every:
            calm(); h.drop(); up(k); a = h.read(k, "R")
            with reading(k): took = sorted(poke(h.VIEW / h.FOLDER[k] / "R", places))
            rows.append([turn, k, took[count // 2], took[count * 9 // 10], took[-1], round((h.read(k, "R") - a) / 1e6, 1)])
            if live: live.quiet(5, 300)
            save()
        note("вразброс, заход", turn, [r[1:4] for r in rows if r[0] == turn])
    calm()

# ---------- место ----------
SUMS = {k: v["взято"] for k, v in json.loads((REPO / "gha_out/uia_sets/answer.json").read_text()).items() if isinstance(v, dict) and "взято" in v}          # что и каким скачано в разведке, до плана
def fetch(url, to):
    sh("curl", "-fsSL", "--retry", "3", "-m", "1800", "-o", to, url); return {"адрес": url, "байт": to.stat().st_size, "sha256": h.digest(to)}
def dataset(name, answer):
    """Наборы данных. Настройка среды подбиралась на Silesia, весах SmolLM2-135M и пяти программах из О; остальные наборы она видит впервые."""
    d = h.SRC / name; d.mkdir(parents=True); t = h.W / "take"
    if name == "programs": [shutil.copy2(h.CACHES / f"o10-{n}/p/{n}-cli", d / f"{n}-cli") for n in h.CLONES]
    elif name == "releases": h.releases(h.CLONES); d.rmdir(); (h.SRC / "V").rename(d)
    elif name == "silesia": answer["взято"] = fetch("https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip", t); sh("unzip", "-q", t, "-d", d)
    elif name == "text": answer["взято"] = fetch("https://mattmahoney.net/dc/enwik8.zip", t); sh("unzip", "-q", t, "-d", d)
    elif name == "sources": answer["взято"] = fetch("https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.12.tar.xz", t); sh("tar", "xJf", t, "-C", d, "--no-same-owner")
    elif name == "weights": answer["взято"] = fetch("https://huggingface.co/Qwen/Qwen3-0.6B/resolve/main/model.safetensors", d / "model.safetensors")
    elif name == "weights8": answer["взято"] = fetch("https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf", d / "model.gguf")
    elif name == "system":
        whole = SUMS.get(name, "python:3.13"); sh("docker", "pull", "-q", whole); answer["взято"] = sh("docker", "inspect", "--format", "{{index .RepoDigests 0}}", whole); c = sh("docker", "create", whole); sh("bash", "-c", f"set -o pipefail; docker export {c} | tar x -C {d} --no-same-owner --exclude='dev/*'")
        for p in sorted(d.rglob("*"), reverse=True): p.is_symlink() or p.is_dir() or p.is_file() or p.unlink()
    else: raise SystemExit("нет такого набора: " + name)
    assert answer.get("взято") == SUMS.get(name, answer.get("взято")), ("набор уже не тот", name, answer["взято"]); t.unlink(missing_ok=True); h.tidy(); return d
def place(d, answer, save):
    """Место каждого вида; содержимое каждого сверено с исходным до байта, иначе размер не считается. Потом чтение подряд из тех, что смонтированы."""
    h.owned(h.IMG); answer["как есть, байт"], answer["файлов"], answer["место"], answer["сверки"] = h.weight(d), len(h.files(d)), {}, []; note(d.name, answer["как есть, байт"], "файлов", answer["файлов"]); keep = [h.PHONE, h.DWARFS, *(k for k in MORE if k not in SAME)]
    def put(k, size, began): answer["место"][k] = [size, round(time.time() - began, 1)]; save(); note(k, answer["место"][k])
    def fits(k, store, size):
        """Размер хранилища, если содержимое то же; иначе размера нет."""
        said = intact(store, d); answer["сверки"].append([k, said]); return size if said == f"совпало файлов: {answer['файлов']}" else None
    for k in (UIA, DEEP):
        if k == DEEP: copy(image(UIA), image(k))
        said, took, work, most = dear("pack", image(k), d) if k == UIA else dear("tick", image(k), DAYS[-1]); answer.setdefault("цена порядка: секунд процессора, пик памяти КБ", {})[k] = [work, most]; answer["место"][k] = [fits(k, image(k), taken(image(k))), took]; answer.setdefault("промах, мкс", {})[k] = json.loads(uia("miss", image(k), 200)); answer.setdefault("устройство", {})[k] = uia("show", image(k)).splitlines(); save(); note(k, answer["место"][k])
    own = d.name == "releases"          # выпуски велики, а готовые виды на них измерены в ONION-13: здесь только сверка с двумя из них
    for k, how in () if own else PLAINER.items():
        f = h.IMG / "plainer"; began = time.time(); r = json.loads(uia("pack", f, d, *how)); took = round(time.time() - began, 1); answer["место"][f"{UIA}, {k}"] = [fits(f"{UIA}, {k}", f, r["place"]), took]; shutil.rmtree(f); save(); note(k, r["place"], took)
    those = (h.DWARFS, "DwarFS, ищет повторы везде") if own else (*(k for k in h.LEVEL if k not in SAME), h.PHONE, *(k for k in keep if k not in (h.PHONE, *h.LEVEL))); done = beside(d, those)
    for k in those:
        f = image(k) if k in keep else h.IMG / "x"; size, took, _ = done.get(k) or build(d, f, k); bad = h.flaws(f, k, d); answer["место"][k] = [None if bad else size, took]; save(); note(k, answer["место"][k])
        if bad: answer.setdefault("испорчено, не считаю", {})[k] = bad
        if k not in keep: f.unlink()
    both = {} if own else {k: (time.time(), subprocess.Popen(["bash", "-c", f"set -o pipefail; tar cf - --sort=name -C {d} . | {c} | wc -c"], stdout=subprocess.PIPE, text=True)) for k, c in (("xz -9e одним куском", "xz -9e -T1"), ("zstd -22, окно 2 ГБ, одним куском", "zstd -q --ultra -22 --long=31 -T1"))}          # оба в один поток и потому рядом
    for k, (began, p) in both.items(): said, _ = p.communicate(); assert p.returncode == 0, k; put(k, int(said), began)
    kinds = [h.PLAIN, *(k for k in keep if answer["место"].get(k, [None])[0]), UIA, DEEP]; lay_out(d, kinds, answer); pokes(d, kinds, 3, 200, answer["зерно"], answer, save); renew(); copy(image(DEEP), SHELF / "deep"); readings(d, kinds, 3, answer["зерно"], answer, save)
    want = h.prints(d); up(UIA)
    with reading(UIA): same = h.prints(live.at) == want
    answer["сверки"].append(["показана папкой, после чтений", f"совпало файлов: {answer['файлов']}" if same else "из папки читается не то"]); calm(); answer["сверки"] += [["после чтений", intact(WORK, d)], ["в глубине, после чтений", intact(SHELF / "deep", d)]]; answer["место после чтений, байт"] = {UIA: taken(), DEEP: taken(SHELF / "deep")}

if __name__ == "__main__":
    what, out, seed = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]); answer = {"что": what, "зерно": seed, "машина": sh("bash", "-c", "uname -r; nproc; grep -m1 'model name' /proc/cpuinfo | cut -d: -f2").splitlines(), "среда собрана из": sh("git", "-c", "safe.directory=*", "-C", REPO, "rev-parse", "HEAD:uia/store")}
    def save(): (out / "answer.json").write_text(json.dumps(answer, ensure_ascii=False, separators=(",", ":")).replace("],[", "],\n[") + "\n")
    h.SRC.mkdir(parents=True, exist_ok=True); note("начало", what, "зерно", seed); os.close(os.open("/dev/fuse", os.O_RDWR))          # без FUSE папку не показать никому: это поломка раннера, а не отказ среды
    try:
        if what == "sets":
            for x in ("text", "sources", "weights", "weights8", "system", "releases"):
                began = time.time(); took = {}; d = dataset(x, took); answer[x] = {"байт": h.weight(d), "файлов": len(h.files(d)), **took, "секунд": round(time.time() - began, 1)}; note(x, answer[x]); shutil.rmtree(d); save()
        elif what.startswith("place-"): place(dataset(what[6:], answer), answer, save)
        elif what == "rivals":          # до плана: какой DwarFS с мелким куском занимает меньше всего; повторы он ищет по всему набору, как и среда
            d = dataset("programs", answer); h.owned(h.IMG); answer["место"] = {}
            for k in ("-S20 -B64", "-S20 -B2048", "-S20 -B2048 -W11", "-S20 -B2048 -W10", "-S21 -B1024", "-S22 -B512", "-S20 -B2048 -C lzma:level=9", "-S23 -B256"):
                h.LEVEL[k] = k.split(); f = h.IMG / "x"; answer["место"][k] = h.build(d, f, k); bad = h.flaws(f, k, d); f.unlink(); assert not bad, (k, bad); note(k, answer["место"][k]); save()
        elif what.startswith("rivals-"):
            more = TRIED[what[7:]]; known(more, "tried"); kinds = [h.PLAIN, *more]
            them = programs(h.CLONES); show(kinds, answer, ()); save(); h.start("R", {"R": them}); h.box.p.stdin.close(); h.box = Room(); rivals(them, kinds, 3, seed, answer, save)
        elif what == "life": them = programs(h.CLONES); show([h.PLAIN], answer); save(); h.start("R", {"R": them}); h.box.p.stdin.close(); h.box = Room(); life(them, seed, LIFE, LATER, answer, save)
        else:
            trial = what == "trial"; kinds = RIVALS
            them = programs(["loopcraft", "boxcraft", "soundcraft"] if trial else h.CLONES); show(kinds, answer); save(); h.start("R", {"R": them}); h.box.p.stdin.close(); h.box = Room(); launches(them, kinds, 1 if trial else 5, seed, answer, save); crowds(them, kinds, 1 if trial else 3, seed, answer, save)
            if trial: readings(h.SRC / "R", [*kinds, UIA], 3, seed, answer, save); life(them, seed, 10, [50, 400], answer, save)
        calm(); note("готово")
    except Refused as e: answer["отказ среды"] = str(e)[:900]; note("отказ среды:", e); raise
    finally: answer["жалобы среды"] = (h.W / "uia.log").read_text()[-2000:] if (h.W / "uia.log").exists() else ""; save()          # что служебный процесс писал об ошибках; пусто — ничего
