"""Внутри контейнера: какие строки своих функций исполняет каждая команда на своих случаях и в какие функции библиотек входит. Модель здесь не вызывается.
Счёт: trace_inside.py JOB OUT [ROOT], вход {"env", "bench": папка run_cases.py, "свои": [начала путей], "библиотеки": [начала путей], "команды": {имя: {"script", "cases"}}}.
Один случай под наблюдением: trace_inside.py --trace ПАПКА СВОИ БИБЛИОТЕКИ СКРИПТ АРГУМЕНТЫ...   (начала путей через двоеточие)
Строки модуля и тела классов не в счёт: они исполняются при импорте, даже если функция никому не нужна."""
import json, os, sys

is_function = lambda code: bool(code.co_flags & 1)            # CO_OPTIMIZED: есть у функций, лямбд и генераторов, нет у модуля и тела класса
own_lines = lambda code: sorted({n for *_, n in code.co_lines() if n and n != code.co_firstlineno} or {code.co_firstlineno})


def trace(folder, own, lib, script, args):
    """Каждое событие пишется сразу: так видны и зависшие случаи, и дочерние процессы, получившие этот файл по наследству."""
    import runpy
    fd = os.open(f'{folder}/{os.getpid()}', os.O_CREAT | os.O_APPEND | os.O_WRONLY); m = sys.monitoring; own = tuple(own.split(':')); lib = tuple(x for x in lib.split(':') if x)

    def put(*x):
        try: os.write(fd, (json.dumps(x) + '\n').encode())
        except OSError: pass

    def start(code, _):
        if is_function(code):
            if code.co_filename.startswith(own): put('F', code.co_filename, code.co_firstlineno, code.co_qualname)
            elif lib and code.co_filename.startswith(lib): put('L', code.co_filename, code.co_firstlineno, code.co_qualname, len(own_lines(code)))
        return m.DISABLE

    def line(code, n):
        if is_function(code) and code.co_filename.startswith(own): put('S', code.co_filename, n)
        return m.DISABLE

    m.use_tool_id(3, 'onion'); m.register_callback(3, m.events.PY_START, start); m.register_callback(3, m.events.LINE, line); m.set_events(3, m.events.PY_START | m.events.LINE)
    sys.argv = [script, *args]; sys.path[0] = os.path.dirname(script); runpy.run_path(script, run_name='__main__')


def shelf(prefixes):
    """Все функции своих файлов: файл -> [[первая строка, имя, [исполнимые строки]]]. Текст только разбирается, не исполняется."""
    out = {}

    def dig(code, rows):
        if is_function(code): rows.append([code.co_firstlineno, code.co_qualname, own_lines(code)])
        for c in code.co_consts:
            if hasattr(c, 'co_code'): dig(c, rows)

    for p in prefixes:
        files = [p] if os.path.isfile(p) else [os.path.join(d, f) for d, _, ff in os.walk(p) for f in ff if f.endswith('.py')]
        for f in files:
            if '/tests/' in f or '/test/' in f: continue
            try: dig(compile(open(f, encoding='utf-8').read(), f, 'exec'), out.setdefault(f, []))
            except (SyntaxError, ValueError): out[f] = None
    return out


def main(job_path, out_path, root='/tmp'):
    from concurrent.futures import ThreadPoolExecutor
    job = json.load(open(job_path)); here = os.path.abspath(__file__); sys.path.insert(0, job['bench'])
    from run_cases import ENV, one
    env = {**ENV, **job['env']}; res = {'функции': shelf(job['свои']), 'команды': {}}
    for i, (name, c) in enumerate(job['команды'].items()):
        d = f'{root}/seen{i}'; os.makedirs(d); cmd = ['python3', here, '--trace', d, ':'.join(job['свои']), ':'.join(job['библиотеки']), c['script']]; state = {'late': 0, 'stop': False}
        with ThreadPoolExecutor(4) as ex: r = list(ex.map(lambda x: one(x, cmd, env, job.get('timeout', 20), root, state), c['cases']))
        seen = {k: set() for k in 'FLS'}
        for f in os.listdir(d):
            for x in open(f'{d}/{f}'): k, *v = json.loads(x); seen[k].add(tuple(v))
        res['команды'][name] = {'вошла': sorted(seen['F']), 'строки': sorted(seen['S']), 'библиотеки': sorted(seen['L']), 'процессов': len(os.listdir(d)), 'ответы': {x['id']: [x['code'], x['out'], x['timeout']] for x in r}}
    with open(out_path, 'w') as f: json.dump(res, f)


if __name__ == '__main__':
    if sys.argv[1] == '--trace': trace(*sys.argv[2:6], sys.argv[6:])
    else: main(*sys.argv[1:])
