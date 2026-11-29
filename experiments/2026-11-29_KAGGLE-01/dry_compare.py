"""KAGGLE-01: сверка сухого прогона на Kaggle (kaggle_dry/) с файлами пилота сессии — побайтно и по значениям.
  python3 dry_compare.py → kaggle_dry/compare.json"""
import hashlib, json, math, os
H = os.path.dirname(os.path.abspath(__file__)); K = os.path.join(H, 'kaggle_dry')
def flat(x, p=''):
    if isinstance(x, dict):
        for k, v in x.items(): yield from flat(v, f'{p}/{k}')
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from flat(v, f'{p}[{i}]')
    else: yield p, x
out = {}
for f in ('pilot_results.json', 'pilot_verdicts.json', 'pilot_recheck.json', 'pilot_tables.md'):
    a, b = open(os.path.join(H, f), 'rb').read(), open(os.path.join(K, f), 'rb').read(); r = dict(same_bytes=hashlib.sha256(a).digest() == hashlib.sha256(b).digest())
    if f.endswith('.json'):
        x, y = dict(flat(json.loads(a))), dict(flat(json.loads(b))); n, mx, other = 0, 0.0, 0
        for k in set(x) | set(y):
            u, v = x.get(k, 'нет'), y.get(k, 'нет')
            if isinstance(u, float) and isinstance(v, float):
                if u != v and not (math.isnan(u) and math.isnan(v)): n += 1; mx = max(mx, abs(u - v) / max(1e-300, abs(u)))
            elif u != v: other += 1
        r.update(values=len(set(x) | set(y)), float_diffs=n, max_rel_diff=mx, non_float_diffs=other)
    out[f] = r
json.dump(out, open(os.path.join(K, 'compare.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
