"""ONION-05: листы для слепой разметки пар функций. sheet.py PAIRS.json ПАПКА > листы 1..N.txt для читателей и ключ key.json (читателям не даётся).
Имя функции закрыто, откуда она - не сказано, виды пар перемешаны, порядок внутри пары случайный."""
import json, os, random, re, sys

GUIDE = '''# How to judge a pair of functions

Each entry shows two Rust functions, A and B. Their own names are hidden (`f_A`, `f_B`). They come from different programs, so types and helper names differ.

The job of a function is what its caller gets: the result or the effect, said in one short sentence.

Answer with one of three codes:

- `same` - the same job done the same way. One shared function, with the data types and a few settings passed in, could serve both callers, and the two bodies follow the same steps.
- `other_way` - the same job done in a different way. One shared function could still serve both callers, but the bodies use a different algorithm, a different structure or different building blocks.
- `different` - different jobs. One function could not serve both callers. Being about the same topic (both draw a panel, both parse a file) is not enough.

For every entry first write in your notes the job of A and the job of B in up to 12 words each, then the code. Judge by the bodies. Do not guess from the hidden names, and do not search for the programs.

Save a JSON file {"1": {"a": "job of A", "b": "job of B", "code": "same"}, "2": ...} with every entry number.
'''


def hide(text, name, to): return re.sub(r'\b' + re.escape(name) + r'\b', to, text)


def main(src, out, per=25):
    P = json.load(open(src)); rnd = random.Random(5); rnd.shuffle(P); os.makedirs(out, exist_ok=True); key = {}; open(os.path.join(out, 'GUIDE.md'), 'w').write(GUIDE)
    for i in range(0, len(P), per):
        with open(os.path.join(out, f'sheet{i // per + 1}.txt'), 'w') as o:
            for n, p in enumerate(P[i:i + per], i + 1):
                a, b = (p['A'], p['B']) if rnd.random() < .5 else (p['B'], p['A']); key[str(n)] = dict(вид=p['вид'], A=a['где'] + ' ' + a['имя'], B=b['где'] + ' ' + b['имя']); names = {a['имя'], b['имя']}; ta, tb = a['текст'], b['текст']
                ta, tb = hide(ta, a['имя'], 'f_A'), hide(tb, b['имя'], 'f_B'); ta, tb = (hide(ta, b['имя'], 'g') if b['имя'] in names else ta), hide(tb, a['имя'], 'g'); o.write(f'=== {n} ===\n--- A ---\n{ta}\n--- B ---\n{tb}\n\n')
    json.dump(key, open(os.path.join(out, 'key.json'), 'w'), ensure_ascii=False, indent=0); print('пар', len(P), 'листов', (len(P) + per - 1) // per)


def gather(folder, readers, out):
    """Собрать ответы читателей в вид для analyze.py --labels"""
    key = json.load(open(os.path.join(folder, 'key.json'))); R = {}
    for r in readers:
        x = {}
        for p in sorted(os.listdir(os.path.join(folder, r))): x.update(json.load(open(os.path.join(folder, r, p))))
        bad = [i for i in key if i not in x or x[i].get('code') not in ('same', 'other_way', 'different')]; print(r, 'ответов', len(x), 'без кода', bad); R[r] = {i: v['code'] for i, v in x.items() if i in key}
    json.dump(dict(ключ={i: k['вид'] for i, k in key.items()}, читатели=R), open(out, 'w'), ensure_ascii=False, indent=0)


if __name__ == '__main__': gather(sys.argv[2], sys.argv[4:], sys.argv[3]) if sys.argv[1] == 'gather' else main(*sys.argv[1:3])
