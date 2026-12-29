"""Проверка счёта одинаковых данных на файлах с известным ответом: python3 -B test_twins.py"""
import hashlib, os, random, subprocess, tempfile
from pathlib import Path
P = Path(tempfile.mkdtemp()); os.environ["TOOL"] = str(P / "twins"); import twins as W
subprocess.run(["cc", "-O2", "-Wall", "-o", str(P / "twins"), str(W.HERE / "twins.c")], check=True); r = random.Random(5); noise = lambda n: r.randbytes(n)
big, words = noise(300_000), " ".join(r.choice(["кусок", "пакет", "база", "слой", "ядро"]) + str(r.randrange(9999)) for _ in range(9000)).encode(); sha = lambda b: [len(b), hashlib.sha256(b).hexdigest(), b[len(b) // 2:len(b) // 2 + 48].hex()]
broken = bytearray(big); broken[7] ^= 1                                                                                                         # почти такой же: вшитым файлом не считается, а куски, кроме первого, те же
def ask(text, before=b"xyz"): f = P / "f"; f.write_bytes(before + text + b"tail"); return W.count(f, len(before), len(text), {"большой": sha(big), "слова": sha(words), "чужой": sha(noise(5000))})
one = ask(noise(50_001) + big + noise(777) + words); assert one["лежит не в первый раз, байт"] == 0 and one["вшитые файлы → сколько раз лежат"] == {"большой": 1, "слова": 1} and one["вшитые, не в первый раз, байт"] == 0, one
many = ask(big + noise(12_345) + words + big + noise(1) + words + noise(9) + big); want = 2 * len(big) + len(words); got = many["лежит не в первый раз, байт"]
assert many["вшитые файлы → сколько раз лежат"] == {"большой": 3, "слова": 2} and many["вшитые, не в первый раз, байт"] == want and 0.97 * want < got <= want, (many, want)
near = ask(big + noise(500) + bytes(broken)); assert near["вшитые файлы → сколько раз лежат"] == {"большой": 1} and 0.95 * len(big) < near["лежит не в первый раз, байт"] < len(big), near
zero = ask(noise(4000) + bytes(400_000) + noise(3) + b"\xff" * 90_000); assert zero["лежит не в первый раз, байт"] < 40_000, zero                     # пустота повтором не считается
elf = P / "a.c"; elf.write_text('const char t[] = "' + "0123456789abcdef" * 40 + '"; int main(void) { return t[3]; }'); subprocess.run(["cc", "-o", str(P / "a"), str(elf)], check=True); a, n = W.data(P / "a"); assert b"0123456789abcdef" * 40 in (P / "a").read_bytes()[a:a + n] and n < 2000
print("счёт одинаковых данных верен", got, "из", want)
