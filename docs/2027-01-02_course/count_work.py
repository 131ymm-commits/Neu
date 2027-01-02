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
    ('обучение трансформеров', r'^(AUTO-|FED-|PYTHIA|equiv_auto)'),
    # STREAMS — прогнозы настоящих событий, правда от мира (слова автора 12.10.2026); в work.json они стояли среди игр, work2.json — после правки
    ('оценщик под отбором', r'^(JUDGE-|STREAMS-|EVO-|EVAL-|SCORE-|SELECT-|PRECOND-|TESTER-|TRUST-|OCCOR|OCGEO|OCMIX|OCINT|OCPOST|'
     r'OCREP|OCSHIFT|OCFEAT|OCSHUF|CVO-|DEFER-|CHILD-|KAGGLE-|SMUGGLE-|PERSUADE-|CALIB-|OBSERVER|INV-)'),
    ('согласие голов', r'^(OCDIV|PLATON|SPECTRUM|DIV-|DIVERSE-|PRED-)'),
    ('головы вместе', r'^(CLAUDE-|HIVE-|PEER-|THINK-|LEVEL-|DUEL-|HUMOR-|SELF-|ELEPHANT)'),
    ('игры и арены', r'^(ARENA|POEM|SOLVERS|PLAY-|FACTORIO|ROCKET|GAMES-|REALITY)'),
    ('Linux и дистилляция', r'^(LINUX-|KERNEL|DISTILL)'),
    ('квант изменения', r'^(ORBIT|KV-)'),
    ('луковица и архив', r'^(ONION|UIA)'),
    ('Ной-малыш', r'^(KID|SOCIAL|LADDER|REG32|WEIGHTS|MODLAB|SCHOOL|CORE-|NSFLOW|MIX-|FOURIER|MATHW)'),  # CORE…MATHW — опыты с малышом, 17–21.12.2026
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
    # доли среди коммитов, у которых линия определилась (без строки «журналы, инструменты, прочее»)
    lined = {ln: w for ln, w in work.items() if ln != 'журналы, инструменты, прочее'}
    share = {}
    for m in months:
        al = sum(w[m] for w in lined.values())
        main_ = lined['оценщик под отбором'][m]
        sup = lined['согласие голов'][m] + lined['головы вместе'][m]
        share[m] = {'lined': round(al, 1), 'main': round(main_, 1), 'main_pct': round(100 * main_ / al, 1) if al else None,
                    'main_and_heads_pct': round(100 * (main_ + sup) / al, 1) if al else None,
                    'side': round(al - main_ - sup, 1), 'side_pct': round(100 * (al - main_ - sup) / al, 1) if al else None,
                    'experiments_main': sum(d[:7] == m for d in exps['оценщик под отбором'].values()),
                    'experiments_all': sum(d[:7] == m for ln in lined for d in exps[ln].values())}
    al = sum(sum(w.values()) for w in lined.values())
    side = al - sum(sum(lined[n].values()) for n in ('оценщик под отбором', 'согласие голов', 'головы вместе'))
    res = {'work_commits': total, 'machine_commits': machine, 'months': months, 'rows': rows, 'unknown': dict(unknown),
           'share': share, 'lined_total': round(al, 1), 'side_total': round(side, 1), 'side_total_pct': round(100 * side / al, 1)}
    if '--json' in sys.argv:
        with open(sys.argv[sys.argv.index('--json') + 1], 'w', encoding='utf-8') as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
    print('коммитов работы %d, машин %d' % (total, machine))
    print('%-32s %8s %5s  %s  опытов по месяцам' % ('линия', 'коммиты', 'дней', ' '.join(m[2:] for m in months)))
    for r in rows:
        print('%-32s %8.0f %5d  %s  %s' % (r['line'], r['commits'], r['days'],
              ' '.join('%5.0f' % r['by_month'][m] for m in months), r['exp_by_month']))
    for m, v in share.items():
        print('%s: коммитов по линиям %.0f; оценщик %.0f (%s %%); вместе с головами %s %%; стороннее %.0f (%s %%); опытов об оценщике %d из %d' % (
            m, v['lined'], v['main'], v['main_pct'], v['main_and_heads_pct'], v['side'], v['side_pct'], v['experiments_main'], v['experiments_all']))
    print('всего по линиям %.0f, стороннего %.0f (%.1f %%)' % (al, side, 100 * side / al))
    if unknown:
        print('не разнесены:', dict(unknown))


if __name__ == '__main__':
    main()
