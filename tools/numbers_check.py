"""Сверка номера общей нумерации по всем веткам origin (замок для ERRORS № 283, п. 4: гонка номеров двух работающих сессий).
Правило CLAUDE.md: перед записью — git fetch origin, номер = наибольший по всем веткам + 1; запись пушится сразу; после пуша — эта сверка.
  python3 tools/numbers_check.py next                — следующие свободные номера по всем веткам (ERRORS, утверждение, заседание)
  python3 tools/numbers_check.py errors 284 [285 …]  — занят ли номер записи journal/ERRORS.md в другой ветке другой записью
  python3 tools/numbers_check.py claims C-127 […]    — то же для утверждений реестра
  python3 tools/numbers_check.py council 85 […]      — то же для заседаний совета (по именам файлов docs/council/*_sessionNN*)
Код выхода 1 — номер занят другой записью: свою запись перенумеровать (в заголовке — оба номера и причина).
Сравнивается с ветками origin/*, которые не являются предками HEAD (влитая ветка — уже в HEAD). Ветки октября с невлитой работой
(номера до № 116) тоже сверяются: их номера старые и с новыми не пересекаются. Сеть не трогает: git fetch делается до вызова."""
import json, re, subprocess, sys


def git(*a):
    return subprocess.run(['git', *a], capture_output=True, text=True).stdout


def branches():
    out = []
    for b in git('branch', '-r', '--format=%(refname:short)').split():
        if b.endswith('/HEAD') or '/' not in b: continue
        if subprocess.run(['git', 'merge-base', '--is-ancestor', b, 'HEAD']).returncode == 0: continue   # уже в HEAD
        out.append(b)
    return out


def errors_of(ref):
    """{номер: текст заголовка после номера и пометок в квадратных скобках}"""
    d = {}
    for l in git('show', f'{ref}:journal/ERRORS.md').split('\n'):
        m = re.match(r'^## №\s*(\d+)\s*(?:\[[^\]]*\]\s*)?(.*)$', l)
        if m: d[int(m.group(1))] = m.group(2).strip()
    return d


def claims_of(ref):
    d = {}
    for l in git('show', f'{ref}:claims.jsonl').split('\n'):
        if l.strip():
            e = json.loads(l)
            if e['op'] == 'add': d[e['id']] = e['text']
    return d


def councils_of(ref):
    d = {}
    for p in git('ls-tree', '-r', '--name-only', ref, 'docs/council/').split('\n'):
        m = re.search(r'_session(\d+)', p)
        if m: d.setdefault(int(m.group(1)), set()).add(re.sub(r'\.(md|json)$', '', p.split('/')[-1]).replace('_task', ''))
    return d


KIND = {'errors': (errors_of, int), 'claims': (claims_of, str), 'council': (councils_of, int)}


def check(kind, numbers):
    get, conv = KIND[kind]; mine = get('HEAD'); bad = 0
    for raw in numbers:
        n = conv(raw); here = mine.get(n)
        for b in branches():
            other = get(b).get(n)
            if other is None or other == here: continue
            if kind == 'council' and here and (other & here): continue              # тот же файл стенограммы
            bad += 1; print(f'  ✗ {kind} {n}: в ветке {b} под этим номером другая запись: {str(sorted(other) if isinstance(other, set) else other)[:110]}')
        if here is None: print(f'  · {kind} {n}: в HEAD такой записи нет')
    print('сверка номеров:', 'совпадений нет' if not bad else f'совпадений: {bad}')
    return 1 if bad else 0


def nxt():
    refs = ['HEAD'] + branches()
    e = max(max(errors_of(r) or [0]) for r in refs)
    c = max(max((int(k.split('-')[1]) for k in claims_of(r)), default=0) for r in refs)
    s = max(max(councils_of(r) or [0]) for r in refs)
    print(f'следующие свободные по {len(refs)} веткам: запись ERRORS № {e + 1}, утверждение C-{c + 1:03d}, заседание совета {s + 1}')
    return 0


if __name__ == '__main__':
    sys.exit(nxt() if sys.argv[1] == 'next' else check(sys.argv[1], sys.argv[2:]))
