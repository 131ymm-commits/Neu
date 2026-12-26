"""ONION-01, пилот: общие органы тела - мера описательная, определение в плане, §10 (записано до трат). Денег не стоит: сохранённые тела прогоняются на закрытых случаях.
Орган общий, если исполнение не меньше двух старых команд вошло в эту функцию common. Мера 1 - доля строк common, стоящих в общих органах, среди строк common, стоящих в функциях.
Мера 2 - на теле после стыка: доля строк, которые исполняет новая команда, стоящих в органах, общих для старых. Функции, разбирающие командную строку, исключены.
Запуск: python3 organs.py ВЫХОД.json НАБОРЫ ПАПКА [ПАПКА ...]   или   python3 organs.py --control НАБОРЫ ТЕЛО_ЗАГЛУШКИ.json.xz"""
import ast, glob, json, lzma, os, re, subprocess, sys, tempfile

import box as B, judge as J
from pilot import LATIN, SETS, mod, put

LINE = re.compile(r'\b(argparse|ArgumentParser|add_argument|parse_args|getopt|optparse|argv)\b')


def functions(files):
    """Функции common: (файл внутри common, первая строка) -> имя, число своих непустых строк, разбирает ли командную строку. Строка - у самой внутренней функции."""
    out, odd, loose = {}, [], 0
    for path, text in files.items():
        if not (path.startswith('common/') and path.endswith('.py')): continue
        try: tree = ast.parse(text)
        except (SyntaxError, ValueError): odd.append(path); continue
        span = lambda n: (min([n.lineno, *[d.lineno for d in n.decorator_list]]), n.end_lineno); own = {}
        nodes = sorted((n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))), key=lambda n: span(n)[0] - span(n)[1])      # от больших к малым: внутренняя перекрывает внешнюю
        for n in nodes: own.update({i: (path[7:], span(n)[0]) for i in range(span(n)[0], span(n)[1] + 1)}); out[path[7:], span(n)[0]] = {'имя': n.name, 'текст': []}
        for i, x in enumerate(text.split('\n'), 1):
            if not x.strip(): continue
            if i in own: out[own[i]]['текст'].append(x)
            else: loose += 1
    return {k: {'имя': v['имя'], 'строк': len(v['текст']), 'разбор': bool(LINE.search('\n'.join(v['текст'])))} for k, v in out.items()}, loose, odd


def enter(files, commands, sets, box=None):
    """commands: имя -> (файл команды в теле, случаи). Возвращает имя -> (множество (файл, первая строка, имя), доля верных ответов)."""
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        os.chmod(t, 0o755); os.makedirs(t + '/cases'); os.makedirs(t + '/out'); put(t + '/body', files); w = '/work' if box is None else t
        job = {'env': {'PYTHONHASHSEED': '0', 'PYTHONPATH': w + '/body'}, 'prefix': w + '/body/common/', 'bench': '/opt/bench' if box is None else B.INSIDE, 'команды': {n: {'script': f'{w}/body/{f}', 'cases': [J.bare(c) for c in v]} for n, (f, v) in commands.items()}}
        json.dump(job, open(t + '/cases/job.json', 'w'))
        if box is None:
            m = [(t + '/cases', '/cases', 'ro'), (t + '/out', '/out', 'rw'), (t + '/body', '/work/body', 'ro'), (B.HERE + '/enter.py', '/opt/enter.py', 'ro')]; cmd = ['docker', 'run', '--rm', '--init', *B.Docker().flags(m, None), 'onion01:libs', 'python3', '-I', '/opt/enter.py', '/cases/job.json', '/out/results.json']
        else: cmd = [sys.executable, '-I', B.HERE + '/enter.py', t + '/cases/job.json', t + '/out/results.json', t]
        r = subprocess.run(cmd, capture_output=True, env=B.CLEAN, timeout=3000)
        if r.returncode: raise RuntimeError(r.stderr.decode('utf-8', 'replace')[-800:])
        j = json.load(open(t + '/out/results.json'))
    out = {}
    for n, (_, v) in commands.items(): out[n] = {(f, line, q.split('.')[-1]) for f, q, line in map(json.loads, j[n]['вошла'])}, sum(j[n]['ответы'][c['id']] == [c['code'], c['stdout'], False] for c in v) / len(v)
    return out


def measure(files, got, old, new=None):
    """got - ответ enter(). Функция - по файлу, первой строке и имени; <module>, lambda и выражения-генераторы своих строк не имеют."""
    f, loose, odd = functions(files); who = {k: {n for n, (s, _) in got.items() if (*k, v['имя']) in s} for k, v in f.items()}; size = lambda ks: sum(f[k]['строк'] for k in ks); part = lambda a, b: size(a) / size(b) if size(b) else None
    free = [k for k in f if not f[k]['разбор']]; common = [k for k in free if len(who[k] & set(old)) >= 2]; wide = [k for k in f if len(who[k] & set(old)) >= 2]
    r = {'функций': len(f), 'строк в функциях': size(f), 'строк вне функций': loose, 'строк разбора командной строки': size(f) - size(free), 'общих функций': len(common), 'строк общих': size(common), 'строк одной команды': size([k for k in free if len(who[k] & set(old)) == 1]), 'строк, куда никто не вошёл': size([k for k in free if not who[k] & set(old)]),
         'мера 1': part(common, free), 'мера 1 вместе с разбором командной строки': part(wide, list(f)), 'верных ответов': {n: round(s, 4) for n, (_, s) in got.items()}, 'общие': sorted(([f'{k[0]}:{f[k]["имя"]}', f[k]['строк'], len(who[k] & set(old))] for k in common), key=lambda x: -x[1])[:12], 'общие, кто входит': sorted(([f'{k[0]}:{f[k]["имя"]}', f[k]['строк'], sorted(who[k] & set(old))] for k in common), key=lambda x: (-x[1], x[0])), **({'не разобраны': odd} if odd else {})}
    if new: mine = [k for k in free if new in who[k]]; r |= {'строк исполняет новая': size(mine), 'из них общих для старых': size([k for k in mine if k in common]), 'мера 2': part([k for k in mine if k in common], mine)}
    return r


def body_of(files, four, sets, extra=None, box=None):
    com = {p: (f'commands/{mod(p)}.py', J.load_set(f'{sets}/sets/{p}.json.xz')['закрытые']) for p in four}
    if extra: name, t = extra; com[name] = (f'commands/{name}.py', J.load_set(f'{sets}/sets/{t}.json.xz')['закрытые'])
    return measure(files, enter(files, com, sets, box), four, extra and extra[0])


def control(sets, path):
    """Четыре программы, положенные в common порознь, общих органов не имеют. Если две команды зовут одну добавленную функцию, мера - ровно доля её строк."""
    b = json.loads(lzma.open(path).read()); glue = {k.replace('_orig/', 'common/glue/', 1) if k.startswith('_orig/') else k: s.replace('/work/body/_orig', '/work/body/common/glue') if k.startswith('commands/') else s for k, s in b['тело'].items()}
    a = body_of(glue, b['порядок'], sets); two = b['порядок'][:2]; organ = 'def organ(x):\n    """Общая функция контроля."""\n    y = x\n\n    for i in range(3): y += i\n    return y\n'
    same = {**glue, 'common/organ.py': organ, **{f'commands/{mod(p)}.py': 'from common.organ import organ\norgan(1)\n' + glue[f'commands/{mod(p)}.py'] for p in two}}; c = body_of(same, b['порядок'], sets); free = a['строк в функциях'] - a['строк разбора командной строки']
    print('порознь', json.dumps(a, ensure_ascii=False)); print('с одной общей', json.dumps(c, ensure_ascii=False)); ok = a['мера 1'] == 0 and a['строк в функциях'] > 300 and abs(c['мера 1'] - 5 / (free + 5)) < 1e-12 and min(*a['верных ответов'].values(), *c['верных ответов'].values()) == 1
    print('контроль общих органов', 'сошёлся' if ok else 'НЕ СОШЁЛСЯ'); sys.exit(0 if ok else 1)


def main(out, sets, dirs):
    res = {'тела': {}, 'стыки': {}}
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/bodies/*-4.json.xz', recursive=True)):
            b = json.loads(lzma.open(p).read()); k = f"{b['модель']} {b['набор']} {b['повтор']}"; r = res['тела'][k] = body_of(b['тело'], b['порядок'], sets); held = {q: sum(x) / len(x) for q, x in b['закрытые'].items()}
            r['с судом расходится'] = {q: [r['верных ответов'][q], round(held[q], 4)] for q in held if abs(r['верных ответов'][q] - held[q]) > 1e-3}; print(k, json.dumps(r, ensure_ascii=False), flush=True); json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
        for p in sorted(glob.glob(d + '/**/runs/join-*body-r*.json.xz', recursive=True)):
            j = json.loads(lzma.open(p).read())
            if f"commands/{j['команда']}.py" not in j['код']: continue
            k = f"{j['модель']} {j['id']}"; r = res['стыки'][k] = {'задание': j['задание'], 'ветвь': j['ветвь'], 'решено': j['решено'], **body_of(j['код'], SETS[j['набор']], sets, (j['команда'], j['задание']))}; print(k, json.dumps({x: r[x] for x in ('мера 1', 'мера 2', 'строк исполняет новая', 'из них общих для старых')}, ensure_ascii=False), flush=True); json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    if sys.argv[1] == '--control': control(*sys.argv[2:])
    else: main(sys.argv[1], sys.argv[2], sys.argv[3:])
