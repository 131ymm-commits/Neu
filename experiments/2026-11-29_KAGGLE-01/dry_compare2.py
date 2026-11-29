"""KAGGLE-01: что изменили правки совета 52 — второй сухой прогон (kaggle_dry2/, новый код) против первого (kaggle_dry/, прежний код).
Оба — на Kaggle, на одних данных. Печатает, какие поля различаются; ожидание — только поля K4 и ярлыки правила по разделам.
  python3 dry_compare2.py → kaggle_dry2/compare_to_dry1.json"""
import json, os, re
H = os.path.dirname(os.path.abspath(__file__))
def flat(x, p=''):
    if isinstance(x, dict):
        for k, v in x.items(): yield from flat(v, f'{p}/{k}')
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from flat(v, f'{p}[{i}]')
    else: yield p, x
out = {}
for f in ('pilot_results.json', 'pilot_verdicts.json', 'pilot_recheck.json'):
    a = dict(flat(json.load(open(os.path.join(H, 'kaggle_dry', f))))); b = dict(flat(json.load(open(os.path.join(H, 'kaggle_dry2', f)))))
    diff = sorted(k for k in set(a) | set(b) if a.get(k, 'нет') != b.get(k, 'нет'))
    kinds = sorted({re.sub(r'^/\d+/', '/<соревнование>/', re.sub(r'\[\d+\]', '[]', k)) for k in diff})
    out[f] = dict(values_old=len(a), values_new=len(b), differing=len(diff), kinds=kinds)
k4ish = lambda s: ('K4' in s) or ('verdict' in s) or ('big_segments_ok' in s)
other = {f: [k for k in v['kinds'] if not k4ish(k)] for f, v in out.items()}
out['other_than_K4_and_section_labels'] = other
out['summary'] = ('прочих различий нет' if not any(other.values()) else 'прочие различия: ' + json.dumps(other, ensure_ascii=False))
json.dump(out, open(os.path.join(H, 'kaggle_dry2', 'compare_to_dry1.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({f: dict(differing=v['differing'], kinds=v['kinds'][:12]) for f, v in out.items() if isinstance(v, dict) and 'kinds' in v}, ensure_ascii=False, indent=1)); print(out['summary'])
