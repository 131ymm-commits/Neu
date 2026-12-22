"""Сверка повтора исходного кода (../_tmp/replay_orig.json) с закоммиченным json пилота по критериям, сводкам и полям прогонов.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 mutants/replay_vs_json.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, '..', '_tmp', 'out')
R = json.load(open(os.path.join(HERE, '..', '_tmp', 'replay_orig.json'))); diff = []; n = 0
def same(a, b, where):
    global n; n += 1
    if json.dumps(a, sort_keys=True, default=str) != json.dumps(b, sort_keys=True, default=str): diff.append((where, str(a)[:120], str(b)[:120]))
for part, d, f in (('p1', 'fmm_p1', 'p1.json'), ('fmm_p2a', 'fmm_p2a', 'p2.json'), ('fmm_p2b', 'fmm_p2b', 'p2.json'), ('fmm_p2c', 'fmm_p2c', 'p2.json'), ('p3a', 'fmm_p3a', 'p3a.json'), ('p4', 'fmm_p4', 'p4.json')):
    j = json.load(open(os.path.join(O, d, f))); same(R[part]['criterion'], json.loads(json.dumps(j['criterion'])), part + ' criterion')
    if 'summary' in R[part]: same(R[part]['summary'], j['summary'], part + ' summary')
    for x in j['runs']:
        for k, v in R[part]['runs'][x['key']].items():
            if k == 'traj_len': same(v, len(x['traj']), f"{part} {x['key']} traj_len")
            else: same(v, x.get(k), f"{part} {x['key']} {k}")
for fm in ('444', '445', '555'):
    j = json.load(open(os.path.join(O, f'fmm_p3b_{fm}', 'p3b.json'))); same(R[f'p3b_{fm}']['criterion'], j['criterion'], f'p3b_{fm} criterion')
    same(R[f'p3b_{fm}']['summary'], j['summary'], f'p3b_{fm} summary')
print('сверок', n, 'расхождений', len(diff)); [print(x) for x in diff[:10]]
