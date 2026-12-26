"""Наборы случаев. Правда - вывод исходной программы (для команд) или эталона ref1 поверх исходных программ (для заданий на стыке).
Каждый случай гоняется дважды с разным PYTHONHASHSEED; что не повторилось - выбрасывается. Открытые и закрытые - случайные из одного котла (у заданий - по видам).
Запуск на раннере: python3 sets.py ПАПКА [--only имя,имя]"""
import argparse, base64, collections, hashlib, json, lzma, os, random, subprocess, sys

import box as B, judge as J

ROOT = os.path.dirname(B.HERE)
PKGS = {'shyaml': ['shyaml'], 'cfn-flip': ['cfn_flip', 'cfn_clean', 'cfn_tools'], 'remarshal': ['remarshal'], 'yamale': ['yamale'], 'csvtomd': ['csvtomd'], 'jtbl': ['jtbl'], 'ydiff': ['ydiff'], 'rst-lint': ['restructuredtext_lint']}
SIZE = {'программа': (40, 160), 'стык': (12, 60)}   # открытых, закрытых
SEED = 20261225


def dump(path):
    r = subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--read-only', '--tmpfs', '/tmp', '-v', f'{os.path.abspath(path)}:/gen/gen.py:ro', 'onion01:libs', 'python3', '-I', '/opt/bench/dump_cases.py', '/gen/gen.py'], capture_output=True, env=B.CLEAN)
    if r.returncode: raise RuntimeError(f'{path}: ' + r.stderr.decode('utf-8', 'replace')[-1500:])
    return json.loads(r.stdout)


def key(c): return json.dumps([c['args'], c['stdin'], sorted(c['files'].items())])


def sift(name, raw):
    """Правила памятки: повторы, запрещённые опции, размеры."""
    out, seen, drop = [], set(), collections.Counter()
    for c in raw:
        k = key(c); size = len(base64.b64decode(c['stdin'] or '')) + sum(len(base64.b64decode(v)) for v in c['files'].values())
        why = ('повтор' if k in seen else 'справка или версия' if {'--help', '--version', '-h', '-V'} & set(c['args']) and name not in ('jtbl',) else 'вход больше 4 КБ' if size > 4096
               else 'путь наружу' if any(f.startswith('/') or '..' in f.split('/') for f in c['files']) else None)
        if why: drop[why] += 1; continue
        seen.add(k); out.append({'id': f'{len(out):03d}', **c})
    return out, drop


def truth(box, image, ws, cmd, cases, name):
    a = box.cases(image, ws, {'cmd': cmd, 'env': {'PYTHONHASHSEED': '0'}, 'procs': 4, 'timeout': 10, 'cases': [J.bare(c) for c in cases]})
    b = box.cases(image, ws, {'cmd': cmd, 'env': {'PYTHONHASHSEED': '1'}, 'procs': 4, 'timeout': 10, 'cases': [J.bare(c) for c in cases]})
    good, drop, notes = [], collections.Counter(), []
    for c, x, y in zip(cases, a, b):
        why = 'завис' if x['timeout'] or y['timeout'] else 'не повторяется' if (x['out'], x['code']) != (y['out'], y['code']) else 'вывод больше 8 КБ' if len(base64.b64decode(x['out'])) > 8192 else 'медленно' if x['ms'] > 4000 else None
        if why: drop[why] += 1; notes.append({'id': c['id'], 'kind': c['kind'], 'args': c['args'], 'почему': why}); continue
        good.append({**c, 'stdout': x['out'], 'code': x['code'], 'err': x['err'][-400:], 'ms': x['ms']})
    return good, drop, notes


def split(cases, kind, rng):
    """Случаев с ошибкой и пустым выводом - не больше 15 %. У программы видов больше сотни, многие по одному случаю: открытые - простая случайная выборка.
    У задания видов 6-10: в открытых есть каждый вид (кроме видов из одного случая), остальное случайно."""
    no, nh = SIZE[kind]; empty = [c for c in cases if c['code'] and not c['stdout']]; full = [c for c in cases if not (c['code'] and not c['stdout'])]
    rng.shuffle(empty); keep = full + empty[:int(0.15 * (no + nh))]; rng.shuffle(keep)
    if kind == 'программа': return keep[:no], keep[no:no + nh], keep[no + nh:]
    by = collections.defaultdict(list)
    for c in keep: by[c['kind']].append(c)
    kinds = sorted(by); rng.shuffle(kinds); op = []
    while len(op) < no and any(len(by[k]) > 1 for k in kinds):   # по одному случаю каждого вида по кругу; последний случай вида - в закрытые
        for k in kinds:
            if len(op) < no and len(by[k]) > 1: op.append(by[k].pop())
    rest = [c for k in kinds for c in by[k]]; rng.shuffle(rest)
    return op, rest[:nh], rest[nh:]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--only'); a = ap.parse_args()
    box = B.Docker(); only = set(a.only.split(',')) if a.only else None; os.makedirs(a.out + '/sets', exist_ok=True); rep = {}
    jobs = [('программа', p, f'{ROOT}/cases/{p}.py') for p in J.PROGS] + [('стык', t, f'{ROOT}/tasks/{t}/gen.py') for t in sorted(os.listdir(ROOT + '/tasks'))]
    for kind, name, gen in jobs:
        if (only and name not in only) or not os.path.exists(gen): continue
        r = rep[name] = {'род': kind}
        try:
            raw = dump(gen); cases, d1 = sift(name, raw); ws = f'{ROOT}/tasks/{name}' if kind == 'стык' else None
            cmd = [name] if kind == 'программа' else ['python3', '/work/ref1.py']
            good, d2, notes = truth(box, 'orig', ws, cmd, cases, name)
            op, hid, res = split(good, kind, random.Random(f'{SEED}/{name}'))
            r.update({'случаев у автора': len(raw), 'выброшено': dict(d1 + d2), 'годных': len(good), 'открытых': len(op), 'закрытых': len(hid), 'запас': len(res), 'видов': len({c['kind'] for c in good}),
                      'коды': dict(collections.Counter(str(c['code']) for c in good)), 'пустых с ошибкой': sum(1 for c in good if c['code'] and not c['stdout']), 'сбои Python': sum('Traceback' in c['err'] for c in good),
                      'мс медиана': sorted(c['ms'] for c in good)[len(good) // 2] if good else None, 'замечания': notes[:20]})
            r['примеры сбоев Python'] = [{'id': c['id'], 'kind': c['kind'], 'args': c['args'], 'err': c['err'][-300:]} for c in good if 'Traceback' in c['err']][:8]
            if kind == 'программа':
                r['покрытие'] = cover(name, op + hid)
            else:
                allc = op + hid + res
                for f, cm in (('ref2.py', ['python3', '/work/ref2.py']), ('pipe.sh', ['sh', '/work/pipe.sh'])):
                    if not os.path.exists(f'{ws}/{f}'): continue
                    x = J.run(box, 'orig', ws, cm, allc, timeout=10); bad = [(c, y) for c, y in zip(allc, x) if not y['ok']]
                    r[f] = {'сошлось': len(allc) - len(bad), 'из': len(allc), 'виды промахов': dict(collections.Counter(c['kind'] for c, _ in bad))}
                    if f == 'ref2.py': r[f]['промахи'] = J.report(name, [c for c, _ in bad], [y for _, y in bad], 6) if bad else ''
            blob = json.dumps({'имя': name, 'род': kind, 'открытые': op, 'закрытые': hid, 'запас': res}, ensure_ascii=False, sort_keys=True).encode()
            open(f'{a.out}/sets/{name}.json.xz', 'wb').write(lzma.compress(blob, preset=9)); r['sha256'] = hashlib.sha256(blob).hexdigest()
        except Exception as e: r['ошибка'] = f'{type(e).__name__}: {str(e)[-1500:]}'
        print(name, json.dumps({k: v for k, v in r.items() if k not in ('замечания', 'примеры сбоев Python', 'покрытие', 'sha256')}, ensure_ascii=False)[:900], flush=True)
        if 'покрытие' in r: print('   покрытие', {f: f'{v["пройдено"]}/{v["строк"]}' for f, v in r['покрытие'].items() if v['строк'] > 3}, flush=True)
        json.dump(rep, open(a.out + '/report.json', 'w'), ensure_ascii=False, indent=1)


def cover(name, cases):
    import tempfile
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        os.makedirs(t + '/cases'); os.makedirs(t + '/out'); os.chmod(t, 0o755)
        json.dump({'name': name, 'pkgs': PKGS[name], 'cases': [J.bare(c) for c in cases]}, open(t + '/cases/job.json', 'w'))
        r = subprocess.run(['docker', 'run', '--rm', '--init', *B.Docker().flags([(t + '/cases', '/cases', 'ro'), (t + '/out', '/out', 'rw')], None), 'onion01:cover', 'python3', '/opt/bench/cover.py'], capture_output=True, env=B.CLEAN)
        if r.returncode: return {'ошибка': {'строк': 0, 'пройдено': 0, 'мимо': [], 'пройденные': [], 'текст': r.stderr.decode('utf-8', 'replace')[-600:]}}
        return {k: v for f, v in json.load(open(t + '/out/results.json')).items() if '/test' not in (k := f.split('site-packages/')[-1])}


if __name__ == '__main__': main()
