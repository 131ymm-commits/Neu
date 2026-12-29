"""ONION-13, вторая разведка до плана: что внутри архивов издателя. Только имена, контрольные суммы и нужные библиотеки; размеров не печатает, программы не запускает.
Правило выбора выпуска: самый поздний, опубликованный не позже 28.12.2026 (день моих снимков), где есть архив tar.gz для Linux x86_64. python3 -B scout2.py ПАПКА_ВЫВОДА"""
import hashlib, json, re, subprocess, sys, tempfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from scout import ORDER, sh, web
OUT = Path(sys.argv[1]); LAST = "2026-12-28"

def look(n):
    code, text = web(f"https://api.github.com/repos/storytold/{n}/releases?per_page=40")
    if code != 200: return {"ошибка": [code, text[:200]]}
    fit = [(r["published_at"], r["tag_name"], a["name"], a["browser_download_url"]) for r in json.loads(text) for a in r["assets"] if r["published_at"][:10] <= LAST and re.search(r"linux-x86_64[\w-]*\.tar\.gz$", a["name"])]
    if not fit: return {"нет архива": [r["tag_name"] for r in json.loads(text)][:5]}
    when, tag, name, url = max(fit)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "a.tar.gz"; code, text = sh(f"curl -fsSL --retry 3 -o {f} '{url}'")
        if code: return {"не скачался": text[-200:]}
        found = {"выпуск": tag, "когда": when, "архив": name, "адрес": url, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "подпись_и_рядом": None}
        names = sh(f"tar tzf {f}")[1].splitlines(); found["файлов"] = len(names); found["имена"] = names[:60]
        cli = [x for x in names if re.search(rf"(^|/){re.escape(n)}-cli$", x)]; found["командная программа"] = cli
        (Path(d) / "x").mkdir(); sh(f"tar xzf {f} -C {d}/x")
        found["программы"] = {}
        for x in names:
            p = Path(d) / "x" / x
            if p.is_file() and not p.is_symlink() and p.open("rb").read(4) == b"\x7fELF":
                s = sh(f"readelf -SW '{p}'")[1]; dyn = sh(f"readelf -dW '{p}'")[1]; ver = sh(f"readelf -VW '{p}'")[1]
                found["программы"][x] = {"нужные библиотеки": re.findall(r"NEEDED.*\[([^\]]+)\]", dyn), "таблица имён": ".symtab" in s, "отладочные сведения": ".debug_info" in s, "подвижные адреса": "DYN" in sh(f"readelf -hW '{p}'")[1], "новейшая GLIBC": max(re.findall(r"GLIBC_(\d+\.\d+)", ver) or ["-"], key=lambda v: [int(k) for k in v.split(".")] if v != "-" else [0])}
        return found
with ThreadPoolExecutor(6) as pool: answer = dict(zip(ORDER, pool.map(look, ORDER)))
(OUT / "scout2.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n"); print("готово", sum("командная программа" in v and bool(v["командная программа"]) for v in answer.values()), "из", len(ORDER))
