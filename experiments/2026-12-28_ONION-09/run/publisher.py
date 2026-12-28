"""ONION-09: сверка моих правок с более поздними правками издателя. Запускать только после отправки готовых правок.
python3 -B run/publisher.py ПАПКА_КЛОНОВ ФАЙЛ_JSON [клон…]; клоны уже скачаны, свежий конец ветки берётся git fetch.
Цена переезда у самого издателя: python3 -B run/publisher.py цена ПАПКА_КЛОНОВ ФАЙЛ_JSON"""
import json, re, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent

def git(repo, *a):
    p = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, errors="replace"); return p.returncode, p.stdout
def flat(line): return re.sub(r"\s+", "", line)

def blocks(patch):
    """Места правки: сплошные куски из убранных и добавленных строк. (файл, было, стало, строка перед местом)."""
    out, file, old, new, near = [], None, [], [], ""
    def close():
        nonlocal old, new
        if old or new: out.append((file, old, new, near))
        old, new = [], []
    for line in patch.splitlines():
        if line.startswith("diff --git "): close(); near = ""
        elif line.startswith("+++ "): file = line[6:]
        elif line.startswith(("--- ", "index ", "new file", "deleted file", "similarity", "rename")): continue
        elif line.startswith("@@"): close(); near = ""
        elif line.startswith("-"):
            if new: close()
            old.append(line[1:])
        elif line.startswith("+"): new.append(line[1:])
        else: close(); near = line[1:] if line.strip() else near
    close(); return out

def verdict(old, new, theirs):
    """Дословно — все мои строки есть у издателя, а убранных нет; не правил — прежние строки на месте; иначе — читать глазами."""
    if theirs is None: return "файла нет"
    have = {flat(l) for l in theirs.splitlines()}; o, n = ([flat(l) for l in x if flat(l)] for x in (old, new)); o, n = [l for l in o if l not in n], [l for l in n if l not in o]
    if n and all(l in have for l in n) and not (o and all(l in have for l in o)): return "дословно"
    if o and all(l in have for l in o): return "не правил"
    if not n and o and not any(l in have for l in o): return "дословно"
    return "иначе"

def hunks(diff, old, near):
    """Куски правки издателя, задевшие моё место: по убранным строкам, а если их нет — по строке перед местом."""
    want = {flat(l) for l in (old or [near]) if flat(l)}; parts = re.split(r"(?m)^(?=@@ )", diff)[1:]
    return [p[:3000] for p in parts if any(flat(l[1:]) in want for l in p.splitlines()[1:] if l[:1] in "- ")][:3]

# Переезд, который издатель сделал сам: до и после слияния (или коммита) с новой ревизией библиотеки, без посторонних перемен.
MOVES = {"filmcraft": ("ad4a6dd8", "aaa70ec8", "слияние с переездом"), "materialcraft": ("90845e4b", "ed55ab7", "первый коммит переезда")}

def cost(root, target):
    """Цена переезда у издателя — той же линейкой, что моя (layer.price): код, проверки, списки зависимостей."""
    from layer import price
    out = {}
    for clone, (a, b, what) in MOVES.items():
        repo = Path(root) / clone; a, b = (git(repo, "rev-parse", x)[1].strip() for x in (a, b)); revs = lambda sha: sorted(set(re.findall(r'craft-libs[^\n]*?rev = "([0-9a-f]{7,40})"', git(repo, "show", f"{sha}:Cargo.toml")[1])))
        patch = git(repo, "diff", "--no-renames", a, b, "--", "*.rs")[1]; total, _ = price(patch, lambda f: git(repo, "show", f"{b}:{f}")[1])
        out[clone] = {"что": what, "до": a, "после": b, "дата": git(repo, "show", "-s", "--format=%cI", b)[1].strip(), "ревизия библиотеки до": revs(a), "ревизия библиотеки после": revs(b), "цена": {k: v for k, v in total.items() if k != "зависимости"}}
    Path(target).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n"); return out

def main(root, target, names):
    plan = json.loads((HERE / "layers.json").read_text()); target = Path(target); out = json.loads(target.read_text()) if target.exists() else {}
    for clone in names or sorted(p.stem for p in (HERE / "patches").glob("*.patch")):
        repo = Path(root) / clone; mine = plan["клоны"][clone]["снимок"]; code, _ = git(repo, "fetch", "-q", "--filter=blob:none", "origin", "HEAD")
        tip = git(repo, "rev-parse", "FETCH_HEAD")[1].strip() if code == 0 else None
        if not tip: out[clone] = {"не скачан": True}; continue
        revs = lambda sha: sorted(set(re.findall(r'craft-libs[^\n]*?rev = "([0-9a-f]{7,40})"', git(repo, "show", f"{sha}:Cargo.toml")[1])))
        row = out[clone] = {"снимок": mine, "конец ветки": tip, "дата конца": git(repo, "show", "-s", "--format=%cI", tip)[1].strip(), "ревизия библиотеки у снимка": revs(mine), "ревизия библиотеки сейчас": revs(tip), "места": []}
        for file, old, new, near in blocks((HERE / f"patches/{clone}.patch").read_text()):
            code, theirs = git(repo, "show", f"{tip}:{file}"); v = verdict(old, new, theirs if code == 0 else None)
            row["места"].append({"файл": file, "было": old, "стало": new, "у издателя": v, **({"его правка": hunks(git(repo, "diff", mine, tip, "--", file)[1], old, near)} if v in ("иначе", "файла нет") else {})})
        target.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
        print(clone, "библиотека", [r[:8] for r in row["ревизия библиотеки у снимка"]], "→", [r[:8] for r in row["ревизия библиотеки сейчас"]], {v: sum(p["у издателя"] == v for p in row["места"]) for v in ("дословно", "иначе", "не правил", "файла нет")})

if __name__ == "__main__":
    print(json.dumps(cost(*sys.argv[2:4]), ensure_ascii=False, indent=1)) if sys.argv[1] == "цена" else main(sys.argv[1], sys.argv[2], sys.argv[3:])
