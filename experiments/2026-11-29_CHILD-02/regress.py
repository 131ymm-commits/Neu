"""CHILD-02: побитовая проверка, что child02.py для прежних ветвей даёт то же, что child01.py в архиве CHILD-01 (кроме полей code и sec).
  python3 regress.py <распакованный каталог runs первого опыта> <каталог вывода> → regress.json"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); A, O = sys.argv[1], sys.argv[2]; os.makedirs(O, exist_ok=True)
CASES = [('T1', 'FIX', 100), ('T2', 'ALT_50', 101), ('T3', 'NOISE_50', 102), ('T4', 'ALT_12', 103), ('T5', 'RND', 104), ('T6', 'ALT_75', 105)]
res = {}
for t, a, s in CASES:
    subprocess.run([sys.executable, os.path.join(HERE, 'child02.py'), t, a, str(s), O], check=True, capture_output=True)
    x = json.load(open(os.path.join(O, f'{t}_{a}_s{s}.json'))); y = json.load(open(os.path.join(A, f'{t}_{a}_s{s}.json')))
    for j in (x, y): j.pop('code'); j.pop('sec')
    res[f'{t}_{a}_s{s}'] = (x == y)
out = dict(cases=res, all_same=all(res.values())); json.dump(out, open(os.path.join(O, 'regress.json'), 'w'), ensure_ascii=False, indent=1); print(out)
sys.exit(0 if out['all_same'] else 1)
