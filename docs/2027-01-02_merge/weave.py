"""Одноразовый инструмент слияния семи веток 02.01.2027 (слова автора: «Сливай все»). Сводит столкновения одного шага; таблица — README.md рядом.
  python3 -B docs/2027-01-02_merge/weave.py <ветка без claude/>      — после `git merge --no-commit origin/claude/<ветка>`
Журналы, куда ветки только дописывали: сначала записи влитой ветки под своей пометкой, потом прежний текст — последней в файле остаётся самая свежая запись.
Реестр и веса — слияние на уровне строк и ключей JSON. Таблицы CLAIMS.md и SELF_CALIBRATION.md собирает инструмент (последний шаг).
Номера утверждений меняются только в живых документах (REN); зарегистрированные планы, отчёты, стенограммы, выгрузки чата и тексты записей журналов не правятся."""
import json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); os.chdir(ROOT); sys.path.insert(0, 'tools')
from merge_union import parse, render      # разбор меток git — тот же, что 30.11.2026

T = json.load(open('docs/2027-01-02_merge/renumber.json', encoding='utf-8'))
OWN = '> **Слияние веток, 02.01.2027.** Отсюда — записи, которые были здесь до слияния: `main` и ветка `claude/pensive-franklin-1y9fv5`.'
REN = ('claims.jsonl', 'docs/PROJECT_MAP.md', 'docs/PRIORITY.md', 'docs/PROPOSALS_INVENTORY.md')      # здесь номера влитой ветки переводятся на новые
WOVEN = ('journal/ERRORS.md', 'journal/DECISIONS.md', 'docs/PRIORITY.md', 'docs/PROPOSALS_INVENTORY.md')


def show(ref, path): return subprocess.run(['git', 'show', f'{ref}:{path}'], capture_output=True, text=True, check=True).stdout
def read(p): return open(p, encoding='utf-8').read()
def write(p, s): open(p, 'w', encoding='utf-8').write(s)


def strip(lines):
    while lines and not lines[0].strip(): lines = lines[1:]
    while lines and not lines[-1].strip(): lines = lines[:-1]
    return lines


def main(branch):
    step = T['branches'][branch]; ref = f'origin/claude/{branch}'; cl = step.get('claims', {})
    conflicted = subprocess.run(['git', 'diff', '--name-only', '--diff-filter=U'], capture_output=True, text=True, check=True).stdout.split('\n')[:-1]
    sub = lambda s: re.sub(r'C-\d{3}\b', lambda m: cl.get(m.group(0), m.group(0)), s)
    note = f"> **Слияние веток, 02.01.2027.** Отсюда и до следующей такой пометки — записи ветки `claude/{branch}` ({step['dates']})."
    if cl: note += ' Её номера утверждений совпали с номерами ветки, вошедшей раньше, и заменены: ' + ', '.join(f'{a} → {b}' for a, b in cl.items()) + '.'
    left = []
    for p in conflicted:
        if p in WOVEN:
            ch = parse(p); out = []; n = 0
            for c in ch:
                if c[0] == 'text': out += c[1]; continue
                n += 1; ours, theirs = c[1], strip(c[2])           # прежний текст — дословно, вместе с пустыми строками
                while ours and not ours[0].strip(): ours = ours[1:]
                renamed = p in REN and cl
                if renamed: theirs = [sub(x) for x in theirs]
                mark = note if renamed or not cl else note + ' Тексты записей не правились: в них стоят прежние номера.'
                own = [] if ours and ours[0].startswith('> **Слияние веток, 02.01.2027.**') else [OWN, '']
                out += ([''] if out and out[-1].strip() else []) + [mark, ''] + theirs + [''] + own + ours
            assert n == 1, (p, n); write(p, '\n'.join(out))
        elif p == 'claims.jsonl':
            ch = parse(p); assert sum(c[0] == 'conflict' for c in ch) == 1
            write(p, '\n'.join(x for c in ch for x in (c[1] if c[0] == 'text' else [sub(y) for y in strip(c[2])] + strip(c[1])) if x.strip()) + '\n')
        elif p == 'journal/support_bits.json':
            base = subprocess.run(['git', 'merge-base', 'HEAD', ref], capture_output=True, text=True, check=True).stdout.strip()
            b, o, t = (json.loads(show(r, p)) for r in (base, 'HEAD', ref))
            assert all(t[k] == b[k] for k in b if k in t) and set(b) <= set(t), 'влитая ветка правила общие веса'
            new = {cl.get(k, k): json.loads(sub(json.dumps(v, ensure_ascii=False))) for k, v in t.items() if k not in b}
            assert not set(new) & set(o), set(new) & set(o)
            old = {k: v for k, v in o.items() if k in b}; mine = {k: v for k, v in o.items() if k not in b}
            write(p, json.dumps({**old, **new, **mine}, ensure_ascii=False, indent=1) + '\n')
        elif p == 'docs/PROJECT_MAP.md':
            sec = {int(k): v for k, v in step.get('sections', {}).items()}; ch = parse(p); out = []; n = 0
            for c in ch:
                if c[0] == 'text': out += c[1]; continue
                n += 1; theirs = [sub(x) for x in strip(c[2])]; seen = []
                for i, x in enumerate(theirs):
                    m = re.match(r'^## (\d+)\. ', x)
                    if m and int(m.group(1)) in sec: seen.append(int(m.group(1))); theirs[i] = f'## {sec[seen[-1]]}. [в ветке — раздел {seen[-1]}] ' + x[m.end():]
                assert sorted(seen) == sorted(sec), (seen, sec)
                if 'unnumbered' in step: theirs = [f"## {step['unnumbered']}. [в ветке — без номера] " + x[3:] if x.startswith('## ') else x for x in theirs]
                out += strip(c[1]) + ['', note.replace('записи ветки', 'разделы ветки'), ''] + theirs + ['']
            assert n == 1; write(p, '\n'.join(out).rstrip('\n') + '\n')
        elif p in ('CLAIMS.md', 'journal/SELF_CALIBRATION.md'):
            write(p, render(parse(p), 'ours'))                # соберёт инструмент
        else: left.append(p); continue
        subprocess.run(['git', 'add', p], check=True)
    print(f'{branch}: сведено {len(conflicted) - len(left)}; руками: {left}')


if __name__ == '__main__': main(sys.argv[1])
