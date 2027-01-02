# Числа шага 1: только work_table.md и claims.md (материалы шага 1). Запуск: python3 -B step1_counts.py
import re, collections
R = '/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/round1/'
rows = {}
for line in open(R + 'work_table.md', encoding='utf8'):
    c = [x.strip() for x in line.strip().strip('|').split('|')]
    if len(c) == 9 and c[1].isdigit():
        rows[c[0]] = dict(total=int(c[1]), days=int(c[2]), m=[int(x) for x in c[3:8]], started=c[8])
work = {k: v for k, v in rows.items() if not k.startswith('журналы')}
core = ['оценщик под отбором']
near = ['согласие голов', 'головы вместе']
side = [k for k in work if k not in core + near]
T = sum(v['total'] for v in work.values())
print('коммитов работы без журналов', T, '| с журналами', T + rows['журналы, инструменты, прочее']['total'])
for name, ks in (('оценщик', core), ('оценщик+согласие+головы', core + near), ('сторонние', side)):
    s = sum(work[k]['total'] for k in ks)
    print(f'{name:26s} всего {s:5d} = {100*s/T:.1f} %', end=' | ')
    for i, m in enumerate(['2026-09', '2026-10', '2026-11', '2026-12', '2027-01']):
        tm = sum(v['m'][i] for v in work.values()); sm = sum(work[k]['m'][i] for k in ks)
        print(f'{m}: {sm}/{tm} = {100*sm/tm:.1f} %', end='; ')
    print()
st = collections.defaultdict(dict)
for k, v in work.items():
    for m, n in re.findall(r'(\d{4}-\d\d): (\d+)', v['started']): st[m][k] = int(n)
for m in sorted(st): print('начато опытов', m, 'всего', sum(st[m].values()), '| оценщик', st[m].get('оценщик под отбором', 0), '| с головами', sum(st[m].get(k, 0) for k in core + near), dict(st[m]))
# реестр
lines = {'оценщик под отбором': r'HUMOR|EVO-|EVAL-|SCORE-|SELECT-|PRECOND-|TRUST-|OCGEO|OCCOR|OCREP|OCSHIFT|OCINT|OCPOST|OCMIX|CHILD-|KAGGLE-|DEFER-|Наблюдатель|эволюции программ|спорных тестов|зоопарк|голова-оценщик|энергетическая экология',
         'согласие голов': r'PLATON|SPECTRUM|OCDIV|DIVERSE', 'головы вместе': r'HIVE|THINK|SELF-0|ELEPHANT|СЛОН|Протокол Neu|Grok|Специализированные',
         'игры и арены': r'Арена|Dota', 'Linux и дистилляция': r'DISTILL|LINUX', 'обучение трансформеров': r'AUTO-|FED-|трансформер|Выигрыш голов|чистый шум',
         'луковица и архив': r'ONION|UIA|УИА|лукови', 'Ной-малыш': r'KID|LADDER|REG32|WEIGHTS', 'тензоры и числа': r'TENSOR|FMM|NUMERO', 'квант изменения': r'ORBIT'}
cnt = collections.defaultdict(collections.Counter); un = []
for line in open(R + 'claims.md', encoding='utf8'):
    m = re.match(r'- \*\*(C-\d+)\*\*, ([^:]+): (.*)', line)
    if not m: continue
    cid, status, txt = m.groups(); head = txt[:60]; best = None
    for ln, rx in lines.items():
        mm = re.search(rx, txt)
        if mm and (best is None or mm.start() < best[0]): best = (mm.start(), ln)
    if best: cnt[best[1]][status] += 1
    else: un.append(cid)
print('без линии:', un)
tot = collections.Counter()
for ln in lines:
    tot.update(cnt[ln]); w = work.get(ln, {}).get('total', 0)
    print(f'{ln:24s} утверждений {sum(cnt[ln].values()):3d} {dict(cnt[ln])} | коммитов {w} | утверждений на 100 коммитов {100*sum(cnt[ln].values())/w if w else 0:.1f}')
print('всего', sum(tot.values()), dict(tot))
