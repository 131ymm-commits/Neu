#!/usr/bin/env python3
"""Куда ушла работа программы: коммиты по линиям и месяцам, по всем веткам, без слияний.

Запуск: python3 -I docs/2027-01-02_course/count_work.py [--json ФАЙЛ]
Правило: коммит машины — тема начинается с «Прогон GitHub Actions» или содержит «журнал прогона»,
«снимок журнала», «журнал исполнителя». Остальные — коммиты работы.
Линия коммита — по папке опыта (experiments/<дата>_<ID>); нет папки — по папке задания или документа;
не определилась — «журналы, инструменты, прочее». Коммит, задевший опыты двух линий, делится поровну.
Мера грубая: коммит — не час работы. Она показывает, чем занимались, а не сколько это стоило.
"""
import collections
import json
import re
import subprocess
import sys

LINES = [
    ('обучение трансформеров', r'^(AUTO-|FED-|CORE-|NSFLOW|MIX-|FOURIER|MATHW|PYTHIA|equiv_auto)'),
    ('оценщик под отбором', r'^(EVO-|EVAL-|SCORE-|SELECT-|PRECOND-|TESTER-|TRUST-|OCCOR|OCGEO|OCMIX|OCINT|OCPOST|'
     r'OCREP|OCSHIFT|OCFEAT|OCSHUF|CVO-|DEFER-|CHILD-|KAGGLE-|SMUGGLE-|PERSUADE-|CALIB-|OBSERVER|INV-)'),
    ('согласие голов', r'^(OCDIV|PLATON|SPECTRUM|DIV-|DIVERSE-|PRED-)'),
    ('головы вместе', r'^(CLAUDE-|HIVE-|PEER-|THINK-|LEVEL-|DUEL-|HUMOR-|SELF-|ELEPHANT)'),
    ('игры и арены', r'^(ARENA|POEM|SOLVERS|PLAY-|FACTORIO|ROCKET|GAMES-|REALITY|STREAMS)'),
    ('Linux и дистилляция', r'^(LINUX-|KERNEL|DISTILL)'),
    ('квант изменения', r'^(ORBIT|KV-)'),
    ('луковица и архив', r'^(ONION|UIA)'),
    ('Ной-малыш', r'^(KID|SOCIAL|LADDER|REG32|WEIGHTS|MODLAB|SCHOOL)'),
    ('тензоры и числа', r'^(TENSOR|FMM|NUMERO)'),
]
OTHER = [
    ('луковица и архив', r'^(uia/|gha_(par|cache|out)/(onion|uia|rattle|dwarfs|stand|extra|film|main)|docs/2026-12-(25|26|27|28|29|30|31)_)'),
    ('головы вместе', r'^gha_(par|cache|out)/elephant'),
    ('квант изменения', r'^(docs/2026-12-0[37]_|gha_(par|out)/(orbit|kv))'),
    ('Ной-малыш', r'^(kid/|docs/school|docs/2026-12-1[0-9]_kid|gha_(par|out)/(kid|ladder|reg32|school|social|noah|day))'),
    ('тензоры и числа', r'^(fmm/|gha_(par|out)/(fmm|tensor|numero))'),
]
MACHINE = re.compile(r'^Прогон GitHub Actions|журнал прогона|снимок журнала|журнал исполнителя|^Стенд \d+: круг')


def line_of(exp):
    for name, rx in LINES:
        if re.match(rx, exp):
            return name
    return None


def read():
    out = subprocess.run(['git', 'log', '--all', '--no-merges', '--since=2026-09-16',
                          '--format=@%H%x09%aI%x09%s', '--name-only'], capture_output=True, text=True, check=True).stdout
    cur, com = None, []
    for l in out.split('\n'):
        if l.startswith('@'):
            h, d, t = l[1:].split('\t', 2)
            cur = {'h': h, 'd': d[:10], 't': t, 'f': []}
            com.append(cur)
        elif l and cur:
            cur['f'].append(l.strip('"'))
    return com


def main():
    com = read()
    work = collections.defaultdict(lambda: collections.Counter())
    days = collections.defaultdict(set)
    exps = collections.defaultdict(dict)
    unknown, machine, total = collections.Counter(), 0, 0
    for c in com:
        ids = set()
        for f in c['f']:
            m = re.match(r'experiments/(\d{4}-\d\d-\d\d)_([^/]+)/', f)
            if m:
                ids.add(m.group(2))
                ln = line_of(m.group(2))
                if ln:
                    exps[ln].setdefault(m.group(2), m.group(1))
        if MACHINE.search(c['t']):
            machine += 1
            continue
        total += 1
        lines = {line_of(i) for i in ids}
        for i in ids:
            if line_of(i) is None:
                unknown[i] += 1
        lines.discard(None)
        if not lines:
            for name, rx in OTHER:
                if any(re.match(rx, f) for f in c['f']):
                    lines = {name}
                    break
        lines = lines or {'журналы, инструменты, прочее'}
        for ln in lines:
            work[ln][c['d'][:7]] += 1 / len(lines)
            days[ln].add(c['d'])
    months = sorted({m for w in work.values() for m in w})
    rows = []
    for ln, w in sorted(work.items(), key=lambda x: -sum(x[1].values())):
        rows.append({'line': ln, 'commits': round(sum(w.values()), 1), 'by_month': {m: round(w[m], 1) for m in months},
                     'days': len(days[ln]), 'first': min(days[ln]), 'last': max(days[ln]), 'experiments': len(exps[ln]),
                     'exp_by_month': dict(sorted(collections.Counter(d[:7] for d in exps[ln].values()).items()))})
    res = {'work_commits': total, 'machine_commits': machine, 'months': months, 'rows': rows, 'unknown': dict(unknown)}
    if '--json' in sys.argv:
        with open(sys.argv[sys.argv.index('--json') + 1], 'w', encoding='utf-8') as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
    print('коммитов работы %d, машин %d' % (total, machine))
    print('%-32s %8s %5s  %s  опытов по месяцам' % ('линия', 'коммиты', 'дней', ' '.join(m[2:] for m in months)))
    for r in rows:
        print('%-32s %8.0f %5d  %s  %s' % (r['line'], r['commits'], r['days'],
              ' '.join('%5.0f' % r['by_month'][m] for m in months), r['exp_by_month']))
    if unknown:
        print('не разнесены:', dict(unknown))


if __name__ == '__main__':
    main()
