"""УИА-01, на раннере (root): место на разных данных и запуск программ из живой среды. python3 -B bench.py trial|launch|place-НАБОР ПАПКА_ВЫВОДА ЗЕРНО
Контейнер, диски, образы соперников и сами запуски — из ONION-13 (host.py, inner.py): там они проверены игрушкой с известными ответами."""
import json, os, random, re, select, shutil, signal, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[2]; sys.path.insert(0, str(REPO / "experiments/2026-12-29_ONION-13/run"))
import host as h
from host import sh, note
UIA, EXE = "УИА", Path("/mnt/uia-target/release/uia"); RIVALS = [h.PLAIN, h.PHONE, h.DWARFS]; PHASES = ["новая", "знакомая", "остывшая"]
DISK, SHELF = h.W / "uia.img", h.W / "shelf"; WORK, CLEAN = SHELF / "work", SHELF / "clean"
h.FOLDER[UIA] = "uia"

def uia(*a): return sh(EXE, *a)
def figures(text):
    """«место [0, 1, 2], подъём [3, 4, 5]» → два списка."""
    return [json.loads(x) for x in re.findall(r"\[[^\]]*\]", text)]

class Live:
    """Живая среда: служебный процесс, который показывает хранилище папкой и учится на запусках."""
    def __init__(self):
        self.at = h.VIEW / "uia/R"; self.at.mkdir(parents=True, exist_ok=True)
        self.p = subprocess.Popen([str(EXE), "mount", str(WORK), str(self.at)], stdout=subprocess.PIPE, stderr=open(h.W / "uia.log", "a"), text=True); assert self.line(30) == "готово", "среда не поднялась"
    def line(self, wait):
        ready, _, _ = select.select([self.p.stdout], [], [], wait); assert ready, ("среда молчит", (h.W / "uia.log").read_text()[-500:]); return self.p.stdout.readline().strip()
    def learned(self):
        """Дождаться, пока среда запомнит последний запуск и переложит страницы."""
        s, n = self.line(300), 1
        while select.select([self.p.stdout], [], [], 0.3)[0]: s, n = self.line(1), n + 1          # программа могла открыть себя дважды
        assert s.startswith("выучил"), s; place, lift = figures(s); return {"строк": n, "касаний": int(re.search(r"касаний (\d+)", s)[1]), "ступень": int(re.search(r"ступень (\d+)", s)[1]), "место, байт": place, "подъём, мкс": lift}
    def memory(self):
        t = Path(f"/proc/{self.p.pid}/status").read_text(); return [int(re.search(rf"^{k}:\s+(\d+)", t, re.M)[1]) for k in ("VmRSS", "VmHWM")]
    def stop(self): self.p.send_signal(signal.SIGTERM); assert self.p.wait(60) == 0, "среда не сняла папку"
live = None
def calm():
    global live
    h.calm()
    if live: live.stop(); live = None

def programs(names):
    """Р — восемнадцать готовых программ ONION-10; слова запуска — оттуда же."""
    (h.SRC / "R").mkdir(parents=True); [shutil.copy2(h.CACHES / f"o10-{n}/p/{n}-cli", h.SRC / "R" / f"{n}-cli") for n in names]; h.tidy(); return {n: (f"{n}-cli", h.words(n)) for n in names}

def show(answer):
    """Собрать соперников и хранилище, положить на диски с одинаковым окном чтения и проверить, что отовсюду читается одно и то же."""
    h.owned(h.IMG); h.STORE.mkdir(exist_ok=True); SHELF.mkdir(); answer["образы"] = {k: h.build(h.SRC / "R", h.IMG / f"R.{h.FOLDER[k]}", k) for k in RIVALS[1:]}
    began = time.time(); r = json.loads(uia("pack", h.IMG / "R.uia", h.SRC / "R")); answer["образы"][UIA] = [r["place"], round(time.time() - began, 1), None]; note("образы готовы", answer["образы"])
    size = h.weight(h.SRC / "R") + (h.IMG / "R.dwarfs").stat().st_size; disk = h.W / "store.img"; sh("fallocate", "-l", int(size * 1.1) + (256 << 20), disk); sh("mkfs.ext4", "-q", "-O", "^has_journal", "-m", "0", disk)
    d = h.attach(disk, True); sh("mount", "-o", "noatime", d, h.STORE); (h.STORE / "plain").mkdir(); sh("cp", "-a", h.SRC / "R", h.STORE / "plain"); shutil.copy2(h.IMG / "R.dwarfs", h.STORE / "R.dwarfs"); (h.STORE / "R.dwarfs").chmod(0o644); sh("sync"); sh("umount", h.STORE); sh("losetup", "-d", d)
    d = h.attach(disk); sh("mount", "-o", "ro,noatime", d, h.STORE); h.LOOP[h.PLAIN, "R"] = h.LOOP[h.DWARFS, "R"] = d
    sh("fallocate", "-l", 4 * r["place"] + (2 << 30), DISK); sh("mkfs.ext4", "-q", "-m", "0", DISK); h.LOOP[UIA, "R"] = d = h.attach(DISK, True); sh("mount", "-o", "noatime", d, SHELF); sh("cp", "-a", "--sparse=always", h.IMG / "R.uia", CLEAN)
    for v in ("plain", "phone", "dwarfs/R", "uia/R"): (h.VIEW / v).mkdir(parents=True, exist_ok=True)
    sh("mount", "--bind", h.STORE / "plain", h.VIEW / "plain"); shutil.chown(h.VIEW / "dwarfs/R", "dwarf", "dwarf"); at = h.VIEW / "phone/R"; at.mkdir(); h.LOOP[h.PHONE, "R"] = h.attach(h.IMG / "R.phone"); sh("mount", "-t", "erofs", "-o", "ro", h.LOOP[h.PHONE, "R"], at)
    answer["диск отдаёт подряд, МБ/с"] = h.pace(h.LOOP[h.PLAIN, "R"]); want = h.prints(h.SRC / "R")
    for k in RIVALS:
        if k == h.DWARFS: h.serve("R")
        assert h.prints(h.VIEW / h.FOLDER[k] / "R") == want, k; h.calm()
    renew(); uia("check", WORK, h.SRC / "R"); note("смонтировано, файлы те же")

def renew(): calm(); shutil.rmtree(WORK, ignore_errors=True); sh("cp", "-a", "--sparse=always", CLEAN, WORK); sh("sync")
def taken(): return sum(p.stat().st_blocks * 512 for p in WORK.iterdir())

def launch_one(kind, path, how, feed=None, keep=False):
    """Первый запуск: всё забыто, системные файлы подняты запуском копии из памяти, файл программы холодный. Потом повторный.
    feed — запись прошлого запуска, её подаёт системе стенд; keep — записать, что подняло этот запуск, для следующего."""
    global live
    calm(); h.drop()
    if kind == h.DWARFS: h.serve("R")
    if kind == UIA: live = Live()
    h.box.ask(do="launch", path=f"/run13/warm/R/{path}", words=how); a = h.read(kind, "R"); r = h.box.ask(do="launch", path=h.where(kind, "R", path), words=how, **({"feed": feed} if feed else {})); mb = round((h.read(kind, "R") - a) / 1e6, 2); extra = {}
    if live: extra["память сразу, КБ"] = live.memory(); extra["урок"] = live.learned()
    s = h.box.ask(do="launch", path=h.where(kind, "R", path), words=how, **({"pages": True} if keep else {}))
    if live: live.learned(); extra["память потом, КБ"] = live.memory()
    sec = lambda x, k="ответ, с": None if x.get(k) is None else round(x[k], 5); return [sec(r), sec(r, "инструменты, с"), mb, sec(s)], extra, s.get("страницы")

def launches(them, rounds, seed, answer, save):
    rng = random.Random(seed); answer["строка"] = "круг, состояние, вид, программа, ответ с, инструменты с, МБ с диска, повторный с"; rows = answer["запуски"] = []; more = answer["среда"] = []; answer["место среды, байт"] = []
    for turn in range(1, rounds + 1):
        renew(); places, feeds = {"до запусков": taken()}, {}
        for phase in PHASES:
            if phase == "остывшая": calm(); note(uia("tick", WORK, 4000)); places["остыла"] = taken()
            # у знакомой программы у соперников есть и вторая рука: то же преимущество, что у среды, — запись прошлого запуска
            order = [(k, n, arm) for k in (*RIVALS, UIA) for n in them for arm in (["", ", с записью"] if phase == "знакомая" and k != UIA else [""])]; rng.shuffle(order)
            for k, n, arm in order:
                row, extra, pages = launch_one(k, *them[n], feed=feeds[k, n] if arm else None, keep=phase == "новая" and k != UIA); rows.append([turn, phase, k + arm, n, *row])
                if pages: feeds[k, n] = pages
                if extra: more.append([turn, phase, n, extra])
            calm(); places[phase] = taken(); save(); note("круг", turn, phase, "готово")
        places["файлы те же"] = uia("check", WORK, h.SRC / "R"); answer["место среды, байт"].append(places); save()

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
    h.owned(h.IMG); f = h.IMG / "x"; answer["как есть, байт"], answer["файлов"], answer["место"] = h.weight(d), len(h.files(d)), {}; note(d.name, answer["как есть, байт"], "файлов", answer["файлов"])
    def put(k, size, began): answer["место"][k] = [size, round(time.time() - began, 1)]; save(); note(k, answer["место"][k])
    for k, how in (("УИА, живая", ()), ("УИА, склад", STORE_AWAY)):
        began = time.time(); r = json.loads(uia("pack", f, d, *how)); took = began; uia("check", f, d); put(k, r["place"], took); answer.setdefault("промах, мкс", {})[k] = json.loads(uia("miss", f, 200)); answer.setdefault("устройство", {})[k] = uia("show", f).splitlines(); shutil.rmtree(f)
    for k in (*h.LEVEL, h.PHONE):
        began = time.time(); size = h.build(d, f, k)[0]; bad = h.flaws(f, k, d); f.unlink(); put(k, None if bad else size, began)
        if bad: answer.setdefault("испорчено, не считаю", {})[k] = bad
    for k, c in (("xz -9e одним куском", "xz -9e -T1"), ("zstd -22, окно 2 ГБ, одним куском", "zstd -q --ultra -22 --long=31 -T1")): began = time.time(); put(k, int(sh("bash", "-c", f"set -o pipefail; tar cf - --sort=name -C {d} . | {c} | wc -c")), began)
STORE_AWAY = (4096, 3650, "near")

if __name__ == "__main__":
    what, out, seed = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]); answer = {"что": what, "зерно": seed, "машина": sh("bash", "-c", "uname -r; nproc; grep -m1 'model name' /proc/cpuinfo | cut -d: -f2").splitlines(), "среда собрана из": sh("git", "-c", "safe.directory=*", "-C", REPO, "rev-parse", "HEAD:uia/store")}
    def save(): (out / "answer.json").write_text(json.dumps(answer, ensure_ascii=False, separators=(",", ":")).replace("],[", "],\n[") + "\n")
    h.SRC.mkdir(parents=True, exist_ok=True); note("начало", what, "зерно", seed)
    if what.startswith("place-"): place(dataset(what[6:], answer), answer, save)
    else:
        them = programs(["loopcraft", "boxcraft", "soundcraft"] if what == "trial" else h.CLONES); show(answer); save(); h.start("R", {"R": them}); launches(them, 1 if what == "trial" else 7, seed, answer, save)
    calm(); save(); note("готово")
