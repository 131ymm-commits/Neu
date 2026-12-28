"""python3 -B test_unpack.py"""
import gzip, io, struct, zipfile, zlib
import unpack as U
def chunk(k, d): return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
def image(points, level): return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(points, level)) + chunk(b"IEND", b"")
def pack(files, level):
    f = io.BytesIO(); z = zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED, compresslevel=level); [z.writestr(zipfile.ZipInfo(n), d, zipfile.ZIP_DEFLATED, level) for n, d in files]; z.close(); return f.getvalue()
def paper(text, level): s = zlib.compress(text, level); return b"%PDF-1.7\n1 0 obj\n<< /Length " + str(len(s)).encode() + b" /Filter /FlateDecode >>\nstream\n" + s + b"\nendstream\nendobj\nxref\n0 1\n" + b"%010d 00000 n\n" % len(s) + b"startxref\n" + str(len(s) + 60).encode() + b"\n%%EOF"
dots = bytes((x * y) % 251 for x in range(8) for y in range(9)) * 1; other = bytes([dots[0] ^ 1]) + dots[1:]; text = b"BT /F1 12 Tf (one two three) Tj ET " * 40
for make, a, b in ((image, dots, other), (paper, text, text.replace(b"two", b"six")), (lambda d, k: pack([("x.txt", d), ("i.png", image(dots, k))], k), text, text + b"!"), (lambda d, k: gzip.compress(d, k), text, text[1:])):
    one, two, three = (U.said(make(d, k)) for d, k in ((a, 1), (a, 9), (b, 9))); assert one != two and U.kin(one, two) and not U.kin(two, three) and not U.kin(one, three), (one, two, three)
# Другой порядок файлов в архиве, другое имя, лишний файл — это уже другое содержимое; испорченный архив и простой файл — как есть
assert not U.kin(U.said(pack([("a", text), ("b", dots)], 6)), U.said(pack([("b", dots), ("a", text)], 6))) and not U.kin(U.said(pack([("a", text)], 6)), U.said(pack([("c", text)], 6)))
assert U.core(b"PK\x03\x04broken") == b"PK\x03\x04broken" and "внутри" not in U.said(b"\0plain") and not U.kin("5 " + "a" * 16, "5 " + "a" * 16) and U.core(b"%PDF-1.4 stream\nraw\nendstream") == b"%PDF-1.4 stream\nraw\nendstream"
print("распаковка верна")
