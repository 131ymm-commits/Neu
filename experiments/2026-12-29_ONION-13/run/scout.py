"""ONION-13, разведка до плана (на раннере, чужой код не запускается): есть ли у издателя готовые выпуски, как он собирает, живы ли сборки ONION-10,
умеет ли раннер сжатые образы. Размеров не печатает: места, запуска и памяти до плана не смотрю. python3 -B scout.py ПАПКА_ВЫВОДА"""
import json, os, re, subprocess, sys, tempfile, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parents[2]; PLAN = json.loads((HERE / "2026-12-28_ONION-09/run/layers.json").read_text())["клоны"]
ORDER = "photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split(); answer = {}

def sh(cmd, cwd=None):
    p = subprocess.run(["bash", "-c", cmd], cwd=cwd, capture_output=True, text=True, errors="replace", timeout=300); return p.returncode, (p.stdout + p.stderr).strip()
def web(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=60) as r: return r.status, r.read().decode("utf-8", "replace")
    except Exception as e: return getattr(e, "code", -1), str(e)[:200]
def releases(repo):
    code, text = web(f"https://api.github.com/repos/{repo}/releases?per_page=5")
    if code == 200: return [{"метка": r["tag_name"], "когда": r["published_at"][:10], "предварительный": r["prerelease"], "файлы": [a["name"] for a in r["assets"]]} for r in json.loads(text)]
    code2, page = web(f"https://github.com/{repo}/releases"); return {"api": code, "страница": code2, "метки": sorted(set(re.findall(r"/releases/tag/([^\"?]+)", page)))[:8]}

if __name__ == "__main__":
    OUT = Path(sys.argv[1])
    for n in ORDER:
        with tempfile.TemporaryDirectory() as d:
            code, text = sh(f"git init -q . && git remote add origin https://github.com/storytold/{n} && git config remote.origin.promisor true && git config remote.origin.partialclonefilter blob:none && git fetch -q --depth 1 --filter=blob:none origin {PLAN[n]['снимок']}", d)
            if code: answer[n] = {"нет снимка": text[-300:]}; continue
            files = sh("git ls-tree -r --name-only FETCH_HEAD", d)[1].splitlines(); show = lambda f: sh(f"git show 'FETCH_HEAD:{f}'", d)[1] if f in files else None
            toml = show("Cargo.toml") or ""; app = show(f"apps/{n}-cli/Cargo.toml") or ""; flows = [f for f in files if f.startswith(".github/workflows/")]
            answer[n] = {"выпуски": releases(f"storytold/{n}"), "настройки сборки": re.findall(r"(?ms)^\[profile\.[^\]]*\][^\[]*", toml), "компилятор": show("rust-toolchain.toml") or show("rust-toolchain"), "настройки cargo": show(".cargo/config.toml"),
                         "рабочие процессы": {f.rsplit("/", 1)[1]: [l.strip()[:220] for l in show(f).splitlines() if re.search(r"cargo +(build|dist|bundle|packager)|--release|-cli\b|--profile|RUSTFLAGS|dtolnay/rust-toolchain|toolchain:", l)][:14] for f in flows},
                         "упаковка": [f for f in files if re.search(r"(^|/)(dist-workspace\.toml|release-plz\.toml|build-release|package.*\.sh|release.*\.(sh|py|toml)|Dockerfile|flake\.nix|.*\.desktop|snapcraft\.yaml|.*\.spec|PKGBUILD)$", f)][:12]}
    answer["DwarFS"] = [{"метка": r["метка"], "файлы": [f for f in r["файлы"] if "x86_64" in f.lower()]} for r in releases("mhx/dwarfs")[:2]] if isinstance(releases("mhx/dwarfs"), list) else releases("mhx/dwarfs")
    answer["раннер"] = {k: sh(c)[1][:1500] for k, c in {
        "ядро": "uname -r; nproc; free -g | sed -n 2p", "образы в ядре": "grep -E 'EROFS|SQUASHFS|FUSE_FS|OVERLAY_FS=|BLK_DEV_LOOP=' /boot/config-$(uname -r)",
        "erofs": "sudo modprobe erofs && echo есть || (sudo apt-get update -qq; sudo apt-get install -y -qq linux-modules-extra-$(uname -r) > /dev/null 2>&1; sudo modprobe erofs && echo 'есть после установки')",
        "squashfs": "sudo modprobe squashfs && echo есть", "fuse": "ls -l /dev/fuse; which fusermount3", "пакеты": "apt-cache policy erofs-utils squashfs-tools fuse3 | grep -E '^[a-z]|Candidate'",
        "диск": "lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINT,ROTA,MODEL | head -20; findmnt -n -o FSTYPE,OPTIONS /", "петля мимо кеша": "head -c 4M /dev/zero > /tmp/z; L=$(sudo losetup --direct-io=on -f --show /tmp/z) && losetup -O NAME,DIO $L; sudo losetup -d $L"}.items()}
    home = Path.home() / "neu-cache-all"; answer["сборки ONION-10"] = {"нашлись": (home / "found.txt").read_text().splitlines() if (home / "found.txt").exists() else None, "файлы": sorted(str(f.relative_to(home)) for f in home.rglob("*") if f.is_file() and f.name != "found.txt")}
    (OUT / "scout.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n"); print("готово")
