"""FMM-01, р3 проверяющего (этап «пилот»), ворота 5: самопроверка кода вердиктов и чисел pilot.py, которая добивает живых мутантов
mutants_r3.py (предлагается как fmm/test_fmm_r3.py для кода попытки, рядом с test_fmm_r2.py). Ожидаемые значения — из устройства
и README §5, а не из сравнения с исходником. Код C не собирается и не запускается: части зовутся с подменёнными par/run1/km_loop.
R1 — печать итога, код выхода, поле dry, флаг --dry (ERRORS № 442): «нет вердикта» без сухого прогона не называется сухим прогоном.
  --accept-442 — принять старую надпись (только для прогона на закреплённом коде пилота f5a74aa8; на коде попытки — без флага).
python3 test_fmm_r3.py [ПАПКА_fmm] [--accept-442]   → строки «ок …» / «ПРОВАЛ …», выход 1 при провале.
Копия автора (16.12.2026, после вердиктов р3): файл проверяющего reviewer/rounds/2026-12-16_FMM-01_3/mutants/test_fmm_r3.py
(blob fa50bd8e) внесён без изменений, кроме этих двух строк; патч печати patch_442_print.diff внесён в fmm/pilot.py — поэтому
на нынешнем коде флаг --accept-442 не нужен."""
import contextlib, io, json, os, sys, tempfile
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]; ACC = '--accept-442' in sys.argv
CODE = os.path.abspath(ARGS[0]) if ARGS else os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, CODE)
TMP = tempfile.mkdtemp(prefix='r3_'); tempfile.tempdir = TMP; FAIL = []
def check(name, cond, info=''):
    print(('ок      ' if cond else 'ПРОВАЛ  ') + name + ('' if cond else '  [' + str(info)[:160] + ']'), flush=True)
    if not cond: FAIL.append(name)
def safe(fn):
    try: return fn()
    except Exception as e: return 'EXC ' + type(e).__name__ + ': ' + str(e)[:80]
EXE = {'flip': 'FLIP', 'pool': 'POOL'}; CMD = []; TO = []
def par_rc(bad=()):
    def par(tasks, workers):
        out = {}
        for k, c, o, t in tasks:
            CMD.append((k, [str(x) for x in c[1:]])); TO.append((k, t)); out[k] = {'rc': 1 if k in bad else 0, 'wall': 1.0, 'stderr': ''}
        return out
    return par
def key(o): return os.path.basename(o)[:-4]
# ---------------- R1: main — печать, выход, dry (ERRORS № 442) ----------------
src = open(os.path.join(CODE, 'pilot.py')).read()
def run_main(part, dry, passed, truth):
    ns = {'__name__': 'pilot_r3', '__file__': os.path.join(CODE, 'pilot.py')}
    exec(compile(src.replace('if __name__ == "__main__":', 'def _main():\n    global DRY'), 'pilot.py', 'exec'), ns)
    seen = {}
    def canned(*a, **k):
        seen['DRY'] = ns['DRY']; p = (None if ns['DRY'] else True) if passed == 'dry' else passed
        return {'runs': [], 'criterion': {'rule': 'R', 'truth': truth, 'passed': p}}
    for f in ('p1', 'p2', 'p3a', 'p3b', 'p4'): ns[f] = canned
    ns['build'] = lambda tmp: {}; od = tempfile.mkdtemp(prefix='m_')
    sys.argv = ['pilot.py', part, od] + (['--formats', '444'] if part in ('p2', 'p3b') else []) + (['--dry'] if dry else [])
    buf = io.StringIO(); code = 'нет выхода'
    with contextlib.redirect_stdout(buf):
        try: ns['_main']()
        except SystemExit as e: code = e.code
    line = [l for l in buf.getvalue().split('\n') if '→' in l]
    jd = json.load(open(os.path.join(od, part + '.json'))).get('dry') if os.path.exists(os.path.join(od, part + '.json')) else None
    return (line[0].split('→')[-1].split(' | ')[0].strip() if line else ''), code, jd, seen.get('DRY')
r = safe(lambda: run_main('p1', False, True, True)); check('R1а. печать: критерий выполнен — «прошёл», выход 0', r[0] == 'прошёл' and r[1] == 0, r)
r = safe(lambda: run_main('p1', False, False, True)); check('R1б. печать: критерий не выполнен — «НЕ прошёл»; правда цела — выход 0', r[0] == 'НЕ прошёл' and r[1] == 0, r)
r = safe(lambda: run_main('p3b', False, False, False)); check('R1в. правда провалена — выход 1', r[1] == 1, r)
r = safe(lambda: run_main('p1', True, 'dry', True))
check('R1г. --dry: DRY в модуле, «сухой прогон» в печати, dry = true в json', r[3] is True and 'сухой прогон' in r[0] and r[2] is True, r)
r = safe(lambda: run_main('p2', False, None, True))
check('R1д. часть без цели при настоящем прогоне: dry = false в json; печать не называет её сухим прогоном (ERRORS № 442)',
      r[2] is False and r[3] is False and (ACC or 'сухой прогон' not in r[0]), r)
# ---------------- R2: правда учитывает код выхода прогона ----------------
P = __import__('pilot'); P.DRY = False; REAL_CO = P.check_out
P.check_out = lambda o, fmt: {'ok': True, 'best': 23, 'current': 23, 'traj': [(27, 0), (23, 5)]}; P.par = par_rc(bad={'w1_s1050'})
r = safe(lambda: P.p1(EXE, TMP, 4)); check('R2а. П1: код выхода ≠ 0 при разборном выводе — правда провалена', not isinstance(r, str) and r['criterion']['truth'] is False, r)
P.check_out = lambda o, fmt: {'ok': True, 'best': P.MUST.get(fmt, 40), 'current': 1, 'traj': [(9, 0)]}; P.par = par_rc(bad={'f222_s2001'})
r = safe(lambda: P.p2(EXE, TMP, 4, ['222', '223'], 5)); check('R2б. П2: то же', not isinstance(r, str) and r['criterion']['truth'] is False, r)
def co3(w, wo, cur=None, bad=()):
    def co(o, fmt):
        k = key(o); L = int(k[1:].split('_s')[0]); s = (int(k.split('_s')[1]) - 3001) % 10; v = (w if L > 0 else wo)[s % len(w)]
        return {'ok': not (L > 0 and s in bad), 'best': v, 'current': (cur[s] if cur and L > 0 else v), 'traj': [(64, 0), (v + 2, 10**6), (v, 10**8)]}
    return co
P.check_out = co3([49] * 10, [54] * 10); P.par = par_rc(bad={'L0_s3005'})
r = safe(lambda: P.p3a(EXE, TMP, 4)); check('R2в. П3а: то же', not isinstance(r, str) and r['criterion']['truth'] is False, r)
P.check_out = lambda o, fmt: {'ok': True, 'best': 9, 'current': 9, 'traj': [(9, 0)], 'flips_per_s': 1.0}; P.par = par_rc(bad={'f444_w0'})
r = safe(lambda: P.p4(EXE, TMP, 4, 60)); check('R2г. П4: то же', not isinstance(r, str) and r['criterion']['truth'] is False, r)
# ---------------- R3: П1 — сводка ----------------
def co1(o, fmt):
    k = key(o); kind, s = int(k[1]), int(k.split('_s')[1])
    if k == 'w1_s1001': return {'ok': True, 'best': 22, 'current': 22, 'traj': [(27, 0), (24, 10), (22, 20)]}
    if k == 'w1_s1002': return {'ok': True, 'best': 24, 'current': 24, 'traj': [(27, 0), (24, 10)]}
    if k == 'w1_s1003': return {'ok': False, 'best': 24, 'current': 24, 'traj': [(27, 0), (24, 10)]}
    if k == 'w1_s1004': return {'ok': True, 'best': 25, 'current': 25, 'traj': [(27, 0), (25, 10)]}
    return {'ok': True, 'best': 23, 'current': 23, 'traj': [(27, 0), (24, 10), (23, 10**6 - s)]}
P.check_out = co1; P.par = par_rc(); r = safe(lambda: P.p1(EXE, TMP, 4))
if isinstance(r, str): check('R3. П1: сводка считается', False, r)
else:
    w1 = [x for x in r['runs'] if x['walk'] == 1]; cnt = r['summary']['walk1']['reached_23']
    cons = all((x['iters_to_23'] is None) == (not (x.get('ok') and x.get('best') == 23)) for x in w1)
    check('R3а. П1: время до 23 есть ровно у путей, засчитанных в «дошли до 23» (каскад 24 → 22 — без времени)', cons and cnt == 96, (cnt, [x['iters_to_23'] for x in w1[:2]]))
    check('R3б. П1: «≤ 24» — только пути с правдой и рангом ≤ 24 (24 с правдой — да, 24 без правды и 25 — нет)', r['summary']['walk1']['reached_24_or_less'] == 98, r['summary']['walk1']['reached_24_or_less'])
    it = r['summary']['walk1']['iters_to_23_sorted']
    check('R3в. П1: iters_to_23_sorted отсортирован и совпадает с временами путей', it == sorted(x['iters_to_23'] for x in w1 if x['iters_to_23'] is not None), it[:3])
# ---------------- R4: сухой прогон — критерий не оценивается ----------------
P.DRY = True; P.check_out = co1; r1 = safe(lambda: P.p1(EXE, TMP, 4)); P.check_out = co3([49] * 2, [54] * 2); r3 = safe(lambda: P.p3a(EXE, TMP, 4)); P.DRY = False
check('R4. сухой прогон: у П1 и П3а passed = None', not isinstance(r1, str) and not isinstance(r3, str) and r1['criterion']['passed'] is None and r3['criterion']['passed'] is None,
      (r1 if isinstance(r1, str) else r1['criterion']['passed'], r3 if isinstance(r3, str) else r3['criterion']['passed']))
# ---------------- R5: П2 без цели ----------------
P.check_out = lambda o, fmt: {'ok': True, 'best': 60, 'current': 60, 'traj': [(64, 0), (60, 5)]}; P.par = par_rc()
r = safe(lambda: P.p2(EXE, TMP, 4, ['444', '555'], 5)); check('R5. П2 без форматов с целью (П2б, П2в): passed = None', not isinstance(r, str) and r['criterion']['passed'] is None, r)
# ---------------- R6: П3а ----------------
P.check_out = lambda o, fmt: {'ok': True, 'best': 50, 'current': 50, 'traj': [(64, 0), (55, 10**6), (50, 10**7)]}
r = safe(lambda: P.p3a(EXE, TMP, 4))
check('R6а. П3а: событие трассы ровно на T входит в «наименьший ранг при T»', not isinstance(r, str) and r['runs'][0]['min_rank_at'] == {'10000': 64, '100000': 64, '1000000': 55, '10000000': 50, '100000000': 50},
      None if isinstance(r, str) else r['runs'][0]['min_rank_at'])
P.check_out = co3([49, 49, 49, 49, 56, 56, 49, 49, 49, 49], [54] * 10); r = safe(lambda: P.p3a(EXE, TMP, 4))
check('R6б. П3а: медиана по сортированным рангам (порядок сидов 49×4, 56, 56, 49×4 → 49)', not isinstance(r, str) and r['criterion']['median_plus'] == 49 and r['criterion']['passed'] is True, r if isinstance(r, str) else r['criterion'])
P.check_out = co3([49] * 10, [54] * 10, cur=[60] * 10); r = safe(lambda: P.p3a(EXE, TMP, 4))
check('R6в. П3а: медиана — по лучшей схеме прогона, а не по текущей (лучшая 49, текущая 60)', not isinstance(r, str) and r['criterion']['median_plus'] == 49 and r['criterion']['passed'] is True, r if isinstance(r, str) else r['criterion'])
# ---------------- R7: П3б и km_loop ----------------
stub = os.path.join(TMP, 'kmstub'); os.makedirs(stub); open(os.path.join(stub, 'stub_km.py'), 'w').write('')
KMB = {3201: 52, 3202: 50, 3203: 51, 3204: 49}; OUB = {3101: 53, 3102: 49, 3103: 51, 3104: 50}; real_run1, real_km = P.run1, P.km_loop
def p3b_world(km_bad):
    P.run1 = lambda cmd, outpath, timeout: (TO.append(('p3b_ours', timeout)) or {'rc': 0, 'wall': 1.0, 'stderr': ''})
    P.km_loop = lambda kmbin, fmt, seconds, L, seed0, work, keep: {'code': 'KM2023', 'seed': seed0, 'ok': seed0 not in km_bad, 'best': KMB[seed0]}
    P.check_out = lambda o, fmt: {'ok': True, 'best': OUB[int(os.path.basename(o)[6:10])], 'current': 1, 'traj': []}
    r = safe(lambda: P.p3b(EXE, TMP, 4, '444', 5, stub)); P.run1, P.km_loop = real_run1, real_km; return r
r = p3b_world({3203}); check('R7а. П3б: один прогон KM без правды — правда части провалена', not isinstance(r, str) and r['criterion']['truth'] is False, r if isinstance(r, str) else r['criterion'])
r = p3b_world(set())
check('R7б. П3б: сводка — отсортированные ранги каждого кода; passed = truth у описательной части', not isinstance(r, str) and r['summary'] == {'ours': [49, 50, 51, 53], 'KM2023': [49, 50, 51, 52]}
      and r['criterion']['passed'] is True and r['criterion']['truth'] is True, r if isinstance(r, str) else (r['summary'], r['criterion']))
# km_loop: подменный KM отдаёт ту же схему (тот же ранг) с переставленными строками — сохраняется первая схема наименьшего ранга
ST = [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)]
def fac(x, letter, r_, c, tr=False):
    names = [f'{letter}{(k % c) + 1}{(k // c) + 1}' if tr else f'{letter}{(k // c) + 1}{(k % c) + 1}' for k in range(r_ * c) if x >> k & 1]
    return '(' + '+'.join(names) + ')'
srcf = os.path.join(TMP, 'st.exp'); open(srcf, 'w').write('\n'.join(fac(a, 'a', 2, 2) + '*' + fac(b, 'b', 2, 2) + '*' + fac(c, 'c', 2, 2, tr=True) for a, b, c in ST) + '\n')
fake = os.path.join(TMP, 'fakekm_rot.py')
open(fake, 'w').write("#!/usr/bin/env python3\nimport sys\nf, n, m, p, L, sp, rs, dist, chk, seed = sys.argv[1:11]\n"
                      "lines = [x for x in open(" + repr(srcf) + ").read().split('\\n') if x.strip()]\nk = int(seed) % 7\n"
                      "lines = lines[k:] + lines[:k]\nname = 'kr%s.exp' % seed\nopen(name, 'w').write('\\n'.join(lines) + '\\n')\nprint('%s,%d' % (name, len(lines)))\n")
os.chmod(fake, 0o755); keep = os.path.join(TMP, 'keep.exp')
r = safe(lambda: P.km_loop(fake, '222', 0.3, 1000, 5, os.path.join(TMP, 'kw'), keep))
lines0 = [x for x in open(srcf).read().split('\n') if x.strip()]; k0 = (5 * 10**6) % 7
check('R7в. km_loop: при равном ранге сохраняется первая достигнутая схема (вызов 0), а не последняя', not isinstance(r, str) and r.get('ok') is True and r.get('calls', 0) >= 2
      and open(keep).read().split('\n')[0] == lines0[k0], r if isinstance(r, str) else (r.get('calls'), open(keep).read().split('\n')[0]))
# ---------------- R8, R9: команды П4 и таймауты частей (README §5: предел + 600 с; П1 — 1800 с на путь; П3а — 3600 с) ----------------
P.check_out = lambda o, fmt: {'ok': True, 'best': 9, 'current': 9, 'traj': [(9, 0)], 'flips_per_s': 1.0}; P.par = par_rc(); CMD.clear(); TO.clear()
safe(lambda: P.p4(EXE, TMP, 4, 60))
check('R8. П4: каждая команда несёт предел времени --seconds (60)', len(CMD) == 10 and all(c[-1] == '60' for k, c in CMD), [c[-1] for k, c in CMD][:3])
want = {'p1': {1800}, 'p2': {1500}, 'p3a': {3600}, 'p4': {660}, 'p3b': {605}}; got = {}
for nm, fn, co in (('p1', lambda: P.p1(EXE, TMP, 4), co1), ('p2', lambda: P.p2(EXE, TMP, 4, ['222'], 900), lambda o, fmt: {'ok': True, 'best': 7, 'current': 7, 'traj': [(8, 0), (7, 1)]}),
                   ('p3a', lambda: P.p3a(EXE, TMP, 4), co3([49] * 10, [54] * 10)), ('p4', lambda: P.p4(EXE, TMP, 4, 60), lambda o, fmt: {'ok': True, 'best': 9, 'current': 9, 'traj': [(9, 0)]})):
    TO.clear(); P.check_out = co; safe(fn); got[nm] = {t for _, t in TO}
TO.clear(); p3b_world(set()); got['p3b'] = {t for k, t in TO if k == 'p3b_ours'}
check('R9. таймауты: П1 1800 с, П2 предел + 600, П3а 3600 с, П4 и П3б (наш код) предел + 600', got == want, got)
# ---------------- R10: check_out на построенном выводе (лучшая 7 ≠ текущая 8; flip 150 ≠ итераций 900) ----------------
STD = [(1 << (i * 2 + j), 1 << (j * 2 + k), 1 << (i * 2 + k)) for i in range(2) for j in range(2) for k in range(2)]
fo = os.path.join(TMP, 'built.txt')
open(fo, 'w').write('B 8 0 0\nB 7 120 0.010\nS 7 150 0.020 900 0 0 1 0\n' + ''.join('%x %x %x\n' % t for t in ST) + 'C 8\n' + ''.join('%x %x %x\n' % t for t in STD))
rr = safe(lambda: REAL_CO(fo, '222'))
check('R10. check_out: ok; лучшая — ранг схемы после S (7), текущая — после C (8); трасса (ранг, flip); flip/с = flip / с',
      not isinstance(rr, str) and rr.get('ok') is True and rr.get('best') == 7 and rr.get('current') == 8 and [tuple(x) for x in rr.get('traj', [])] == [(8, 0), (7, 120)]
      and rr.get('flips_per_s') == 7500.0, rr)
# ---------------- второй заход (mutants_r3b.py): R11 команды П4, R12 обвязка KM, R13–R14 check_out ----------------
for dry, sd in ((False, '4001'), (True, '94001')):
    P.DRY = dry; P.par = par_rc(); CMD.clear(); safe(lambda: P.p4(EXE, TMP, 4, 60))
    want4 = sorted([f'f{f}_w{k}', f[0], f[1], f[2], sd, str(10**15), '0', str(k), '0', '60'] for f in ('333', '444', '455', '555', '666') for k in (0, 1))
    check(f'R11{"б" if dry else "а"}. П4{" (сухой прогон)" if dry else ""}: 10 команд — 3×3×3, 4×4×4, 4×5×5, 5×5×5, 6×6×6 × walk 0 и 1, сид {sd}, без предела шагов, L = 0',
          sorted([k] + c for k, c in CMD) == want4, sorted([k] + c for k, c in CMD)[:2])
P.DRY = False
def fake(name, body):
    f = os.path.join(TMP, name); open(f, 'w').write("#!/usr/bin/env python3\nimport sys, shutil\nf, n, m, p, L, sp, rs, dist, chk, seed = sys.argv[1:11]\n" + body); os.chmod(f, 0o755); return f
STD8 = [(1 << (i * 2 + j), 1 << (j * 2 + k), 1 << (i * 2 + k)) for i in range(2) for j in range(2) for k in range(2)]
s7 = os.path.join(TMP, 's7.exp'); open(s7, 'w').write(open(srcf).read())
s8 = os.path.join(TMP, 's8.exp'); open(s8, 'w').write('\n'.join(fac(a, 'a', 2, 2) + '*' + fac(b, 'b', 2, 2) + '*' + fac(c, 'c', 2, 2, tr=True) for a, b, c in STD8) + '\n')
ident = fake('ident.py', "name = 'id%s.exp' % seed\nshutil.copy(f, name)\nprint('%s,%d' % (name, len([x for x in open(f) if x.strip()])))\n")
better = fake('better.py', "name = 'bw%s.exp' % seed\nsrc = " + repr(s7) + " if int(seed) % 10**6 == 0 else " + repr(s8) + "\nshutil.copy(src, name)\nprint('%s,%d' % (name, len([x for x in open(src) if x.strip()])))\n")
ki = os.path.join(TMP, 'ki.exp'); r = safe(lambda: P.km_loop(ident, '222', 0.25, 1000, 7, os.path.join(TMP, 'wi'), ki))
check('R12а. km_loop: KM, который ничего не меняет, — старт в записи KM верен по нашей правде (ok), ранг 2·2·2 = 8, трасса пуста',
      not isinstance(r, str) and r['ok'] is True and r['best'] == 8 and r['traj_rank_sec_calls'] == [] and r['calls'] >= 2 and len([x for x in open(ki) if x.strip()]) == 8, r)
kb = os.path.join(TMP, 'kb.exp'); r = safe(lambda: P.km_loop(better, '222', 0.25, 1000, 7, os.path.join(TMP, 'wb'), kb))
check('R12б. km_loop: вызов 0 даёт 7, следующие — 8: лучшая схема (7) не удалена и сохранена; трасса — только улучшения [(7, …, 1)]',
      not isinstance(r, str) and r['ok'] is True and r['best'] == 7 and r['calls'] >= 2 and [(x[0], x[2]) for x in r['traj_rank_sec_calls']] == [(7, 1)]
      and len([x for x in open(kb) if x.strip()]) == 7, r)
fz = os.path.join(TMP, 'zero.txt')
open(fz, 'w').write('B 8 0 0\nS 8 0 0.000 0 0 0 0 0\n' + ''.join('%x %x %x\n' % t for t in STD) + 'C 8\n' + ''.join('%x %x %x\n' % t for t in STD))
r = safe(lambda: REAL_CO(fz, '222'))
check('R13. check_out: нулевое время в сводке — flip/с = None, без падения', not isinstance(r, str) and r.get('ok') is True and r.get('flips_per_s') is None, r)
fi = os.path.join(TMP, 'irr.txt'); cur9 = [(STD[0][0], STD[0][1], STD[0][2] ^ 0x2), (STD[0][0], STD[0][1], 0x2)] + STD[1:]
open(fi, 'w').write('B 8 0 0\nB 7 120 0.010\nS 7 150 0.020 900 0 0 1 0\n' + ''.join('%x %x %x\n' % t for t in ST) + 'C 9\n' + ''.join('%x %x %x\n' % t for t in cur9))
r = safe(lambda: REAL_CO(fi, '222'))
check('R14. check_out: несводимость — у лучшей схемы (Штрассен, несводима), а не у текущей (9 слагаемых, два с общими a и b)',
      not isinstance(r, str) and r.get('ok') is True and r.get('current') == 9 and r.get('best_irreducible') is True, r)
print('ИТОГ:', 'всё прошло' if not FAIL else f'провалов {len(FAIL)}')
sys.exit(1 if FAIL else 0)
