"""Порчи: в тексте меняется одно число, сверка (check_texts.py) обязана это заметить. Файлы на диске не трогает: подменяется чтение.

Запуск: python3 -B docs/2027-01-02_course/mut_texts.py СИД СКОЛЬКО   (34 порчи — около 40 секунд)
02.01.2027, сиды 11, 12, 13 по 34: замечено 76 из 102; из 26 пропущенных 19 — номера пунктов, шагов и даты, 7 — числа (шесть мест). Четыре места после этого привязаны; не привязаны «от 28 до 45» (грубый счёт) и «5–12 вызовов».
"""
import contextlib, io, os, pathlib, random, re, runpy, sys
R = pathlib.Path(__file__).resolve().parents[2]; CHK = str(R / 'docs/2027-01-02_course/check_texts.py')
DOCS = {n: (R / n).read_text(encoding='utf-8') for n in ('docs/EVALUATOR.md', 'docs/2027-01-02_course.md')}
orig = pathlib.Path.read_text
sub = {}


def patched(self, *a, **k):
    for n, t in sub.items():
        if self == R / n:
            return t
    return orig(self, *a, **k)


pathlib.Path.read_text = patched


def run():
    out, code = io.StringIO(), 0
    with contextlib.redirect_stdout(out):
        try:
            runpy.run_path(CHK, run_name='__main__')
        except SystemExit as e:
            code = e.code
    return code, out.getvalue()


c, o = run()
print('без порчи:', c, o.strip().splitlines()[-1])
assert not c
rng = random.Random(int(sys.argv[1])); n = int(sys.argv[2])
spots = []
for name, t in DOCS.items():
    for m in re.finditer(r'(?<![\w№§/\-.(#])\d+(?:,\d+)?(?![\w/])', t):
        line = t[t.rfind('\n', 0, m.start()) + 1:t.find('\n', m.end())]
        spots.append((name, m.start(), m.group(), line))
rng.shuffle(spots)
caught = 0; missed = []
for name, i, w, line in spots[:n]:
    d = rng.randrange(len(w)); 
    while not w[d].isdigit(): d = rng.randrange(len(w))
    new = w[:d] + str((int(w[d]) + rng.randint(1, 8)) % 10) + w[d + 1:]
    t = DOCS[name]; sub = {name: t[:i] + new + t[i + len(w):]}
    c, o = run()
    if c: caught += 1
    else: missed.append((name, w, new, t[max(0, i - 40):i + 30].replace('\n', ' ')))
print(f'порч {n}, замечено {caught}')
for x in missed: print('ПРОПУЩЕНО', x)
