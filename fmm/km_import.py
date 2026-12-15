"""FMM-01: схемы Kauers–Moosbauer (формат .exp репозитория github.com/jakobmoosbauer/flips, папка solutions; GPL-3, файлы
в наш репозиторий не копируются — задание пилота клонирует их на раннере) → тройки битовых масок нашего формата.
Строка файла — одно слагаемое: (Σ ±k·a_ij)*(Σ ±k·b_jk)*(Σ ±k·c_ki), индексы с 1, по одной цифре; c записан транспонированным:
c_ki — коэффициент при C_ik (тензор Σ a_ij b_jk c_ki). Перед произведением бывают общий знак и внешние скобки: «-(…)».
Коэффициенты берутся по модулю 2 (чётный — нуль): схема «mod0» (над Z) даёт схему над Z2, «mod2» — уже над Z2.
Правда — не здесь: результат проверяют fmm/scheme.py (два способа) и fmm/verify.py.
python3 -I fmm/km_import.py файл.exp [n m p] > init.txt — формат init для fmm/flip.c и fmm/pool.c («R», затем R строк «a b c»);
формат по умолчанию — из имени файла «nmp-R-modX.exp»; сводка проверки — в stderr, код выхода 1 — схема неверна."""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def parse_factor(txt, letter):
    """Множитель → {(первый индекс, второй индекс): коэффициент по модулю 2, только нечётные}."""
    terms = {}
    for coef, i, j in re.findall(r'([+-]?\s*\d*)\s*\*?\s*' + letter + r'(\d)(\d)', txt):
        c = coef.replace(' ', '').replace('+', '')
        c = -1 if c == '-' else (int(c) if c else 1)
        key = (int(i) - 1, int(j) - 1)
        terms[key] = terms.get(key, 0) + c
    return {k: v for k, v in terms.items() if v % 2}


def split_term(line):
    """Строка → три множителя: снять общий знак и внешние скобки вокруг всего произведения, разрезать по «*» верхнего уровня.
    Нулевой множитель код KM 2023 пишет как «)» (writeMatrix, mm.cpp: «(» затирается seekp(-1)): «)*(b11)*(c11)», «(a11)*)*(c11)»,
    «(a11)*(b11)*)» — читается как пустой множитель «()», то есть нуль (правка р2 проверяющего, находка 1)."""
    line = re.sub(r'(^|\*)\s*\)', r'\1()', line.strip())
    while True:
        line = line.lstrip('+-').strip()
        if not line.startswith('('): break
        d = 0
        for idx, ch in enumerate(line):
            d += (ch == '(') - (ch == ')')
            if d == 0: break
        if idx != len(line) - 1: break  # первая скобка закрывается раньше конца — это скобки множителя, а не всего произведения
        line = line[1:-1].strip()
    parts, depth, cur = [], 0, ''
    for ch in line:
        if ch == '(': depth += 1
        if ch == ')': depth -= 1
        if ch == '*' and depth == 0: parts.append(cur); cur = ''
        else: cur += ch
    parts.append(cur)
    parts = [x.strip() for x in parts if x.strip()]
    if len(parts) != 3 or not all(re.search(L, x) or x.replace(' ', '') == '()' for x, L in zip(parts, 'abc')):
        raise ValueError(f"не три множителя a, b, c: {line!r}")
    return parts


def parse_text(text, n, m, p):
    out = []
    for line in text.split('\n'):
        if not line.strip(): continue
        fa, fb, fc = split_term(line)
        A, B, C = parse_factor(fa, 'a'), parse_factor(fb, 'b'), parse_factor(fc, 'c')
        if not (all(i < n and j < m for i, j in A) and all(j < m and k < p for j, k in B) and all(k < p and i < n for k, i in C)):
            raise ValueError(f"индекс вне формата {n}×{m}×{p}: {line!r}")
        a = sum(1 << (i * m + j) for i, j in A); b = sum(1 << (j * p + k) for j, k in B); c = sum(1 << (i * p + k) for k, i in C)
        out.append((a, b, c))
    return out


def load_exp(path, n, m, p):
    return parse_text(open(path, encoding='ascii').read(), n, m, p)


def format_from_name(path):
    mm = re.match(r'(\d)(\d)(\d)-(\d+)-mod(\d)[a-z]?\.exp$', os.path.basename(path))  # «555-97-mod0a» — второй вариант схемы
    if not mm: raise ValueError(f"имя не вида nmp-R-modX[буква].exp: {path}")
    return tuple(int(mm.group(k)) for k in (1, 2, 3)), int(mm.group(4)), int(mm.group(5))


def init_text(terms):
    return "%d\n" % len(terms) + "".join("%x %x %x\n" % t for t in terms)


if __name__ == "__main__":
    import scheme as S
    path = sys.argv[1]
    (n, m, p), named, mod = format_from_name(path) if len(sys.argv) < 5 else ((int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])), None, None)
    terms = load_exp(path, n, m, p)
    nz = [t for t in terms if t[0] and t[1] and t[2]]  # слагаемое с чётными коэффициентами целиком — нуль над Z2
    ok = S.check_z2(nz, n, m, p) and S.check_z2_random(nz, n, m, p)
    print(f"{os.path.basename(path)}: {n}×{m}×{p}, строк {len(terms)}, ненулевых над Z2 {len(nz)}, в имени {named}, верна над Z2 {ok}", file=sys.stderr)
    sys.stdout.write(init_text(nz))
    sys.exit(0 if ok else 1)
