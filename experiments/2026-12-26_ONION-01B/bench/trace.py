"""ONION-01B: наблюдение за исполнением - готовые тела пилота и исходные программы. Денег не стоит, модель не вызывается.
Тела - на закрытых случаях, как мера 1 пилота; исходные - на открытых и закрытых: у них важно, до каких библиотек они доходят.
Запуск на раннере: python3 trace.py ВЫХОД НАБОРЫ ТЕЛО.json.xz [ТЕЛО ...]"""
import json, lzma, os, subprocess, sys, tempfile

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PILOT = os.path.join(os.path.dirname(HOME), '2026-12-25_ONION-01', 'bench'); sys.path.insert(0, PILOT)
import box as B, judge as J                                    # noqa: E402
from pilot import mod, put                                     # noqa: E402
from sets import PKGS                                          # noqa: E402

INSIDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'trace_inside.py'); SITE = '/usr/local/lib/python3.13/site-packages/'; PY = '/usr/local/lib/python3.13/'


def watch(commands, own, lib, image='libs', files=None, local=False):
    """commands: имя -> (файл команды, случаи с ответами). own и lib - начала путей внутри контейнера; у тела папка /work/body. Возвращает запись наблюдения и долю верных ответов."""
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        os.chmod(t, 0o755); os.makedirs(t + '/cases'); os.makedirs(t + '/out')
        if files is not None: put(t + '/body', files)
        w = (lambda p: p.replace('/work/', t + '/')) if local else (lambda p: p)
        job = {'env': {'PYTHONHASHSEED': '0', **({'PYTHONPATH': w('/work/body')} if files is not None else {})}, 'bench': B.INSIDE if local else '/opt/bench', 'свои': [w(p) for p in own], 'библиотеки': lib,
               'команды': {n: {'script': w(f), 'cases': [J.bare(c) for c in v]} for n, (f, v) in commands.items()}}
        json.dump(job, open(t + '/cases/job.json', 'w'))
        if local: cmd = [sys.executable, '-I', INSIDE, t + '/cases/job.json', t + '/out/results.json', t]
        else:
            m = [(t + '/cases', '/cases', 'ro'), (t + '/out', '/out', 'rw'), (INSIDE, '/opt/trace_inside.py', 'ro')] + ([(t + '/body', '/work/body', 'ro')] if files is not None else [])
            cmd = ['docker', 'run', '--rm', '--init', *B.Docker().flags(m, None), f'onion01:{image}', 'python3', '-I', '/opt/trace_inside.py', '/cases/job.json', '/out/results.json']
        r = subprocess.run(cmd, capture_output=True, env=B.CLEAN, timeout=3000)
        if r.returncode: raise RuntimeError(r.stderr.decode('utf-8', 'replace')[-900:])
        j = json.loads(open(t + '/out/results.json').read().replace(t + '/', '/work/') if local else open(t + '/out/results.json').read())
    for n, (_, v) in commands.items(): j['команды'][n]['верно'] = sum(j['команды'][n]['ответы'][c['id']] == [c['code'], c['stdout'], False] for c in v) / len(v); del j['команды'][n]['ответы']
    return j


def body(files, four, sets, local=False): return watch({p: (f'/work/body/commands/{mod(p)}.py', sets[p]) for p in four}, ['/work/body/'], [], 'libs', files, local)


def original(p, cases):
    own = [SITE + (n + '.py' if n in ('shyaml', 'ydiff') else n + '/') for n in PKGS[p]]
    return watch({p: ('/usr/local/bin/' + p, cases)}, own, [PY], 'orig')


def main():
    out, sets, *bodies = sys.argv[1:]; S = {p: J.load_set(f'{sets}/sets/{p}.json.xz') for p in PKGS}; res = {'тела': {}, 'исходные': {}}
    for f in bodies:
        s = json.loads(lzma.open(f).read()); j = body(s['тело'], s['порядок'], {p: S[p]['закрытые'] for p in s['порядок']}); res['тела'][f'{s["модель"]} {os.path.basename(f)[:-10]}'] = j; print(f, {n: round(c['верно'], 4) for n, c in j['команды'].items()}, flush=True)
    for p in PKGS: j = original(p, S[p]['открытые'] + S[p]['закрытые']); res['исходные'][p] = j; c = j['команды'][p]; print(p, 'верно', round(c['верно'], 4), 'функций библиотек', len(c['библиотеки']), 'процессов', c['процессов'], flush=True)
    os.makedirs(out, exist_ok=True); open(f'{out}/trace.json.xz', 'wb').write(lzma.compress(json.dumps(res, ensure_ascii=False).encode(), preset=9))


if __name__ == '__main__': main()
