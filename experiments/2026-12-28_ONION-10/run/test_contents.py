"""ONION-10: contents.py узнаёт то же содержимое в другой упаковке и видит перемену внутри. python3 -B test_contents.py"""
import io, subprocess, zipfile, zlib
import contents as C

def box(parts, level):
    f = io.BytesIO(); z = zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED, compresslevel=level); [z.writestr(zipfile.ZipInfo(n), t, zipfile.ZIP_DEFLATED, level) for n, t in parts]; z.close(); return f.getvalue()
def tight(t, *how): return subprocess.run(["zstd", "-cq", *how], input=t, capture_output=True, check=True).stdout
def pdf(text, level, sign): s = zlib.compress(text, level); return b"%PDF-1.7\n1 0 obj\n<< /Filter /FlateDecode /Length " + str(len(s)).encode() + b" >>\nstream\n" + s + b"\nendstream\nendobj\n2 0 obj\n<< /ID [<" + sign + b">] >>\nendobj\n"
text = b"the same words again and again, the same words " * 200; other = text.replace(b"words", b"worms", 1); a, b = b"0" * 32, b"f" * 32
same = C.compare(box([("a.xml", text)], 1), box([("a.xml", text)], 9)); assert same["содержимое то же"] and same["байт"][0] != same["байт"][1], same
assert not C.compare(box([("a.xml", text)], 1), box([("a.xml", other)], 9))["то же, кроме опознавательных знаков документа"] and not C.compare(box([("a.xml", text)], 1), box([("b.xml", text)], 1))["содержимое то же"]
deep = C.compare(box([("a", b"head" + tight(text, "--no-check") + b"tail")], 9), box([("a", b"head" + tight(text, "--check") + b"tail")], 9)); assert deep["содержимое то же"] and deep["кусков zstd и из них с контрольной суммой"] == [[1, 0], [1, 1]], deep          # кусок zstd внутри zip: сумма прибавилась, содержимое то же
assert not C.compare(box([("a", tight(text, "--check"))], 9), box([("a", tight(other, "--check"))], 9))["содержимое то же"] and not C.compare(box([("a", b"head" + tight(text))], 9), box([("a", b"hEad" + tight(text))], 9))["содержимое то же"]
page = C.compare(pdf(text, 1, a), pdf(text, 9, b)); assert not page["содержимое то же"] and page["то же, кроме опознавательных знаков документа"], page
assert not C.compare(pdf(text, 1, a), pdf(other, 1, a))["то же, кроме опознавательных знаков документа"]
print("содержимое сверяется верно")
