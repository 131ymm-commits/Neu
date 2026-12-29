"""ONION-13, попутно †: чем отличаются две сборки одной и той же химеры. python3 -B twins.py ПАПКА_КЕШЕЙ ПАПКА_ВЫВОДА
Считает другие байты по частям файла и величину поправки «из первой сборки — вторую» (zstd --patch-from)."""
import json, mmap, re, subprocess, sys
from collections import Counter
from pathlib import Path
STEP = 4096
def parts(f):
    """Части файла (секции ELF): имя, место, длина."""
    text = subprocess.run(["readelf", "-SW", str(f)], check=True, capture_output=True, text=True).stdout
    found = [(m[1], int(m[3], 16), int(m[4], 16)) for m in re.finditer(r"^\s*\[\s*\d+\]\s+(\S+)\s+(\S+)\s+[0-9a-f]+\s+([0-9a-f]+)\s+([0-9a-f]+)", text, re.M) if m[2] != "NOBITS"]
    assert found, text[:400]; return sorted(found, key=lambda x: x[1])
def differ(a, b, where):
    """Сколько байт не совпало и в каких частях; файлы одной длины."""
    with a.open("rb") as x, b.open("rb") as y:
        x, y = (mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) for f in (x, y)); assert len(x) == len(y); total, blocks, by, seen = 0, 0, Counter(), Counter()
        for name, at, n in where: seen[name] += n
        edges = [(at, at + n, name) for name, at, n in where if n]; i = 0
        for start in range(0, len(x), STEP):
            p, q = x[start:start + STEP], y[start:start + STEP]
            if p == q: continue
            blocks += 1; odd = [j for j, (c, d) in enumerate(zip(p, q)) if c != d]; total += len(odd)
            while i < len(edges) and edges[i][1] <= start: i += 1
            for j in odd: by[next((name for lo, hi, name in edges[i:i + 40] if lo <= start + j < hi), "вне частей")] += 1
        return {"байт в файле": len(x), "других байт": total, "страниц с отличиями": blocks, "страниц всего": -(-len(x) // STEP), "по частям: [других байт, байт в части]": {k: [v, seen[k]] for k, v in by.most_common()}}
def patch(a, b, out):
    subprocess.run(["zstd", "-3", "--long=30", "-T0", "-q", "-f", f"--patch-from={a}", str(b), "-o", str(out)], check=True); n = out.stat().st_size; out.unlink(); return n
if __name__ == "__main__":
    base, out = map(Path, sys.argv[1:]); two = [base / d / "x/обычная/chimera" for d in ("o10-chimera-52354161989", "o10-chimera-b-52359108535")]
    where = [parts(f) for f in two]; answer = {"части одинаковой величины и на тех же местах": where[0] == where[1], **differ(*two, where[0]), "поправка из первой во вторую, байт": patch(*two, Path("/tmp/patch")), "кеши": (base / "found.txt").read_text().split("\n")[:2]}
    (out / "twins.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n"); print(json.dumps(answer, ensure_ascii=False, indent=1))
