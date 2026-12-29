"""ONION-10 †: сколько одинаковых данных лежит в готовом файле больше одного раза. python3 -B twins.py ФАЙЛ… | кусок без имени карта кусков не видит, а вшитые файлы (шрифты, профили красок) имён не имеют.
Смотрит только участок данных (.rodata). Два счёта: повторы кусков, нарезанных по содержимому (twins.c), и сколько раз лежит каждый крупный вшитый файл библиотеки (embedded.json: размер, хеш, 48 байт из середины).
Чужой код не запускается, файлы только читаются. Ответ: /out/twins.json"""
import hashlib, json, os, re, subprocess, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent; OUT = Path(os.environ.get("OUT", "/out")); TOOL = Path(os.environ.get("TOOL", "/tmp/twins"))
def data(path):
    """Где в файле лежит .rodata: начало и длина."""
    m = re.search(r"\] \.rodata +\S+ +[0-9a-f]+ ([0-9a-f]+) ([0-9a-f]+)", subprocess.run(["readelf", "-SW", str(path)], capture_output=True, text=True, check=True).stdout); return int(m[1], 16), int(m[2], 16)
def count(path, start, size, known):
    text = path.read_bytes()[start:start + size]; seen, first = Counter(), {}
    for l in subprocess.run([str(TOOL), str(path), str(start), str(size)], capture_output=True, text=True, check=True).stdout.splitlines():
        a, n, *h = l.split(); a, n = int(a), int(n)
        if len(set(text[a:a + n])) > 1: seen[(n, *h)] += 1; first.setdefault((n, *h), a)          # кусок из одного и того же байта — пустота, а не данные
    inside = {}
    for name, (bytes_, sha, sign) in known.items():
        sign, at, n = bytes.fromhex(sign), -1, 0
        while (at := text.find(sign, at + 1)) >= 0: a = at - bytes_ // 2; n += a >= 0 and hashlib.sha256(text[a:a + bytes_]).hexdigest() == sha
        if n: inside[name] = n
    return {"данных, байт": size, "кусков": sum(seen.values()), "лежит не в первый раз, байт": sum(k[0] * (n - 1) for k, n in seen.items()), "вшитые файлы → сколько раз лежат": inside, "вшитые, не в первый раз, байт": sum(known[k][0] * (n - 1) for k, n in inside.items())}
def embedded(root):
    """Список крупных (от 32 КБ) файлов данных, которые библиотека вшивает в программы: include_bytes! и include_str! вне проверок. Так получен embedded.json: python3 -I -B twins.py --список ПАПКА/craft-libs/crates (ревизия 2490dbda)."""
    root = Path(root).resolve(); found = {}
    for f in sorted(root.rglob("*.rs")):
        if {"tests", "examples", "benches"} & set(f.relative_to(root).parts) or f.name.endswith("tests.rs"): continue
        for name in re.findall(r'include_(?:bytes|str)!\(\s*"([^"]+)"', f.read_text(errors="replace")):
            g = (f.parent / name).resolve()
            if g.is_file() and g.is_relative_to(root) and g.suffix != ".rs" and "tests" not in g.relative_to(root).parts and g.stat().st_size >= 32768: b = g.read_bytes(); found[str(g.relative_to(root))] = [len(b), hashlib.sha256(b).hexdigest(), b[len(b) // 2:len(b) // 2 + 48].hex()]
    return dict(sorted(found.items(), key=lambda x: -x[1][0]))
def main(paths):
    if paths[0] == "--список": (HERE / "embedded.json").write_text(json.dumps(embedded(paths[1]), ensure_ascii=False, indent=1) + "\n"); return
    if not TOOL.exists(): subprocess.run(["cc", "-O2", "-o", str(TOOL), str(HERE / "twins.c")], check=True)
    known = json.loads(Path(os.environ.get("KNOWN", HERE / "embedded.json")).read_text()); answer = {}
    for p in map(Path, paths): answer[str(p)] = count(p, *data(p), known); (OUT / "twins.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n"); print(p.name, json.dumps(answer[str(p)], ensure_ascii=False)[:400])
if __name__ == "__main__": main(sys.argv[1:])
