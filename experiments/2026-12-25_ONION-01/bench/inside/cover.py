"""Внутри контейнера cover: покрытие строк исходной программы её случаями. Вход: /cases/job.json (cmd = имя команды, pkgs = модули). Выход: /out/results.json."""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, '/opt/bench')
from run_cases import ENV, one

job = json.load(open('/cases/job.json')); os.makedirs('/tmp/cov', exist_ok=True); state = {'late': 0, 'stop': False}
env = {**ENV, 'COVERAGE_FILE': '/tmp/cov/data'}
cmd = ['python3', '-m', 'coverage', 'run', '--parallel-mode', '--source=' + ','.join(job['pkgs']), '/usr/local/bin/' + job['name']]
with ThreadPoolExecutor(4) as ex: list(ex.map(lambda c: one(c, cmd, env, 20, '/tmp', state), job['cases']))
for a in (['combine', '-q', '/tmp/cov'], ['json', '-q', '-o', '/tmp/cov.json']):
    r = subprocess.run(['python3', '-m', 'coverage', *a], env=env, cwd='/tmp', capture_output=True, text=True)
    if r.returncode: sys.exit(f'coverage {a[0]}: {r.stdout[-300:]} {r.stderr[-300:]}')
j = json.load(open('/tmp/cov.json'))
json.dump({f: {'строк': v['summary']['num_statements'], 'пройдено': v['summary']['covered_lines'], 'мимо': v['missing_lines'], 'пройденные': v['executed_lines']} for f, v in j['files'].items()}, open('/out/results.json', 'w'))
