#!/usr/bin/env python3
"""Куда ушла работа программы: коммиты по линиям, месяцам и периодам, по всем веткам, без слияний.

Запуск: python3 -I docs/2027-01-02_course/count_work.py [--until ДАТА] [--json ФАЙЛ]
        python3 -I docs/2027-01-02_course/count_work.py --brief      одна строка: доли за 14 дней (сводка начала сессии)
Правило: коммит машины — тема начинается с «Прогон GitHub Actions» или содержит «журнал прогона»,
«снимок журнала», «журнал исполнителя». Остальные — коммиты работы.
Линия коммита — по папке опыта (experiments/<дата>_<ID>); нет папки — по папке задания или документа;
не определилась — «журналы, инструменты, прочее». Коммит, задевший опыты двух линий, делится поровну.
Мера грубая: коммит — не час работы. Она показывает, чем занимались, а не сколько это стоило.
Редакция 2, 02.01.2027: папка games/ — к играм (раньше уходила в «прочее», и октябрь выглядел здоровым); счёт по периодам, а не
только по месяцам. Оба промаха нашёл независимый проверяющий (reviewer/rounds/2027-01-02_MAIN_1, R1). work2.json — счёт до правки.
Редакция 3, 02.01.2027: строка сводки называет долю оценщика отдельно. «Основа 15 %» скрывала, что почти вся она — СЛОН (MAIN_2, R8).
"""
import collections
import datetime
import json
import re
import subprocess
import sys

LINES = [
    ('обучение трансформеров', r'^(AUTO-|FED-|PYTHIA|equiv_auto)'),
    # STREAMS — прогнозы настоящих событий, правда от мира (слова автора 12.10.2026); в work.json они стояли среди игр, work2.json — после правки
    ('оценщик под отбором', r'^(JUDGE-|STREAMS-|EVO-|EVAL-|SCORE-|SELECT-|PRECOND-|TESTER-|TRUST-|OCCOR|OCGEO|OCMIX|OCINT|OCPOST|'
     r'OCREP|OCSHIFT|OCFEAT|OCSHUF|CVO-|REVIEW-|REVIEWER-|DEFER-|CHILD-|KAGGLE-|SMUGGLE-|PERSUADE-|CALIB-|OBSERVER|INV-)'),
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
    ('игры и арены', r'^games/'),
]
MAIN = 'оценщик под отбором'
HEADS = ('согласие голов', 'головы вместе')                         # вместе с MAIN — «вся основа»
REST = 'журналы, инструменты, прочее'
# границы выбраны после того, как счёт по дням был увиден; полный ряд по 7 дней — в windows7
PERIODS = [('2026-09-16', '2026-09-30'), ('2026-10-01', '2026-10-12'), ('2026-10-13', '2026-11-15'), ('2026-11-16', '2026-11-22'),
            ('2026-11-23', '2026-11-30'), ('2026-12-01', '2026-12-10'), ('2026-12-11', '2026-12-31')]
MACHINE = re.compile(r'^Прогон GitHub Actions|журнал прогона|снимок журнала|журнал исполнителя|^Стенд \d+: круг')


def line_of(exp):
    for name, rx in LINES:
        if re.match(rx, exp):
            return name
    return None


def read(since='2026-09-16'):
    out = subprocess.run(['git', '-c', 'core.quotepath=off', 'log', '--all', '--no-merges', '--since=' + since,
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


def lines_of(files):
    """(линии коммита, опыты без линии). Папка опыта важнее прочих; без линии — REST."""
    ids = {m.group(1) for f in files for m in [re.match(r'experiments/\d{4}-\d\d-\d\d_([^/]+)/', f)] if m}
    lines = {line_of(i) for i in ids} - {None}
    if not lines:
        for name, rx in OTHER:
            if any(re.match(rx, f) for f in files):
                lines = {name}
                break
    return lines or {REST}, {i for i in ids if line_of(i) is None}


def span(byday, a, b):
    """Доли за дни a…b включительно среди коммитов, у которых линия определилась."""
    w = collections.Counter()
    for d, x in byday.items():
        if a <= d <= b:
            w.update(x)
    al = sum(v for k, v in w.items() if k != REST)
    if not al:
        return {'from': a, 'to': b, 'lined': 0}
    osn = w[MAIN] + sum(w[h] for h in HEADS)
    return {'from': a, 'to': b, 'lined': round(al, 1), 'main_pct': round(100 * w[MAIN] / al, 1),
            'osnova_pct': round(100 * osn / al, 1), 'side_pct': round(100 * (al - osn) / al, 1)}


def brief(days=14, today=None, few=10):
    """Одна строка для сводки начала сессии: куда ушла работа за две недели."""
    today = today or datetime.datetime.now(datetime.timezone.utc).date()
    a = (today - datetime.timedelta(days - 1)).isoformat()
    byday, unknown = collections.defaultdict(collections.Counter), set()
    for c in read((today - datetime.timedelta(days + 1)).isoformat()):
        if MACHINE.search(c['t']) or not a <= c['d'] <= today.isoformat():
            continue
        ls, un = lines_of(c['f'])
        unknown |= un
        for ln in ls:
            byday[c['d']][ln] += 1 / len(ls)
    s = span(byday, a, today.isoformat())
    if s['lined'] < few:
        t = f"курс: за {days} дней коммитов с линией мало ({s['lined']:.0f}) — доли не считаю"
    else:
        t = (f"курс: за {days} дней оценщик {s['main_pct']:.0f} %, работа голов вместе {s['osnova_pct'] - s['main_pct']:.0f} %, "
             f"сторонние линии {s['side_pct']:.0f} % (коммитов с линией — {s['lined']:.0f})")
        if s['side_pct'] > 50:
            t += ' — БОЛЬШЕ ПОЛОВИНЫ: следующий шаг — из основы (docs/PROGRAM.md, §9)'
    if unknown:
        t += '; без линии: ' + ', '.join(sorted(unknown)) + ' — дописать в LINES'
    return t


def main():
    if '--brief' in sys.argv:
        print('  ' + brief())
        return
    until = sys.argv[sys.argv.index('--until') + 1] if '--until' in sys.argv else '9999'
    com = [c for c in read() if c['d'] <= until]
    work = collections.defaultdict(lambda: collections.Counter())
    byday = collections.defaultdict(collections.Counter)
    days = collections.defaultdict(set)
    exps = collections.defaultdict(dict)
    unknown, machine, total, games = collections.Counter(), 0, 0, collections.Counter()
    for c in com:
        for f in c['f']:
            m = re.match(r'experiments/(\d{4}-\d\d-\d\d)_([^/]+)/', f)
            if m and line_of(m.group(2)):
                exps[line_of(m.group(2))].setdefault(m.group(2), m.group(1))
        if MACHINE.search(c['t']):
            machine += 1
            continue
        total += 1
        lines, un = lines_of(c['f'])
        unknown.update(un)
        if lines == {'игры и арены'} and not any(f.startswith('experiments/') for f in c['f']):
            games['все'] += 1
            games['Dota'] += any('dota' in f.lower() for f in c['f'])
        for ln in lines:
            work[ln][c['d'][:7]] += 1 / len(lines)
            byday[c['d']][ln] += 1 / len(lines)
            days[ln].add(c['d'])
    months = sorted({m for w in work.values() for m in w})
    rows = []
    for ln, w in sorted(work.items(), key=lambda x: -sum(x[1].values())):
        rows.append({'line': ln, 'commits': round(sum(w.values()), 1), 'by_month': {m: round(w[m], 1) for m in months},
                     'days': len(days[ln]), 'first': min(days[ln]), 'last': max(days[ln]), 'experiments': len(exps[ln]),
                     'exp_by_month': dict(sorted(collections.Counter(d[:7] for d in exps[ln].values()).items()))})
    # доли среди коммитов, у которых линия определилась (без строки «журналы, инструменты, прочее»)
    lined = collections.defaultdict(collections.Counter, {ln: w for ln, w in work.items() if ln != REST})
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
    last = min(until, max(byday))
    win, d = [], datetime.date.fromisoformat(min(byday))
    while (d + datetime.timedelta(6)).isoformat() <= last:          # скользящее окно в 7 дней, шаг — день
        win.append(span(byday, d.isoformat(), (d + datetime.timedelta(6)).isoformat()))
        d += datetime.timedelta(1)
    res = {'until': last, 'periods': [span(byday, a, b) for a, b in PERIODS], 'all': span(byday, PERIODS[0][0], PERIODS[-1][1]),
           'windows7': win, 'games_folder_only': dict(games), 'work_commits': total, 'machine_commits': machine, 'months': months, 'rows': rows, 'unknown': dict(unknown),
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
    print('всего по линиям %.0f, стороннего %.0f (%.1f %%); из них только папка games/ — %d, Dota — %d' % (
        al, side, 100 * side / al, games['все'], games['Dota']))
    print('\nпо периодам: оценщик / вся основа / стороннее, %')
    for x in (y for y in res['periods'] + [res['all']] if y['lined']):
        print('  %s … %s  %4.0f / %3.0f / %3.0f  из %.0f' % (x['from'], x['to'], x['main_pct'], x['osnova_pct'], x['side_pct'], x['lined']))
    hot = [x for x in win if x['lined'] and x['side_pct'] > 50]
    runs = []
    for x in hot:                                                    # подряд идущие окна — одним куском
        if runs and (datetime.date.fromisoformat(x['from']) - datetime.date.fromisoformat(runs[-1][1])).days == 1:
            runs[-1][1], runs[-1][2] = x['from'], x['to']
        else:
            runs.append([x['from'], x['from'], x['to']])
    print('окна по 7 дней, где стороннего больше половины: ' + '; '.join(f'с {a} по {c}' for a, b, c in runs))
    if unknown:
        print('не разнесены:', dict(unknown))


if __name__ == '__main__':
    main()
