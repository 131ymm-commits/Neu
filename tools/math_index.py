#!/usr/bin/env python3
"""Указатель математика: теория групп и арифметическая тензорная геометрия в Lean.

Библиотеки целиком в память не грузятся (слова автора, 02.01.2027). В репозитории лежит
короткий указатель имён; само утверждение открывается по имени из библиотеки на
закреплённом коммите — из клона, если он есть, иначе с raw.githubusercontent.com.

  build  --mathlib ПАПКА --openai ПАПКА   собрать reviewer/math/names.tsv из клонов
  find   слово [слово …] [-n 30]          найти теоремы по словам в имени и пояснении
  show   ИМЯ                              показать утверждение: файл, строка, коммит
  check  ТАБЛИЦА.json                     проверить каждую строку таблицы параллелей:
                                          имя есть в библиотеке, цитата дословна, поля заполнены

Код ответа check: 0 — все строки прошли, 1 — есть отклонённые, 2 — таблица не прочитана.
"""
import argparse
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = os.path.join(ROOT, 'reviewer', 'math', 'names.tsv')

LIBS = {
    'mathlib': {
        'repo': 'leanprover-community/mathlib4',
        'commit': 'd398ba78e05ff0a74c79e701c563e6d7759ec818',
        'clone': ['/home/user/leanprover-community/mathlib4'],
        'prefix': '',
        'dirs': ['Mathlib/GroupTheory', 'Mathlib/RepresentationTheory',
                 'Mathlib/LinearAlgebra/TensorProduct', 'Mathlib/LinearAlgebra/PiTensorProduct',
                 'Mathlib/LinearAlgebra/PiTensorProduct.lean', 'Mathlib/LinearAlgebra/TensorPower',
                 'Mathlib/LinearAlgebra/Multilinear', 'Mathlib/RingTheory/TensorProduct',
                 'Mathlib/Analysis/InnerProductSpace/TensorProduct.lean'],
    },
    'openai': {
        'repo': 'openai/math',
        'commit': 'a2bbc6fd79ca59f967fa6599169d1e688ca75185',
        'clone': ['/home/user/openai/math'],
        'prefix': 'lean/',
        'dirs': ['lean/OAI/LinearAlgebra/TensorSpectrum', 'lean/OAI/LinearAlgebra/SpectralBooks',
                 'lean/OAI/GroupTheory'],
    },
}

# Большие внутренние постройки одной работы: берём только теоремы с пояснением.
ONLY_DOCUMENTED = ('lean/OAI/GroupTheory',)

DECL = re.compile(
    r'^(?:@\[[^\]]*\]\s*)*'
    r'(?:(?:protected|nonrec|public|noncomputable|private|unsafe|partial)\s+)*'
    r'(theorem|lemma|def|abbrev|structure|class|inductive|instance)\s+([^\s:({\[⦃]+)')
OPEN = re.compile(r'^(?:@\[[^\]]*\]\s*)*(?:(?:public|noncomputable|private)\s+)*(namespace|section)\b\s*([^\s]*)')
MUTUAL = re.compile(r'^mutual\b')
END = re.compile(r'^end\b\s*([^\s]*)')


def parse(text):
    """Полные имена объявлений: [(имя, вид, строка, пояснение)]. Закрытые (private) не берутся."""
    out, stack, doc = [], [], ''
    lines = text.split('\n')
    i, depth = 0, 0
    while i < len(lines):
        line = lines[i]
        if depth == 0 and line.startswith('/--'):
            buf = [line[3:]]
            while '-/' not in lines[i] and i + 1 < len(lines):
                i += 1
                buf.append(lines[i])
            doc = ' '.join(x.strip() for x in buf).replace('-/', ' ').strip()
            tail = lines[i].split('-/', 1)[1].strip() if '-/' in lines[i] else ''
            if not tail:
                i += 1
                continue
            line = tail
        elif depth == 0 and line.startswith('/-'):
            while '-/' not in lines[i] and i + 1 < len(lines):
                i += 1
            i += 1
            continue
        m = OPEN.match(line)
        if m:
            stack.append((m.group(1), m.group(2)))
            doc = ''
        elif MUTUAL.match(line):
            stack.append(('mutual', ''))
        else:
            e = END.match(line)
            if e:
                name = e.group(1)
                while stack:
                    kind, nm = stack.pop()
                    if nm == name or not name:
                        break
                doc = ''
            else:
                d = DECL.match(line)
                if d:
                    if 'private ' not in line[:d.start(1)]:
                        kind, nm = d.group(1), d.group(2)
                        if nm.startswith('_root_.'):
                            full = nm[7:]
                        else:
                            pre = [n for k, n in stack if k == 'namespace' and n]
                            full = '.'.join(pre + [nm])
                        if kind != 'instance':
                            out.append((full, kind, i + 1, doc))
                    doc = ''
                elif line.strip() and not line.startswith('@['):
                    if not line.startswith((' ', '\t')):
                        doc = ''
        i += 1
    return out


def first_sentence(doc, limit=150):
    doc = re.sub(r'\s+', ' ', doc).replace('\t', ' ')
    m = re.search(r'(?<=[.!?])\s+(?=[A-Z`])', doc)
    s = doc[:m.start()] if m else doc
    return s if len(s) <= limit else s[:limit - 1] + '…'


def lean_files(base, dirs):
    for d in dirs:
        p = os.path.join(base, d)
        if os.path.isfile(p):
            yield d
        else:
            for dp, _, fs in os.walk(p):
                for f in sorted(fs):
                    if f.endswith('.lean'):
                        yield os.path.relpath(os.path.join(dp, f), base)


def build(args):
    rows, counts = [], {}
    for lib, base in (('mathlib', args.mathlib), ('openai', args.openai)):
        if not base:
            continue
        for rel in sorted(set(lean_files(base, LIBS[lib]['dirs']))):
            with open(os.path.join(base, rel), encoding='utf-8') as fh:
                for name, kind, line, doc in parse(fh.read()):
                    if rel.startswith(ONLY_DOCUMENTED) and not (doc and kind in ('theorem', 'lemma')):
                        continue
                    rows.append((lib, rel, str(line), kind, name, first_sentence(doc)))
                    counts[lib] = counts.get(lib, 0) + 1
    with open(args.out, 'w', encoding='utf-8') as fh:
        for lib in LIBS:
            fh.write('# %s\t%s\t%s\n' % (lib, LIBS[lib]['repo'], LIBS[lib]['commit']))
        for r in rows:
            fh.write('\t'.join(r) + '\n')
    print('записано', len(rows), counts, args.out, os.path.getsize(args.out), 'байт')


def load_names(path=NAMES):
    rows = []
    with open(path, encoding='utf-8') as fh:
        for l in fh:
            if l.startswith('#'):
                continue
            p = l.rstrip('\n').split('\t')
            if len(p) == 6:
                rows.append(p)
    return rows


def source(lib, rel):
    """Текст файла на закреплённом коммите: из клона (git show), иначе из сети."""
    import subprocess
    info = LIBS[lib]
    for c in info['clone']:
        if os.path.isdir(os.path.join(c, '.git')):
            r = subprocess.run(['git', '-C', c, 'show', '%s:%s' % (info['commit'], rel)],
                               capture_output=True)
            if r.returncode == 0:
                return r.stdout.decode('utf-8')
    url = 'https://raw.githubusercontent.com/%s/%s/%s' % (info['repo'], info['commit'], rel)
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.read().decode('utf-8')


def statement(text, line):
    """Объявление с указанной строки до начала доказательства (или до пустой строки)."""
    out = []
    for l in text.split('\n')[line - 1:line + 60]:
        out.append(l)
        if re.search(r':=\s*(by)?\s*$', l) or re.search(r'\bwhere\s*$', l) or ':= by' in l:
            break
        if not l.strip() and len(out) > 1:
            out.pop()
            break
        if re.search(r':=', l):
            break
    return '\n'.join(out)


def squeeze(s):
    return re.sub(r'\s+', ' ', s).strip()


def find(args):
    words = [w.lower() for w in args.words]
    n = 0
    for lib, rel, line, kind, name, doc in load_names():
        hay = (name + ' ' + doc + ' ' + rel).lower()
        if all(w in hay for w in words):
            print('%s | %s:%s | %s %s | %s' % (lib, rel, line, kind, name, doc))
            n += 1
            if n >= args.n:
                print('… показаны первые', n)
                break
    if not n:
        print('не найдено')
        return 1
    return 0


def lookup(name):
    return [r for r in load_names() if r[4] == name]


def show(args):
    rows = lookup(args.name)
    if not rows:
        print('имени нет в указателе:', args.name)
        return 1
    for lib, rel, line, kind, name, doc in rows:
        text = source(lib, rel)
        print('%s %s:%s @ %s' % (LIBS[lib]['repo'], rel, line, LIBS[lib]['commit'][:12]))
        if doc:
            print('/-- %s -/' % doc)
        print(statement(text, int(line)))
    return 0


def check_row(row, src=source, find_name=lookup, cover=None):
    """Ошибки одной строки таблицы параллелей; пустой список — строка прошла.

    В cover складывается доля утверждения, которую закрывает цитата. Код не видит, что
    из цитаты выпало условие теоремы: при малой доле проверяющий открывает утверждение сам.
    """
    bad = []
    ths = row.get('theorems') or []
    if not ths:
        return ['в строке нет ни одной теоремы']
    for t in ths:
        name, quote = t.get('name', ''), t.get('quote', '')
        rows = find_name(name)
        if not rows:
            bad.append('имени нет в указателе: %s' % name)
            continue
        if len(squeeze(quote)) < 20:
            bad.append('%s: цитата короче 20 знаков' % name)
            continue
        ok = False
        for lib, rel, line, kind, nm, doc in rows:
            st = statement(src(lib, rel), int(line))
            if squeeze(quote) in squeeze(st):
                ok = True
                if cover is not None:
                    cover.append((name, len(squeeze(quote)) / len(squeeze(st))))
                break
        if not ok:
            bad.append('%s: цитаты нет в утверждении дословно' % name)
    return bad


FIELDS = ('ours', 'question', 'breaks', 'saves', 'check')


def check_fields(row):
    """Пустые места строки: без них параллель — слова, а не строка таблицы."""
    bad = ['пустое поле %s' % f for f in FIELDS if not squeeze(str(row.get(f) or ''))]
    pairs = row.get('map') or []
    if len(pairs) < 2 or not all(isinstance(x, list) and len(x) == 2 and all(squeeze(str(y)) for y in x)
                                 for x in pairs):
        bad.append('перевод (map): нужно хотя бы два соответствия «объект теоремы — наш объект»')
    p = row.get('p')
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 <= p <= 1:
        bad.append('нет уверенности p от 0 до 1')
    return bad


def check(args):
    try:
        with open(args.table, encoding='utf-8') as fh:
            table = json.load(fh)
        rows = table['rows'] if isinstance(table, dict) else table
        assert isinstance(rows, list) and rows
    except Exception as e:
        print('таблица не прочитана:', e)
        return 2
    failed = 0
    for r in rows:
        cover = []
        bad = check_row(r, cover=cover) + check_fields(r)
        print('%-6s %s%s' % (r.get('id', '?'), 'прошла' if not bad else 'ОТКЛОНЕНА: ', '; '.join(bad)))
        for name, share in cover:
            if share < 0.9:
                print('       цитата закрывает %d %% утверждения, прочти его целиком: show %s'
                      % (round(100 * share), name))
        failed += bool(bad)
    print('строк %d, отклонено %d' % (len(rows), failed))
    return 1 if failed else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--mathlib')
    b.add_argument('--openai')
    b.add_argument('--out', default=NAMES)
    f = sub.add_parser('find')
    f.add_argument('words', nargs='+')
    f.add_argument('-n', type=int, default=30)
    s = sub.add_parser('show')
    s.add_argument('name')
    c = sub.add_parser('check')
    c.add_argument('table')
    a = ap.parse_args()
    return {'build': build, 'find': find, 'show': show, 'check': check}[a.cmd](a) or 0


if __name__ == '__main__':
    sys.exit(main())
