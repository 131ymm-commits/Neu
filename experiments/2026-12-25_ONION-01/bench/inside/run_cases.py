"""Внутри контейнера: прогнать случаи и записать вывод. Ожидаемых ответов здесь нет - сравнивает снаружи judge.py.
Вход: /cases/job.json {"cmd": [...], "env": {...}, "procs": 4, "timeout": 5, "cases": [{"id", "args", "stdin", "files"}]}. Выход: /out/results.json."""
import base64, json, os, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

ENV = {'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': '/tmp', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8', 'TERM': 'dumb', 'PYTHONDONTWRITEBYTECODE': '1'}
LIMIT = 262_144


def unb(x):
    return base64.b64decode(x) if x is not None else b''


def one(case, cmd, env, timeout, root, state):
    if state['stop']: return {'id': case['id'], 'code': None, 'out': '', 'err': 'прервано: слишком много зависаний', 'ms': 0, 'timeout': True}
    d = os.path.join(root, 'c', case['id']); o = os.path.join(root, 'o', case['id'])
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d); os.makedirs(os.path.dirname(o), exist_ok=True)
    for name, data in case['files'].items():
        p = os.path.join(d, name); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f: f.write(unb(data))
    with open(o + '.in', 'wb') as f: f.write(unb(case['stdin']))
    t = time.monotonic(); late = False
    with open(o + '.in', 'rb') as fi, open(o + '.out', 'wb') as fo, open(o + '.err', 'wb') as fe:
        p = subprocess.Popen(['/bin/sh', '-c', 'ulimit -f 4096; exec "$@"', 'sh', *cmd, *case['args']], cwd=d, env=env, stdin=fi, stdout=fo, stderr=fe, start_new_session=True)
        try: code = p.wait(timeout)
        except subprocess.TimeoutExpired: late = True; code = None
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        p.wait()
    with open(o + '.out', 'rb') as f: out = f.read(LIMIT + 1)
    with open(o + '.err', 'rb') as f: err = f.read(LIMIT)[-2000:]
    if late:
        state['late'] += 1
        if state['late'] >= 12: state['stop'] = True
    shutil.rmtree(d, ignore_errors=True)
    for e in ('.in', '.out', '.err'): os.unlink(o + e)
    return {'id': case['id'], 'code': code, 'out': base64.b64encode(out).decode(), 'err': err.decode('utf-8', 'replace'), 'ms': round(1000 * (time.monotonic() - t)), 'timeout': late}


def main(job_path, out_path, root='/tmp'):
    job = json.load(open(job_path)); env = {**ENV, **job.get('env', {})}; state = {'late': 0, 'stop': False}
    with ThreadPoolExecutor(job.get('procs', 4)) as ex:
        res = list(ex.map(lambda c: one(c, job['cmd'], env, job.get('timeout', 5), root, state), job['cases']))
    with open(out_path, 'w') as f: json.dump(res, f)


if __name__ == '__main__': main(*sys.argv[1:])
