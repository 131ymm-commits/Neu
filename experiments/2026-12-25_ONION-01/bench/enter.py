"""Внутри контейнера: в какие функции общей библиотеки входит каждая команда тела на своих случаях, прямо или по цепочке.
В образ не кладётся, а подключается при счёте: модель этого файла не видит.
Счёт: enter.py JOB OUT [ROOT], вход {"env", "prefix", "bench": папка run_cases.py, "команды": {имя: {"script", "cases"}}}. Один случай под наблюдением: enter.py --trace ПАПКА ПРЕФИКС СКРИПТ АРГУМЕНТЫ..."""
import json, os, sys


def trace(folder, prefix, script, args):
    """Каждый вход пишется сразу: так видны и зависшие случаи, и дочерние процессы, получившие этот файл по наследству."""
    import runpy
    fd = os.open(f'{folder}/{os.getpid()}', os.O_CREAT | os.O_APPEND | os.O_WRONLY); m = sys.monitoring

    def start(code, _):
        if code.co_filename.startswith(prefix):
            try: os.write(fd, (json.dumps([code.co_filename[len(prefix):], code.co_qualname, code.co_firstlineno]) + '\n').encode())
            except OSError: pass
        return m.DISABLE

    m.use_tool_id(3, 'onion'); m.register_callback(3, m.events.PY_START, start); m.set_events(3, m.events.PY_START)
    sys.argv = [script, *args]; sys.path[0] = os.path.dirname(script); runpy.run_path(script, run_name='__main__')


def main(job_path, out_path, root='/tmp'):
    from concurrent.futures import ThreadPoolExecutor
    job = json.load(open(job_path)); here = os.path.abspath(__file__); sys.path.insert(0, job['bench'])
    from run_cases import ENV, one
    env = {**ENV, **job['env']}; res = {}
    for i, (name, c) in enumerate(job['команды'].items()):
        d = f'{root}/enter{i}'; os.makedirs(d); cmd = ['python3', here, '--trace', d, job['prefix'], c['script']]; state = {'late': 0, 'stop': False}
        with ThreadPoolExecutor(4) as ex: r = list(ex.map(lambda x: one(x, cmd, env, job.get('timeout', 20), root, state), c['cases']))
        res[name] = {'вошла': sorted({x for f in os.listdir(d) for x in open(f'{d}/{f}')}), 'под наблюдением': len(os.listdir(d)), 'ответы': {x['id']: [x['code'], x['out'], x['timeout']] for x in r}}
    with open(out_path, 'w') as f: json.dump(res, f)


if __name__ == '__main__':
    if sys.argv[1] == '--trace': trace(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:])
    else: main(*sys.argv[1:])
