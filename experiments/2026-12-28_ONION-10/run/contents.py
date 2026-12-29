"""ONION-10: то же ли содержимое у файлов, которые в химере вышли другими. python3 -B contents.py [папка с ответами] — по файлам из повторов спорных вопросов (onion10_again1_*/odd). Нужна программа zstd.
Упаковки бывают одна в другой: zip (.pptx, .deckcraft, .pcraft), потоки PDF (.pdf, .ai), внутри них — куски zstd. Всё распаковывается, и сравнивается то, что внутри."""
import base64, io, json, re, subprocess, sys, zipfile, zlib
from pathlib import Path
IDS = re.compile(rb"(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|(?<=<)[0-9a-f]{32}(?=>)|(?<=uuid:)[^<]*|(?<=ID>)[^<]*")          # опознавательные знаки документа: программа выводит их из самих байтов файла
DATA = re.compile(r'\\"data\\":\s*\\"([A-Za-z0-9+/=]{100,})\\"')          # документ, который программа отдала прямо в ответе

def frame(b, at):
    """Где кончается кусок zstd, который начинается в at, и есть ли у него контрольная сумма. None — это не кусок."""
    h = b[at + 4]; p = at + 5 + (not h >> 5 & 1) + (0, 1, 2, 4)[h & 3] + (h >> 5 & 1 if h >> 6 == 0 else (0, 2, 4, 8)[h >> 6])
    while p + 3 <= len(b):
        n = int.from_bytes(b[p:p + 3], "little"); p += 3 + (1 if n >> 1 & 3 == 1 else n >> 3)
        if n & 1: return p + 4 * (h >> 2 & 1), h >> 2 & 1
    return None
def bare(b, seen):
    """Те же байты, где на месте каждого куска zstd стоит то, что в нём лежало. seen — сколько кусков и у скольких есть сумма."""
    out, last, at = [], 0, 0
    while (at := b.find(b"\x28\xb5\x2f\xfd", at)) >= 0:
        end = frame(b, at); r = subprocess.run(["zstd", "-dcq"], input=b[at:end[0]], capture_output=True) if end else None
        if not r or r.returncode: at += 4; continue
        out += [b[last:at], b"<", r.stdout, b">"]; last = at = end[0]; seen[0] += 1; seen[1] += end[1]
    return b"".join(out + [b[last:]])
def inside(b, seen):
    if b[:4] == b"PK\x03\x04": z = zipfile.ZipFile(io.BytesIO(b)); return [(i, inside(z.read(i), seen)) for i in z.namelist()]
    if b[:5] != b"%PDF-": return bare(b, seen)
    out = []
    for m in re.finditer(rb"(\d+) 0 obj(.*?)endobj", b, re.S):
        s = re.search(rb"stream\r?\n(.*?)\r?\n?endstream", m[2], re.S); head = re.sub(rb"/Length \d+", b"/Length", m[2][:s.start()] if s else m[2]); body = s[1] if s else b""
        try: body = zlib.decompress(body) if s and b"FlateDecode" in head else body
        except zlib.error: pass
        out.append((m[1], head, bare(body, seen)))
    return out
def wash(x): return [wash(i) for i in x] if isinstance(x, (list, tuple)) else IDS.sub(b"*", x) if isinstance(x, bytes) else x
def compare(a, b):
    one, two = [0, 0], [0, 0]; x, y = inside(a, one), inside(b, two)
    return {"байт": [len(a), len(b)], "упаковка": "zip" if a[:2] == b"PK" else "PDF" if a[:5] == b"%PDF-" else "своя", "содержимое то же": x == y, "то же, кроме опознавательных знаков документа": wash(x) == wash(y), "кусков zstd и из них с контрольной суммой": [one, two]}

def main(base):
    found = {}
    for d in sorted(base.glob("onion10_again1_*/odd")):
        for f in sorted((d / "Р").iterdir()):
            if (g := d / "обычная" / f.name).exists() and f.read_bytes() != g.read_bytes(): found[f"{d.parent.name.removeprefix('onion10_again1_')}: {f.name.split('_папка_')[-1]}"] = compare(f.read_bytes(), g.read_bytes())
    for f in sorted(base.glob("onion10_again1_*/again.json")):
        for q, v in json.loads(f.read_text())["вопросы"].items():
            a, b = (DATA.search(v[w][0][1]) if v.get(w) else None for w in ("Р", "обычная"))
            if a and b and a[1] != b[1]: found[f"{f.parent.name.removeprefix('onion10_again1_')}: ответ, {q.split(': ', 1)[1]}"] = compare(base64.b64decode(a[1]), base64.b64decode(b[1]))
    return found
if __name__ == "__main__": print(json.dumps(main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "gha_out"), ensure_ascii=False, indent=1))
