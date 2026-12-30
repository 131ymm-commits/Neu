"""УИА-01, на раннере (root): место на разных данных, чтение подряд, запуск программ и память. python3 -B bench.py trial|launch|place-НАБОР ПАПКА_ВЫВОДА ЗЕРНО
Контейнер, диски, образы соперников и сами запуски — из ONION-13 (host.py, inner.py): там они проверены игрушкой с известными ответами."""
import json, os, random, re, shutil, signal, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[2]; sys.path.insert(0, str(REPO / "experiments/2026-12-29_ONION-13/run"))
import host as h
from host import sh, note
UIA, AWAY, SMALL, EXE = "УИА", "УИА, склад", "DwarFS, кусок 1 МиБ", Path("/mnt/uia-target/release/uia"); PHASES = ["новая", "знакомая", "остывшая"]; WORKS = ["новое дело", "то же дело"]
RIVALS = [h.PLAIN, h.PHONE, h.TIGHT, h.DWARFS, SMALL]; DAYS = [1, 3, 7, 14, 30, 60, 120, 365, 4000]
ASKS = 12; STORE_AWAY = (4096, 3650, "near");
PLAINER = {"без догадок": (256, 180, "file", "blind"), "только вид": (256, 180, "file"), "только соседи": (256, 180, "base", "blind")}          # та же среда без того, что она решает сама: сколько места дают сами догадки
DISK, SHELF = h.W / "uia.img", h.W / "shelf"; WORK, CLEAN = SHELF / "work", SHELF / "clean"
h.LEVEL[SMALL] = ["-S20", "-B64"]; h.FOLDER.update({UIA: "uia", AWAY: "away", SMALL: "dwarfs1"})
TRIES = {"DwarFS, кусок 1 МиБ, LZMA": ["-S20", "-B64", "-C", "lzma:level=9"], "DwarFS, кусок 256 КиБ": ["-S18", "-B256"]}          # только в пробе: выбрать сопернику лучшую настройку

def uia(*a): return sh(EXE, *a)
def figures(text):
    """«место [0, 1, 2], подъём [3, 4, 5]» → два списка."""
    return [json.loads(x) for x in re.findall(r"\[[^\]]*\]", text)]

class Live:
    """Живая среда: служебный процесс, который показывает хранилище папкой и учится на запусках."""
    def __init__(self, store, name):
        self.at = h.VIEW / name / "R"; self.at.mkdir(parents=True, exist_ok=True); self.log = h.W / "uia.log"; out = h.W / "uia.out"; began = time.perf_counter()
        self.p = subprocess.Popen([str(EXE), "mount", str(store), str(self.at)], stdout=out.open("w"), stderr=self.log.open("a")); self.said = out.open(); self.half = ""
        assert self.line(120) == "готово", "среда не поднялась"; self.took = round(time.perf_counter() - began, 4)
    def line(self, wait):
        """Следующая строка среды; None — молчит дольше wait секунд."""
        end = time.time() + wait
        while True:
            self.half += self.said.readline()
            if self.half.endswith("\n"): s, self.half = self.half.strip(), ""; return s
            assert self.p.poll() is None, ("среда упала", self.log.read_text()[-500:])
            if time.time() > end: return None
            time.sleep(0.003)
    def learned(self):
        """Дождаться, пока среда запомнит последний запуск и переложит страницы."""
        s, n = self.line(300), 1; assert s, ("среда молчит", self.log.read_text()[-500:])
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
        t = Path(f"/proc/{self.p.pid}/status").read_text(); return [int(re.search(rf"^{k}:\s+(\d+)", t, re.M)[1]) for k in ("VmRSS", "VmHWM")]
    def stop(self): self.p.send_signal(signal.SIGTERM); assert self.p.wait(180) == 0, "среда не сняла папку"
live = None
def calm():
    global live
    h.calm()
    if live: live.stop(); live = None
def up(kind):
    """Поднять служебный процесс, если виду он нужен. Ответ: сколько секунд прошло, пока папка появилась."""
    global live
    calm(); began = time.perf_counter()
    if kind in (UIA, AWAY): live = Live(WORK if kind == UIA else SHELF / "away", h.FOLDER[kind]); return live.took
    if kind not in h.LEVEL and kind != h.TIDY: return 0
    at = h.VIEW / h.FOLDER[kind] / "R"; h.daemon = (h.raise_dwarfs(h.STORE / f"R.{h.FOLDER[kind]}", at, h.TIDYING if kind == h.TIDY else ()), at); return round(time.perf_counter() - began, 4)
def renew(): calm(); shutil.rmtree(WORK, ignore_errors=True); sh("cp", "-a", "--sparse=always", CLEAN, WORK); sh("sync")
def taken(d=WORK): return sum(p.stat().st_blocks * 512 for p in d.iterdir())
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
    ours, theirs = [k for k in kinds if k in (UIA, AWAY)], [k for k in kinds if k in h.LEVEL]; every = sum(1 for _ in src.rglob("*")); h.STORE.mkdir(exist_ok=True); SHELF.mkdir()
    size = h.weight(src) + sum(image(k).stat().st_size for k in theirs) + 4096 * every; disk = h.W / "store.img"; sh("fallocate", "-l", int(size * 1.1) + (256 << 20), disk); sh("mkfs.ext4", "-q", "-O", "^has_journal", "-m", "0", "-N", 2 * every + 1000, disk)
    d = h.attach(disk, True); sh("mount", "-o", "noatime", d, h.STORE); (h.STORE / "plain").mkdir(); sh("cp", "-a", src, h.STORE / "plain/R")
    for k in theirs: to = h.STORE / image(k).name; shutil.copy2(image(k), to); to.chmod(0o644)
    sh("sync"); sh("umount", h.STORE); sh("losetup", "-d", d); d = h.attach(disk); sh("mount", "-o", "ro,noatime", d, h.STORE); (h.VIEW / "plain").mkdir(exist_ok=True); sh("mount", "--bind", h.STORE / "plain", h.VIEW / "plain")
    for k in kinds: at = h.VIEW / h.FOLDER[k] / "R"; at.exists() or at.mkdir(parents=True)
    for k in (h.PLAIN, h.TIDY, *theirs): h.LOOP[k, "R"] = d
    for k in theirs: shutil.chown(h.VIEW / h.FOLDER[k] / "R", "dwarf", "dwarf")
    for k in kinds:
        if k in h.EROFS: h.LOOP[k, "R"] = h.attach(image(k)); sh("mount", "-t", "erofs", "-o", "ro", h.LOOP[k, "R"], h.VIEW / h.FOLDER[k] / "R")
    sh("fallocate", "-l", 4 * sum(taken(image(k)) for k in ours) + (2 << 30), DISK); sh("mkfs.ext4", "-q", "-m", "0", DISK); d = h.attach(DISK, True); sh("mount", "-o", "noatime", d, SHELF)
    for k in ours: h.LOOP[k, "R"] = d; sh("cp", "-a", "--sparse=always", image(k), CLEAN if k == UIA else SHELF / "away")
    renew(); answer["мимо кеша"] = sh("losetup", "-n", "-O", "NAME,DIO"); answer["окно упреждения, КБ: само и наше"] = {x: [h.WINDOW[x], h.ahead(x)] for x in sorted(set(h.LOOP.values()))}; answer["диск отдаёт подряд, МБ/с"] = h.pace(h.LOOP[h.PLAIN, "R"])

def show(kinds, answer):
    """Собрать соперников и хранилище, разложить и проверить, что отовсюду читается одно и то же."""
    src = h.SRC / "R"; h.owned(h.IMG); answer["образы"] = {}
    for k in kinds:
        if k in h.LEVEL or k in h.EROFS: answer["образы"][k] = h.build(src, image(k), k); note("образ", k, answer["образы"][k])
    began = time.time(); r = json.loads(uia("pack", image(UIA), src)); answer["образы"][UIA] = [r["place"], round(time.time() - began, 1), None]; note("образ", UIA, answer["образы"][UIA]); lay_out(src, [*kinds, UIA], answer); want = h.prints(src)
    for k in (*kinds, UIA): up(k); assert h.prints(h.VIEW / h.FOLDER[k] / "R") == want, k
    renew(); uia("check", WORK, src); note("разложено, файлы те же")

# ---------- запуск ----------
def launch_one(kind, path, how, feed=None, keep=False):
    """Первый запуск: всё забыто, системные файлы подняты запуском копии из памяти, файл программы холодный. Потом повторный.
    feed — запись прошлого запуска, её подаёт системе стенд; keep — записать, что подняло этот запуск, для следующего."""
    calm(); h.drop(); took = up(kind)
    h.box.ask(do="launch", path=f"/run13/warm/R/{path}", words=how); a = h.read(kind, "R"); r = h.box.ask(do="launch", path=h.where(kind, "R", path), words=how, **({"feed": feed} if feed else {})); mb = round((h.read(kind, "R") - a) / 1e6, 2); extra = {}
    if live: extra["память сразу, КБ"] = live.memory(); extra["урок"] = live.learned()
    s = h.box.ask(do="launch", path=h.where(kind, "R", path), words=how, **({"pages": True} if keep else {}))
    if live: live.learned(); extra["память потом, КБ"] = live.memory()
    sec = lambda x, k="ответ, с": None if x.get(k) is None else round(x[k], 5); return [sec(r), sec(r, "инструменты, с"), mb, sec(s), took], extra, s.get("страницы")

def work_one(kind, path, how, plan):
    """То же, но программа не только здоровается, а делает дело. Копия из памяти сперва делает его же: системные файлы подняты."""
    calm(); h.drop(); took = up(kind); q = {"do": "work", "words": how, "asks": plan}
    h.box.ask(wait=900, path=f"/run13/warm/R/{path}", **q); a = h.read(kind, "R"); r = h.box.ask(wait=900, path=h.where(kind, "R", path), **q); mb = round((h.read(kind, "R") - a) / 1e6, 2); lesson = live.learned() if live else None
    return [*(None if r.get(k) is None else round(r[k], 5) for k in ("ответ, с", "последний ответ, с")), mb, r["ответила раз"], took], lesson

def launches(them, kinds, rounds, seed, answer, save):
    """Круг: новая среда — все программы по разу; ещё по разу; потом «прошло столько-то суток» и снова по разу; потом дело, которого среда не видела, и оно же ещё раз.
    У знакомой программы у соперников есть и вторая рука: то же преимущество, что у среды, — запись прошлого запуска."""
    rng = random.Random(seed); answer["строка"] = "круг, состояние, вид, программа, ответ с, инструменты с, МБ с диска, повторный с, подъём папки с"; rows = answer["запуски"] = []; more = answer["среда"] = []; answer["место среды, байт"] = []
    answer["строка дела"] = "круг, состояние, вид, программа, приветствие с, последний ответ с, МБ с диска, ответила раз, подъём папки с"; works = answer["дела"] = []; plans = {n: asks(n) for n in them}; some = [k for k in (h.PLAIN, h.DWARFS, SMALL, UIA) if k in (*kinds, UIA)]
    arms = {"новая": [(k, "") for k in (*kinds, UIA)], "знакомая": [(k, a) for k in kinds for a in ("", ", с записью")] + [(UIA, "")], "остывшая": [(k, "") for k in some]}
    for turn in range(1, rounds + 1):
        renew(); places, feeds = {"до запусков": taken()}, {}
        for phase in PHASES:
            if phase == "остывшая":
                calm()
                for days in DAYS: uia("tick", WORK, days); places[f"прошло суток: {days}"] = taken()
            order = [(k, n, arm) for k, arm in arms[phase] for n in them]; rng.shuffle(order)
            for k, n, arm in order:
                row, extra, pages = launch_one(k, *them[n], feed=feeds[k, n] if arm else None, keep=phase == "новая" and k != UIA); rows.append([turn, phase, k + arm, n, *row])
                if pages: feeds[k, n] = pages
                if extra: more.append([turn, phase, n, extra])
            calm(); places[phase] = taken(); save(); note("круг", turn, phase, "готово")
        for phase, by in zip(WORKS, (some, [UIA])):
            order = [(k, n) for k in by for n in them]; rng.shuffle(order)
            for k, n in order:
                row, lesson = work_one(k, *them[n], plans[n]); works.append([turn, phase, k, n, *row])
                if lesson: more.append([turn, phase, n, {"урок": lesson}])
            calm(); places[phase] = taken(); save(); note("круг", turn, phase, "готово")
        places["файлы те же"] = uia("check", WORK, h.SRC / "R"); answer["место среды, байт"].append(places); save()

def crowds(them, kinds, rounds, seed, answer, save):
    """Память: все программы разом, запущены и ждут. Среде они к этому времени знакомы. Способы — как в ONION-13: сумма долей со служебным процессом и убыль свободной памяти."""
    rng = random.Random(seed * 1000 + 1); rows = answer["память"] = []
    for turn in range(1, rounds + 1):
        every = [*kinds, h.TIDY, UIA]; rng.shuffle(every)
        for k in every:
            calm(); a = h.free(); up(k); r = h.box.ask(do="gather", programs=[[h.where(k, "R", p), how] for p, how in them.values()], rest=10, wait=1500); p = live.p if live else h.daemon[0] if h.daemon else None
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
            calm(); h.drop(); up(k); a = h.read(k, "R"); n, took = stream(h.VIEW / h.FOLDER[k] / "R", names); rows.append([turn, k, n, took, round((h.read(k, "R") - a) / 1e6, 1), *((live.quiet(5, 300), live.memory()) if live else (None, None))]); save()
        note("чтение, заход", turn, [r[1:4] for r in rows if r[0] == turn])
    calm()

# ---------- место ----------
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
        sh("docker", "pull", "-q", "python:3.13"); answer["взято"] = sh("docker", "inspect", "--format", "{{index .RepoDigests 0}}", "python:3.13"); c = sh("docker", "create", "python:3.13"); sh("bash", "-c", f"set -o pipefail; docker export {c} | tar x -C {d} --no-same-owner --exclude='dev/*'")
        for p in sorted(d.rglob("*"), reverse=True): p.is_symlink() or p.is_dir() or p.is_file() or p.unlink()
    else: raise SystemExit("нет такого набора: " + name)
    t.unlink(missing_ok=True); h.tidy(); return d
def place(d, answer, save):
    """Место каждого вида; содержимое каждого сверено с исходным до байта, иначе размер не считается. Потом чтение подряд из тех, что смонтированы."""
    h.owned(h.IMG); answer["как есть, байт"], answer["файлов"], answer["место"] = h.weight(d), len(h.files(d)), {}; note(d.name, answer["как есть, байт"], "файлов", answer["файлов"]); keep = [h.PHONE, h.DWARFS, SMALL]
    def put(k, size, began): answer["место"][k] = [size, round(time.time() - began, 1)]; save(); note(k, answer["место"][k])
    for k, how in ((UIA, ()), (AWAY, STORE_AWAY)):
        began = time.time(); r = json.loads(uia("pack", image(k), d, *how)); took = round(time.time() - began, 1); uia("check", image(k), d); answer["место"][k] = [r["place"], took]; answer.setdefault("промах, мкс", {})[k] = json.loads(uia("miss", image(k), 200)); answer.setdefault("устройство", {})[k] = uia("show", image(k)).splitlines(); save(); note(k, answer["место"][k])
    for k, how in PLAINER.items():
        f = h.IMG / "plainer"; began = time.time(); r = json.loads(uia("pack", f, d, *how)); took = round(time.time() - began, 1); uia("check", f, d); shutil.rmtree(f); answer["место"][f"{UIA}, {k}"] = [r["place"], took]; save(); note(k, r["place"], took)
    for k in (*h.LEVEL, h.PHONE):
        f = image(k) if k in keep else h.IMG / "x"; began = time.time(); size = h.build(d, f, k)[0]; took = round(time.time() - began, 1); bad = h.flaws(f, k, d); answer["место"][k] = [None if bad else size, took]; save(); note(k, answer["место"][k])
        if bad: answer.setdefault("испорчено, не считаю", {})[k] = bad
        if k not in keep: f.unlink()
    both = {k: (time.time(), subprocess.Popen(["bash", "-c", f"set -o pipefail; tar cf - --sort=name -C {d} . | {c} | wc -c"], stdout=subprocess.PIPE, text=True)) for k, c in (("xz -9e одним куском", "xz -9e -T1"), ("zstd -22, окно 2 ГБ, одним куском", "zstd -q --ultra -22 --long=31 -T1"))}          # оба в один поток и потому рядом
    for k, (began, p) in both.items(): said, _ = p.communicate(); assert p.returncode == 0, k; put(k, int(said), began)
    kinds = [h.PLAIN, *(k for k in keep if answer["место"][k][0]), UIA, AWAY]; lay_out(d, kinds, answer); readings(d, kinds, 4, answer["зерно"], answer, save)
    want = h.prints(d); up(UIA); assert h.prints(live.at) == want, "из живой среды читается не то"; calm(); answer["после чтений файлы те же"] = uia("check", WORK, d); answer["место после чтений, байт"] = {UIA: taken(), AWAY: taken(SHELF / "away")}

if __name__ == "__main__":
    what, out, seed = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]); answer = {"что": what, "зерно": seed, "машина": sh("bash", "-c", "uname -r; nproc; grep -m1 'model name' /proc/cpuinfo | cut -d: -f2").splitlines(), "среда собрана из": sh("git", "-c", "safe.directory=*", "-C", REPO, "rev-parse", "HEAD:uia/store")}
    def save(): (out / "answer.json").write_text(json.dumps(answer, ensure_ascii=False, separators=(",", ":")).replace("],[", "],\n[") + "\n")
    h.SRC.mkdir(parents=True, exist_ok=True); note("начало", what, "зерно", seed)
    if what.startswith("place-"): place(dataset(what[6:], answer), answer, save)
    else:
        trial = what == "trial"; kinds = [*RIVALS, *(TRIES if trial else ())]
        if trial: h.LEVEL.update(TRIES); h.FOLDER.update({k: f"dwarfs{n}" for n, k in enumerate(TRIES, 2)})
        them = programs(["loopcraft", "boxcraft", "soundcraft"] if trial else h.CLONES); show(kinds, answer); save(); h.start("R", {"R": them}); h.box.p.stdin.close(); h.box = Room(); launches(them, kinds, 1 if trial else 7, seed, answer, save); crowds(them, kinds, 1 if trial else 3, seed, answer, save)
        if trial: readings(h.SRC / "R", [*kinds, UIA], 3, seed, answer, save)
    calm(); save(); note("готово")
