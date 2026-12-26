"""ONION-01B: тексты для читателей. Функции готовых тел и исходных программ под номерами F001...; перемены из истории под номерами C001...
Читателю не говорят, что считается и какие команды входят в функцию. Вложенная функция идёт вместе с внешней.
Запуск: python3 texts.py функции ВЫХОД   или   python3 texts.py перемены ВЫХОД ПАПКА_ИСТОРИИ"""
import ast, glob, json, lzma, os, random, sys

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(os.path.dirname(HOME)); G = os.path.join(ROOT, 'gha_out'); SRC = os.path.join(G, 'onion01_fetch', 'src')
JOBS = json.load(open(os.path.join(HOME, 'bench', 'jobs.json')))
WHERE = {'shyaml': {'shyaml.py': 'shyaml.py'}, 'cfn-flip': {d: d for d in ('cfn_flip', 'cfn_clean', 'cfn_tools')}, 'remarshal': {'src/remarshal': 'remarshal'}, 'yamale': {'yamale': 'yamale'}, 'csvtomd': {'csvtomd': 'csvtomd'}, 'jtbl': {'jtbl': 'jtbl'}, 'ydiff': {'ydiff.py': 'ydiff.py'}, 'rst-lint': {'restructuredtext_lint': 'restructuredtext_lint'}}
FUNC = (ast.FunctionDef, ast.AsyncFunctionDef); filled = lambda v: [x for x in v if x.strip()]


def original(p):
    """Собственный код программы под теми именами, под которыми он стоит в образе; без тестов."""
    out = {}
    for a, b in WHERE[p].items():
        base = os.path.join(SRC, p, a)
        for f in [base] if os.path.isfile(base) else sorted(glob.glob(base + '/**/*.py', recursive=True)):
            name = b if f == base else b + '/' + os.path.relpath(f, base)
            if '/tests/' not in name and '/test/' not in name: out[name] = open(f, encoding='utf-8').read()
    return out


def bodies():
    """Готовые тела пилота: имя -> (набор, порядок программ, файлы)."""
    out = {}
    for job, who in (('onion01_build', 'haiku'), ('onion01_sonnet', 'sonnet')):
        for f in sorted(glob.glob(f'{G}/{job}/build/bodies/*-r?-4.json.xz')): s = json.loads(lzma.open(f).read()); out[f'{who}-{os.path.basename(f)[:-10]}'] = ('yaml' if '/yaml-' in f else 'разные', s['порядок'], {k: v for k, v in s['тело'].items() if k.endswith('.py')})
    return out


def functions(files):
    """Функции, не вложенные в другие функции: [{файл, имя, строка, конец, строк, текст}] по порядку; строка - вместе с украшениями."""
    out = []
    for path in sorted(files):
        lines = files[path].split('\n')

        def dig(node, prefix):
            for n in ast.iter_child_nodes(node):
                if isinstance(n, FUNC): a = min([n.lineno, *[d.lineno for d in n.decorator_list]]); out.append({'файл': path, 'имя': prefix + n.name, 'строка': a, 'конец': n.end_lineno, 'строк': len(filled(lines[a - 1:n.end_lineno])), 'текст': '\n'.join(filled(lines[a - 1:n.end_lineno]))})
                else: dig(n, prefix + n.name + '.' if isinstance(n, ast.ClassDef) else prefix)

        dig(ast.parse(files[path]), '')
    return [{'id': f'F{i:03d}', **x} for i, x in enumerate(out, 1)]


def shelf():
    """Все тексты для разметки: имя -> (набор, список функций). У исходных программ набора функции идут одним списком."""
    out = {k: (g, functions(f)) for k, (g, _, f) in bodies().items()}
    for g, v in JOBS['кому нужно'].items(): out['originals-' + ('yaml' if g == 'yaml' else 'mixed')] = (g, functions({k: x for p in v['программы'] for k, x in original(p).items()}))
    return out


def owner(path):
    """Чья это функция у исходных программ."""
    return next(p for p, v in WHERE.items() if any(path == b or path.startswith(b + '/') for b in v.values()))


def changes(hist):
    """Перемены по наборам в порядке программ и времени: [{id, программа, запись истории}]. Рождение не входит. Номера двух наборов не пересекаются."""
    out = {}
    for (g, v), base in zip(JOBS['кому нужно'].items(), (0, 500)): rows = [(p, r) for p in v['программы'] for r in json.loads(lzma.open(f'{hist}/{p}.json.xz').read())['перемены'] if not r['рождение']]; out[g] = [{'id': f'C{base + i:03d}', 'программа': p, **r} for i, (p, r) in enumerate(rows, 1)]
    return out


def show(x, cap=120):
    """Запись списка: сообщение и строки правки. Длинная правка показана частями: каждому файлу - доля места по его длине, не меньше восьми строк."""
    total = sum(len(f['строки']) for f in x['файлы']); head = f'=== {x["id"]} | {x["когда"]} | +{x["плюс"]} -{x["минус"]} | {", ".join(f["файл"] for f in x["файлы"])} | {"; ".join(x["функции"])}'; rows = [x['сообщение'] or '(no message)']
    for f in x['файлы']:
        k = len(f['строки']) if total <= cap else min(len(f['строки']), max(8, round(cap * len(f['строки']) / total)))
        rows += ([f'--- {f["файл"]} +{f["плюс"]} -{f["минус"]}'] if len(x['файлы']) > 1 else []) + [l[:160] for l in f['строки'][:k]] + ([f'... {f["плюс"] + f["минус"] - k} more lines'] if f['плюс'] + f['минус'] > k else [])
    return head + '\n' + '\n'.join(rows)


def main():
    what, out, *rest = sys.argv[1:]; os.makedirs(out, exist_ok=True)
    if what == 'перемены':
        index = {}
        for g, v in changes(rest[0]).items():
            t = [show(x) for x in v]; third = sum(map(len, t)) / 3; parts = [[], [], []]; n = 0
            for x in t: parts[min(2, int(n // third))].append(x); n += len(x)
            for i, q in enumerate(parts, 1): open(f'{out}/{"yaml" if g == "yaml" else "mixed"}-{i}.txt', 'w').write('\n\n'.join(q) + '\n'); print(g, i, 'перемен', len(q), 'знаков', sum(map(len, q)))
            index |= {x['id']: [g, x['программа'], x['n'], x['коммит'], x['плюс'], x['минус']] for x in v}
        json.dump(index, open(f'{out}/index.json', 'w'), ensure_ascii=False)
    if what == 'функции':
        for k, (g, v) in shelf().items():
            open(f'{out}/{k}.txt', 'w').write('\n\n'.join(f'=== {x["id"]} | {x["файл"]} | {x["имя"]} | {x["строк"]} lines\n{x["текст"]}' for x in v) + '\n'); print(k, 'функций', len(v), 'строк', sum(x['строк'] for x in v), 'знаков', sum(len(x['текст']) for x in v))


if __name__ == '__main__': main()
