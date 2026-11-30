"""CHILD-03: побитовая проверка, что child03.py для прежних задач и ветвей даёт то же, что child02.py в архиве теста CHILD-02 (кроме полей code и sec).
  python3 regress03.py <распакованный каталог runs теста CHILD-02> <каталог вывода> → regress03.json"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); A, O = sys.argv[1], sys.argv[2]; os.makedirs(O, exist_ok=True)
CASES = [('T3', 'PAUSE_50', 140), ('T1', 'ALT_50', 141), ('T3', 'FIX', 142), ('T5', 'NOISE_50', 143), ('T2', 'PAUSE_12', 144), ('T6', 'RND', 145), ('T3', 'ALT_75', 146), ('T1', 'PAUSE_75', 147)]
res = {}
for t, a, s in CASES:
    subprocess.run([sys.executable, os.path.join(HERE, 'child03.py'), t, a, str(s), O], check=True, capture_output=True)
    x = json.load(open(os.path.join(O, f'{t}_{a}_s{s}.json'))); y = json.load(open(os.path.join(A, f'{t}_{a}_s{s}.json')))
    for j in (x, y): j.pop('code'); j.pop('sec')
    res[f'{t}_{a}_s{s}'] = (x == y)
out = dict(cases=res, all_same=all(res.values())); json.dump(out, open(os.path.join(O, 'regress03.json'), 'w'), ensure_ascii=False, indent=1); print(out)
sys.exit(0 if out['all_same'] else 1)
