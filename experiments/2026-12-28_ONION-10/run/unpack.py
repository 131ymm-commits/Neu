"""ONION-10: содержимое файла без сжатия. У химеры может смениться сжиматель (пакет flate2 собирается с одной настройкой на всех): байты другие, а внутри то же самое.
Побайтная сверка остаётся главной; это — второе, более слабое сравнение, чтобы отличить «сжато иначе» от «другое содержимое»."""
import gzip, hashlib, io, re, struct, zipfile, zlib
def sha(b): return hashlib.sha256(b).hexdigest()[:16]
def png(b):
    """Куски PNG; точки — распакованные."""
    at, out, body = 8, [], b""
    while at + 8 <= len(b):
        n, kind = struct.unpack(">I4s", b[at:at + 8]); data = b[at + 8:at + 8 + n]; at += 12 + n
        if kind == b"IDAT": body += data
        else: out.append(kind + data)
    return b"".join(out) + zlib.decompress(body)
def pdf(b):
    """Потоки PDF — распакованные; длины и места, зависящие от сжатия, стёрты."""
    def flat(m):
        try: return b"stream\n" + core(zlib.decompress(m[1])) + b"endstream"
        except zlib.error: return m[0]
    b = re.sub(rb"stream\r?\n(.*?)\r?\n?endstream", flat, b, flags=re.S)
    return re.sub(rb"startxref\s+\d+", b"startxref", re.sub(rb"\d{10} \d{5} [nf]", b"", re.sub(rb"/Length \d+(?! 0 R)", b"/Length", b)))
def core(b):
    try:
        if b[:4] == b"PK\x03\x04":
            z = zipfile.ZipFile(io.BytesIO(b)); return b"".join(n.encode() + b"\0" + sha(core(z.read(n))).encode() + b"\n" for n in z.namelist())
        if b[:8] == b"\x89PNG\r\n\x1a\n": return png(b)
        if b[:2] == b"\x1f\x8b": return core(gzip.decompress(b))
        if b[:5] == b"%PDF-": return pdf(b)
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError, struct.error, NotImplementedError, RuntimeError, ValueError): pass
    return b
def said(b):
    """Размер и отпечаток; у сжатого — ещё и отпечаток содержимого."""
    c = core(b); return f"{len(b)} {sha(b)}" + (f" · внутри {sha(c)}" if c != b else "")
def kin(x, y):
    """Отличаются только сжатием."""
    m, n = (re.fullmatch(r"\d+ \w{16} · внутри (\w{16})", t) for t in (x, y)); return bool(m and n and m[1] == n[1])
