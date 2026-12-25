"""Внутри контейнера orig: сила проверок. Мутант - одна механическая правка исходной программы (или эталона) в строке, которую случаи проходят.
Для каждого мутанта: ловят ли его открытые, закрытые и запасные случаи. Контроль: та же программа после ast.unparse без правки обязана пройти всё.
Вход: /cases/job.json {"files": {путь: текст}, "covered": {путь: [строки]} | null, "cmd": [...], "sets": {"открытые": [...], ...}, "n", "seed"}; в cmd ROOT - папка с копией."""
import ast, base64, copy, json, os, random, shutil, sys

sys.path.insert(0, '/opt/bench')
from concurrent.futures import ThreadPoolExecutor
from run_cases import ENV, one

SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def edits(node):
    """Возможные правки узла: (вид, функция, которая правит узел на месте)."""
    if isinstance(node, ast.Compare) and type(node.ops[0]) in SWAP: yield 'сравнение', lambda n: n.ops.__setitem__(0, SWAP[type(n.ops[0])]())
    if isinstance(node, ast.BoolOp): yield 'и-или', lambda n: setattr(n, 'op', ast.Or() if isinstance(n.op, ast.And) else ast.And())
    if isinstance(node, (ast.If, ast.While, ast.IfExp)): yield 'условие наоборот', lambda n: setattr(n, 'test', ast.UnaryOp(ast.Not(), n.test))
    if isinstance(node, ast.Constant):
        v = node.value
        if isinstance(v, bool): yield 'константа', lambda n: setattr(n, 'value', not n.value)
        elif isinstance(v, int): yield 'константа', lambda n: setattr(n, 'value', n.value + 1)
        elif isinstance(v, str) and v: yield 'строка', lambda n: setattr(n, 'value', n.value[:-1])
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)): yield 'плюс-минус', lambda n: setattr(n, 'op', ast.Sub() if isinstance(n.op, ast.Add) else ast.Add())
    if isinstance(node, ast.Return) and node.value is not None: yield 'возврат пустоты', lambda n: setattr(n, 'value', ast.Constant(None))
    if isinstance(node, (ast.Break, ast.Continue)): yield 'выход из цикла', None
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call): yield 'вызов убран', lambda n: setattr(n, 'value', ast.Constant(None))
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice): yield 'срез целиком', lambda n: setattr(n, 'slice', ast.Slice())


def sites(path, src, lines):
    tree = ast.parse(src); doc = {id(b.body[0].value) for b in ast.walk(tree) if isinstance(b, (ast.Module, ast.FunctionDef, ast.ClassDef)) and b.body and isinstance(b.body[0], ast.Expr) and isinstance(b.body[0].value, ast.Constant)}
    skip = {id(x) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom, ast.JoinedStr)) for x in ast.walk(n)}
    for i, n in enumerate(ast.walk(tree)):
        ln = getattr(n, 'lineno', None)
        if ln is None or id(n) in doc or id(n) in skip or (lines is not None and ln not in lines): continue
        for k, (kind, f) in enumerate(edits(n)): yield (path, i, k, ln, kind)


def mutate(src, i, k):
    tree = ast.parse(src)
    for j, n in enumerate(ast.walk(tree)):
        if j == i:
            kind, f = list(edits(n))[k]
            if f: f(n)
            else:   # break <-> continue: замена узла в теле родителя
                new = ast.Continue() if isinstance(n, ast.Break) else ast.Break()
                for p in ast.walk(tree):
                    for fld in ('body', 'orelse', 'finalbody'):
                        b = getattr(p, fld, None)
                        if isinstance(b, list) and n in b: b[b.index(n)] = new
            break
    return ast.unparse(ast.fix_missing_locations(tree))


def lay(root, files, path=None, text=None):
    shutil.rmtree(root, ignore_errors=True)
    for f, s in files.items():
        p = os.path.join(root, f); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as h: h.write(text if f == path else s)


def caught(root, job, cases, full=False):
    cmd = [x.replace('ROOT', root) for x in job['cmd']]; env = {**ENV, 'PYTHONPATH': root, 'PYTHONHASHSEED': '0'}; state = {'late': 0, 'stop': False}; bad = []
    for a in range(0, len(cases), 8):
        part = cases[a:a + 8]
        with ThreadPoolExecutor(4) as ex: res = list(ex.map(lambda c: one(c, cmd, env, 10, root + '_t', state), part))
        same = lambda r: base64.b64encode(base64.b64decode(r['out']).replace(f'{root}_t/c/'.encode(), b'/tmp/c/')).decode()      # судья гоняет случаи в /tmp/c, а мутанты - в своих папках: программа, которая печатает полный путь, иначе «поймана» всегда
        bad += [c['id'] for c, r in zip(part, res) if r['timeout'] or r['code'] != c['code'] or same(r) != c['stdout']]
        if bad and not full: return True
    return bad if full else False


job = json.load(open('/cases/job.json')); rng = random.Random(job['seed']); files = job['files']
norm = {f: (ast.unparse(ast.parse(s)) if f.endswith('.py') else s) for f, s in files.items()}
lay('/tmp/m/base', norm); allc = [c for s in job['sets'].values() for c in s]
out = {'копия': caught('/tmp/m/base', job, allc, True), 'мутанты': []}
pool = [s for f, src in sorted(files.items()) if f.endswith('.py') and (job['covered'] is None or f in job['covered']) for s in sites(f, src, None if job['covered'] is None else set(job['covered'][f]))]
out['мест'] = len(pool); rng.shuffle(pool); taken = set()
for f, i, k, ln, kind in pool:
    if len(out['мутанты']) >= job['n']: break
    if (f, ln) in taken: continue          # не больше одного мутанта на строку
    try: text = mutate(files[f], i, k); compile(text, f, 'exec')
    except (SyntaxError, ValueError): continue
    if text == norm[f]: continue
    taken.add((f, ln)); root = f'/tmp/m/{len(out["мутанты"])}'; lay(root, files, f, text)
    out['мутанты'].append({'файл': f, 'строка': ln, 'вид': kind, **{g: caught(root, job, cs) for g, cs in job['sets'].items()}})
    shutil.rmtree(root, ignore_errors=True); shutil.rmtree(root + '_t', ignore_errors=True)
json.dump(out, open('/out/results.json', 'w'), ensure_ascii=False)
