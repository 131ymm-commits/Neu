"""FMM-01 р3 проверяющего (этап «пилот»): каждое число раздела README «Итоги пилота» (коммит 4511b612) против json вывода
(gha_out/fmm_*/, коммит 4511b612; копия — _tmp/out, хеши — hashes.txt). Значения README переписаны литералами (столбец «readme»),
пересчёт — независимый, по ключам json и строкам B/P/S сырого вывода. Вывод — check_numbers.json и печать «совпало / РАСХОЖДЕНИЕ».
Запуск из папки раунда: PYTHONDONTWRITEBYTECODE=1 python3 check_numbers.py"""
import glob, json, os, re, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, '_tmp', 'out')
J = lambda d, f: json.load(open(os.path.join(O, d, f)))
rows = []
def cmp(name, readme, got, note=''):
    ok = readme == got
    rows.append({'what': name, 'readme': readme, 'json': got, 'match': ok, 'note': note})

# --- цепочка
locks = {d: open(os.path.join(O, d, 'lock.txt')).read() for d in os.listdir(O)}
cmp('заданий', 9, len(locks))
nf = {d: sum(1 for l in t.split('\n') if l.startswith('fmm/') and ' — как в ' in l) for d, t in locks.items()}
cmp('файлов fmm/ в замке (каждое задание)', 12, sorted(set(nf.values()))[0] if len(set(nf.values())) == 1 else sorted(set(nf.values())), 'lock.txt: строки «fmm/… — как в f5a74aa8»')
p3b = {f: J(f'fmm_p3b_{f}', 'p3b.json') for f in ('444', '445', '555')}
cmp('нулевых строк KM (сумма по 12 прогонам)', 0, sum(r['zero_rows'] for j in p3b.values() for r in j['runs'] if r['code'] == 'KM2023'))
cmp('прогонов KM', 12, sum(1 for j in p3b.values() for r in j['runs'] if r['code'] == 'KM2023'))
cpus = sorted({re.search(r'Model name:\s+(.*)', open(os.path.join(O, d, 'revision.txt')).read()).group(1).strip() for d in os.listdir(O)})
cmp('машины', ['AMD EPYC 7763 64-Core Processor', 'AMD EPYC 9V45 96-Core Processor', 'AMD EPYC 9V74 80-Core Processor', 'Intel(R) Xeon(R) 6975P-C'], cpus)
cmp('dry во всех частях', False, any(J(d, f)['dry'] for d in os.listdir(O) for f in os.listdir(os.path.join(O, d)) if f.endswith('.json')))

# --- П1
p1 = J('fmm_p1', 'p1.json'); s1, s0 = p1['summary']['walk1'], p1['summary']['walk0']
cmp('П1 walk1 дошли до 23', 96, s1['reached_23']); cmp('П1 passed', True, p1['criterion']['passed']); cmp('П1 truth', True, p1['criterion']['truth'])
cmp('П1 walk1 медиана итераций до 23', 37194.5, st.median(s1['iters_to_23_sorted'])); cmp('П1 walk1 наибольшее', 462321, max(s1['iters_to_23_sorted']))
cmp('П1 walk0 дошли до 23', 95, s0['reached_23']); cmp('П1 walk0 медиана', 50671, st.median(s0['iters_to_23_sorted'])); cmp('П1 walk0 наибольшее', 7618147, max(s0['iters_to_23_sorted']))
cmp('П1 до ≤ 24 (оба шага)', 200, s1['reached_24_or_less'] + s0['reached_24_or_less'])
cmp('П1 у всех путей flips = итераций (B-поле — flip)', True, all(r['summary']['flips'] == r['summary']['tries'] for r in p1['runs']))

# --- П2а
p2a = J('fmm_p2a', 'p2.json'); cmp('П2а passed', True, p2a['criterion']['passed']); cmp('П2а форматов дошли', 7, sum(1 for v in p2a['criterion']['must'].values() if v[0] == v[1]))
tm = {r['format']: r['summary']['sec'] for r in p2a['runs']}
for f, v, nd in (('222', 0.1, 1), ('223', 0.5, 1), ('224', 4.4, 1), ('225', 13.5, 1), ('333', 59, 0), ('233', 116, 0), ('234', 295, 0)):
    cmp(f'П2а время {f}', v, round(tm[f], nd) if nd else round(tm[f]), 'summary.sec = время, когда заполнен пул s = 200 на целевом ранге (pool.c:36–49), а не первое достижение')

# --- П3а
p3a = J('fmm_p3a', 'p3a.json'); c = p3a['criterion']
cmp('П3а медианы (с плюсами, без)', [49, 54], [c['median_plus'], c['median_noplus']]); cmp('П3а passed', True, c['passed'])
for L, row in ((0, [64, 62, 55.5, 54, 54]), (5000, [64, 62, 56, 52, 49])):
    got = [st.median([r['min_rank_at'][str(T)] for r in p3a['runs'] if r['L'] == L]) for T in (10**4, 10**5, 10**6, 10**7, 10**8)]
    cmp(f'П3а по шагам L={L}', row, got, 'ось — flip (поле B, flip.c:30, 42), а не итерации')
cmp('П3а ранги без плюсов', [52, 53, 53, 53, 54, 54, 55, 55, 55, 56], sorted(r['best'] for r in p3a['runs'] if r['L'] == 0))
cmp('П3а ранги с плюсами', [49] * 6 + [51, 52, 52, 52], sorted(r['best'] for r in p3a['runs'] if r['L'] == 5000))
cmp('П3а плюсов, медиана', 19739, st.median(r['summary']['plus'] for r in p3a['runs'] if r['L'] == 5000))
fps = st.median(r['flips_per_s'] for r in p3a['runs'] if r['L'] == 5000)
cmp('П3а «итераций в секунду», медиана (README 3,0·10⁶)', 3.0e6, round(fps / 1e5) * 1e5, f'это flips_per_s = flips/sec ({fps:.0f}); итераций/с у 6 прогонов на 49 — 2,9·10⁷–5,2·10⁷')

# --- П2б, П2в
p2 = {r['format']: r for d in ('fmm_p2b', 'fmm_p2c') for r in J(d, 'p2.json')['runs']}
ours = {'235': 25, '244': 26, '334': 29, '335': 37, '344': 39, '245': 39, '255': 49, '345': 59, '444': 54, '355': 74, '445': 79, '455': 99, '555': 124}
kmr = {'235': 25, '244': 26, '334': 29, '335': 36, '344': 38, '245': 33, '255': 40, '345': 47, '444': 47, '355': 58, '445': 60, '455': 76, '555': 97}
cmp('П2б/в наш за 60 мин', ours, {f: p2[f]['best'] for f in ours}); cmp('П2б/в KM от школьной', kmr, {f: p2[f]['km_from_standard'] for f in kmr})
cmp('П2б/в школьная = n·m·p', True, all(int(f[0]) * int(f[1]) * int(f[2]) == {'235': 30, '244': 32, '334': 36, '335': 45, '344': 48, '245': 40, '255': 50, '345': 60, '444': 64, '355': 75, '445': 80, '455': 100, '555': 125}[f] for f in ours))
stuck = [f for f in ours if p2[f]['best'] == int(f[0]) * int(f[1]) * int(f[2]) - 1]
cmp('П2б/в «минус один за час»', sorted(['245', '255', '345', '355', '445', '455', '555']), sorted(stuck))
sp = [p2[f]['flips_per_s'] for f in stuck]
cmp('П2б/в скорость у застрявших (README 37 000–109 000)', [37000, 109000], [round(min(sp), -3), round(max(sp), -3)], 'flips_per_s')

# --- П3б
for f, o_, k_ in (('444', [49, 49, 49, 52], [49, 50, 50, 52]), ('445', [65, 65, 66, 66], [64, 65, 65, 66]), ('555', [103, 106, 111, 115], [102, 103, 103, 109])):
    cmp(f'П3б {f} наш', o_, p3b[f]['summary']['ours']); cmp(f'П3б {f} KM', k_, p3b[f]['summary']['KM2023'])
calls = sorted((r['calls'], f, r['seed']) for f, j in p3b.items() for r in j['runs'] if r['code'] == 'KM2023')
cmp('П3б вызовов KM: наименьшее, наибольшее без выброса, выброс', [6207, 11710, (144592, '444', 3203)], [calls[0][0], calls[-2][0], calls[-1]])
cmp('П3б truth', [True] * 3, [j['criterion']['truth'] for j in p3b.values()])

# --- П4
p4 = J('fmm_p4', 'p4.json'); g = {(r['format'], r['walk']): r for r in p4['runs']}
sp4 = {'333': (5.0e6, 6.0e5), '444': (3.5e6, 2.0e5), '455': (2.0e6, 5.4e4), '555': (1.8e6, 4.0e4), '666': (2.3e6, 2.0e4)}
rk4 = {'333': (23, 23), '444': (53, 54), '455': (100, 100), '555': (125, 123), '666': (216, 215)}
def r2(x): e = len(str(int(x))) - 2; return round(x / 10**e) * 10**e
for f in sp4:
    cmp(f'П4 {f} скорость (w0, w1)', sp4[f], (r2(g[(f, 0)]['flips_per_s']), r2(g[(f, 1)]['flips_per_s'])))
    cmp(f'П4 {f} ранг за 60 с (w0, w1)', rk4[f], (g[(f, 0)]['best'], g[(f, 1)]['best']))
cmp('П4 truth', True, p4['criterion']['truth'])

bad = [r for r in rows if not r['match']]
for r in rows: print(('совпало      ' if r['match'] else 'РАСХОЖДЕНИЕ  ') + r['what'], '| README', r['readme'], '| json', r['json'], ('| ' + r['note']) if r['note'] else '')
print(f'\nвсего сверок {len(rows)}, расхождений {len(bad)}')
json.dump({'rows': rows, 'n': len(rows), 'mismatch': len(bad)}, open(os.path.join(HERE, 'check_numbers.json'), 'w'), ensure_ascii=False, indent=1, default=str)
