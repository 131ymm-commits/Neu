"""Зонд второго захода: одинаковые входы исходнику и мутанту, вывод — json для разности. Код C и код KM не запускаются:
par подменён (команды П4), KM — подменные программы на Python (тождественная, улучшающая-затем-худшая), check_out — построенные файлы.
python3 probe_r3b.py ПАПКА_fmm → json"""
import json, os, sys, tempfile
CODE = os.path.abspath(sys.argv[1]); sys.path.insert(0, CODE); TMP = tempfile.mkdtemp(prefix='pb_'); tempfile.tempdir = TMP
import pilot as P  # noqa: E402
out = {}
def safe(fn):
    try: return fn()
    except Exception as e: return 'EXC ' + type(e).__name__
CMD = []
def par(tasks, workers):
    for k, c, o, t in tasks: CMD.append([k] + [str(x) for x in c[1:]] + [t])
    return {k: {'rc': 0, 'wall': 1.0, 'stderr': ''} for k, c, o, t in tasks}
REAL_CO = P.check_out; P.par = par; P.check_out = lambda o, fmt: {'ok': True, 'best': 9, 'current': 9, 'traj': [(9, 0)]}
for dry in (False, True):
    P.DRY = dry; CMD.clear(); safe(lambda: P.p4({'flip': 'F', 'pool': 'Q'}, TMP, 4, 60)); out[f'p4_cmds_dry{dry}'] = sorted(CMD)
P.DRY = False
ST = [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)]
STD = [(1 << (i * 2 + j), 1 << (j * 2 + k), 1 << (k * 2 + i)) for i in range(2) for j in range(2) for k in range(2)]
def fac(x, letter, tr=False):
    names = [f'{letter}{(k % 2) + 1}{(k // 2) + 1}' if tr else f'{letter}{(k // 2) + 1}{(k % 2) + 1}' for k in range(4) if x >> k & 1]
    return '(' + '+'.join(names) + ')'
def exp_text(sch): return '\n'.join(fac(a, 'a') + '*' + fac(b, 'b') + '*' + fac(c, 'c', tr=True) for a, b, c in sch) + '\n'
s7 = os.path.join(TMP, 's7.exp'); open(s7, 'w').write(exp_text(ST)); s8 = os.path.join(TMP, 's8.exp'); open(s8, 'w').write(exp_text(STD))
def fake(name, body):
    f = os.path.join(TMP, name); open(f, 'w').write("#!/usr/bin/env python3\nimport sys, shutil\nf, n, m, p, L, sp, rs, dist, chk, seed = sys.argv[1:11]\n" + body); os.chmod(f, 0o755); return f
ident = fake('ident.py', "name = 'id%s.exp' % seed\nshutil.copy(f, name)\nprint('%s,%d' % (name, len([x for x in open(f) if x.strip()])))\n")
better = fake('better.py', "name = 'bw%s.exp' % seed\nsrc = " + repr(s7) + " if int(seed) % 10**6 == 0 else " + repr(s8) + "\nshutil.copy(src, name)\nprint('%s,%d' % (name, len([x for x in open(src) if x.strip()])))\n")
def km(prog, tag):
    keep = os.path.join(TMP, tag + '_keep.exp'); r = safe(lambda: P.km_loop(prog, '222', 0.25, 1000, 7, os.path.join(TMP, tag), keep))
    if isinstance(r, str): return r
    return {'ok': r['ok'], 'best': r['best'], 'best_reported': r['best_reported'], 'traj_ranks': [x[0] for x in r['traj_rank_sec_calls']],
            'traj_calls': [x[2] for x in r['traj_rank_sec_calls']], 'keep_lines': len([x for x in open(keep) if x.strip()]) if os.path.exists(keep) else None}
out['km_ident'] = km(ident, 'id'); out['km_better'] = km(better, 'bw')
STD2 = [(1 << (i * 2 + j), 1 << (j * 2 + k), 1 << (i * 2 + k)) for i in range(2) for j in range(2) for k in range(2)]
fo = os.path.join(TMP, 'z.txt')
open(fo, 'w').write('B 8 0 0\nS 8 0 0.000 0 0 0 0 0\n' + ''.join('%x %x %x\n' % t for t in STD2) + 'C 8\n' + ''.join('%x %x %x\n' % t for t in STD2))
r = safe(lambda: REAL_CO(fo, '222')); out['co_sec0'] = r if isinstance(r, str) else {k: r[k] for k in ('ok', 'best', 'flips_per_s', 'best_irreducible')}
fo2 = os.path.join(TMP, 'w.txt')
open(fo2, 'w').write('B 8 0 0\nB 7 120 0.010\nS 7 150 0.020 900 0 0 1 0\n' + ''.join('%x %x %x\n' % t for t in [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)])
          + 'C 9\n' + ''.join('%x %x %x\n' % t for t in [(STD2[0][0], STD2[0][1], STD2[0][2] ^ 0x2), (STD2[0][0], STD2[0][1], 0x2)] + STD2[1:]))
r = safe(lambda: REAL_CO(fo2, '222')); out['co_irr'] = r if isinstance(r, str) else {k: r[k] for k in ('ok', 'best', 'current', 'best_irreducible')}
print(json.dumps(out, ensure_ascii=False, default=str))
