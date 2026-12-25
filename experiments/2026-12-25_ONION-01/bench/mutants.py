"""Сила проверок по мутантам (замок «мутанты до прогона»). Запуск на раннере: python3 mutants.py ПАПКА_НАБОРОВ ВЫХОД имя,имя,... [--n 40]"""
import argparse, json, os, subprocess, tempfile

import box as B, judge as J

ROOT = os.path.dirname(B.HERE)
SRC = {'shyaml': ('shyaml.py',), 'cfn-flip': ('cfn_flip', 'cfn_clean', 'cfn_tools'), 'remarshal': ('remarshal',), 'yamale': ('yamale',), 'csvtomd': ('csvtomd',), 'jtbl': ('jtbl',), 'ydiff': ('ydiff.py',), 'rst-lint': ('restructuredtext_lint',)}


def sources(name):
    """Тексты установленной программы - из самого образа, чтобы мутировать ровно то, что судит."""
    code = "import json,os,site,sys\nS=site.getsitepackages()[0];o={}\nfor t in sys.argv[1:]:\n  p=os.path.join(S,t)\n  for r,d,fs in (os.walk(p) if os.path.isdir(p) else [(S,[],[t])]):\n    for f in fs:\n      q=os.path.join(r,f); k=os.path.relpath(q,S)\n      if f.endswith('.pyc') or '/tests/' in k or '/test/' in k: continue\n      try: o[k]=open(q,encoding='utf-8').read()\n      except UnicodeDecodeError: pass\nprint(json.dumps(o))"
    r = subprocess.run(['docker', 'run', '--rm', '--network', 'none', 'onion01:orig', 'python3', '-c', code, *SRC[name]], capture_output=True, check=True, env=B.CLEAN)
    return json.loads(r.stdout)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('sets'); ap.add_argument('out'); ap.add_argument('names'); ap.add_argument('--n', type=int, default=40); a = ap.parse_args()
    rep = json.load(open(a.sets + '/report.json')); os.makedirs(a.out, exist_ok=True); res = {}
    for name in a.names.split(','):
        s = J.load_set(f'{a.sets}/sets/{name}.json.xz'); prog = s['род'] == 'программа'
        files = sources(name) if prog else {'ref1.py': open(f'{ROOT}/tasks/{name}/ref1.py', encoding='utf-8').read()}
        cov = {f: v['пройденные'] for f, v in rep[name]['покрытие'].items() if f in files} if prog else None
        job = {'files': files, 'covered': cov, 'cmd': ['/usr/local/bin/' + name] if prog else ['python3', 'ROOT/ref1.py'], 'sets': {k: s[k] for k in ('открытые', 'закрытые', 'запас')}, 'n': a.n, 'seed': 'мутанты/' + name}
        with tempfile.TemporaryDirectory(prefix='onion-') as t:
            os.makedirs(t + '/cases'); os.makedirs(t + '/out'); os.chmod(t, 0o755); json.dump(job, open(t + '/cases/job.json', 'w'))
            r = subprocess.run(['docker', 'run', '--rm', '--init', *B.Docker().flags([(t + '/cases', '/cases', 'ro'), (t + '/out', '/out', 'rw')], None), 'onion01:orig', 'python3', '/opt/bench/mutate.py'], capture_output=True, env=B.CLEAN)
            x = json.load(open(t + '/out/results.json')) if r.returncode == 0 else {'ошибка': r.stderr.decode('utf-8', 'replace')[-1500:]}
        if 'мутанты' in x:
            m = x['мутанты']; o, h, z = (sum(bool(y[g]) for y in m) for g in ('открытые', 'закрытые', 'запас')); any_ = [y for y in m if y['открытые'] or y['закрытые'] or y['запас']]
            x['итог'] = {'мутантов': len(m), 'ловит хоть кто-то': len(any_), 'открытые': o, 'закрытые': h, 'запас': z, 'открытые да, закрытые нет': sum(y['открытые'] and not y['закрытые'] for y in m),
                         'запас да, закрытые нет': sum(y['запас'] and not y['закрытые'] for y in m), 'копия не прошла': len(x['копия'])}
        res[name] = x; print(name, json.dumps(x.get('итог', x.get('ошибка')), ensure_ascii=False), flush=True)
        json.dump(res, open(a.out + '/mutants.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__': main()
