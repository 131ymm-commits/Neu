"""Песочница. Docker - на раннере: без сети, без прав, корень только для чтения, ключа в окружении нет. Local - без контейнера, только для заглушек в проверках стенда."""
import json, os, shutil, subprocess, sys, tempfile, threading, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
INSIDE = os.path.join(HERE, 'inside')
CLEAN = {k: v for k, v in os.environ.items() if not k.startswith(('ANTHROPIC', 'GITHUB_TOKEN', 'ACTIONS_'))}   # дочерним процессам ключ не передаётся


def _run(cmd, data=None, timeout=300, env=None):
    return subprocess.run(cmd, input=data, capture_output=True, timeout=timeout, env=env or CLEAN)


class Docker:
    kind = 'docker'
    gate = threading.Semaphore(2)     # одновременно судят не больше двух контейнеров: иначе случаи тормозят друг друга и выходят за время

    def flags(self, mounts, env):
        f = ['--network', 'none', '--memory', '1500m', '--pids-limit', '256', '--read-only', '--tmpfs', '/tmp:exec,size=400m,mode=1777', '--cap-drop', 'ALL',
             '--security-opt', 'no-new-privileges', '--user', f'{os.getuid()}:{os.getgid()}', '-e', 'HOME=/tmp', '-e', 'LANG=C.UTF-8', '-e', 'PYTHONDONTWRITEBYTECODE=1', '-e', 'TERM=dumb']
        for src, dst, mode in mounts: f += ['-v', f'{os.path.abspath(src)}:{dst}:{mode}']
        for k, v in (env or {}).items(): f += ['-e', f'{k}={v}']
        return f

    def start(self, image, ws, env=None, ro=()):
        """ws - рабочая папка модели (запись); ro - имена папок внутри неё, которые модель только читает."""
        name = 'onion-' + uuid.uuid4().hex[:12]
        m = [(ws, '/work', 'rw')] + [(os.path.join(ws, d), f'/work/{d}', 'ro') for d in ro]
        r = _run(['docker', 'run', '-d', '--rm', '--init', '--name', name, '--cpus', '2', *self.flags(m, env), '-w', '/work', f'onion01:{image}', 'sleep', '14400'])
        if r.returncode: raise RuntimeError('контейнер не запустился: ' + r.stderr.decode()[-500:])
        return name

    def stop(self, name): _run(['docker', 'rm', '-f', name], timeout=60)

    def _exec(self, name, script, req, timeout):
        r = _run(['docker', 'exec', '-i', '-w', '/work', name, 'python3', '-I', f'/opt/bench/{script}'], json.dumps(req).encode(), timeout + 60)
        if r.returncode or not r.stdout: raise RuntimeError(f'{script}: код {r.returncode} ' + r.stderr.decode('utf-8', 'replace')[-500:])
        return json.loads(r.stdout)

    def sh(self, name, command, timeout=60): return self._exec(name, 'sh.py', {'command': command, 'timeout': timeout}, timeout)

    def edit(self, name, req): return self._exec(name, 'edit.py', req, 30)

    def cases(self, image, ws, job, timeout=900):
        """Отдельный одноразовый контейнер: рабочая папка - только для чтения, входы случаев - только для чтения."""
        with tempfile.TemporaryDirectory(prefix='onion-') as t:
            os.makedirs(t + '/cases'); os.makedirs(t + '/out'); os.chmod(t, 0o755)
            json.dump(job, open(t + '/cases/job.json', 'w'))
            m = [(t + '/cases', '/cases', 'ro'), (t + '/out', '/out', 'rw')] + ([(ws, '/work', 'ro')] if ws else [])
            with self.gate: r = _run(['docker', 'run', '--rm', '--init', *self.flags(m, None), f'onion01:{image}', 'python3', '-I', '/opt/bench/run_cases.py', '/cases/job.json', '/out/results.json'], timeout=timeout)
            if r.returncode or not os.path.exists(t + '/out/results.json'): raise RuntimeError('исполнитель случаев: ' + r.stderr.decode('utf-8', 'replace')[-800:])
            return json.load(open(t + '/out/results.json'))


class Local:
    """Только для заглушек: те же скрипты, без контейнера. /work в командах подменяется настоящей папкой."""
    kind = 'local'

    def __init__(self): self.ws = {}

    def start(self, image, ws, env=None, ro=()):
        name = uuid.uuid4().hex[:8]; self.ws[name] = (os.path.abspath(ws), {**CLEAN, **{k: v.replace('/work', os.path.abspath(ws)) for k, v in (env or {}).items()}, 'WORK': os.path.abspath(ws), 'CWD_FILE': tempfile.mktemp()}); return name

    def stop(self, name): self.ws.pop(name, None)

    def _exec(self, name, script, req):
        ws, env = self.ws[name]
        r = _run([sys.executable, os.path.join(INSIDE, script)], json.dumps(req).replace('/work', ws).encode(), 120, env)
        if r.returncode or not r.stdout: raise RuntimeError(r.stderr.decode()[-500:])
        return json.loads(r.stdout)

    def sh(self, name, command, timeout=60): return self._exec(name, 'sh.py', {'command': command, 'timeout': timeout})

    def edit(self, name, req): return self._exec(name, 'edit.py', req)

    def cases(self, image, ws, job, timeout=900):
        with tempfile.TemporaryDirectory(prefix='onion-') as t:
            w = os.path.abspath(ws) if ws else ''
            json.dump(json.loads(json.dumps(job).replace('/work', w)), open(t + '/job.json', 'w'))
            r = _run([sys.executable, os.path.join(INSIDE, 'run_cases.py'), t + '/job.json', t + '/results.json', t], timeout=timeout)
            if r.returncode: raise RuntimeError(r.stderr.decode()[-800:])
            return json.load(open(t + '/results.json'))


def fresh(path):
    shutil.rmtree(path, ignore_errors=True); os.makedirs(path); return path
