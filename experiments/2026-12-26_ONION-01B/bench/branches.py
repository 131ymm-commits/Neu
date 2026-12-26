"""ONION-01B, шаг 2: переваривание четырёх программ YAML в двух ветвях (план - PLAN-BRANCHES.md). Стенд пилота берётся целиком и не меняется; здесь - просьба, образ с командами для сравнения и порядок прогонов.
Ветвь «точно»: установленные команды и ответы - исходные программы. Ветвь «правило»: установленные команды и ответы - эталон с едиными правилами YAML (one/_one.py), правила названы в просьбе. Остальное у ветвей одинаково до буквы.
Запуск на раннере: python3 branches.py ВЫХОД --sets НАБОРЫ_ВЕТВЕЙ --limit 3.2 [--repeats 3] [--prior ПАПКИ] [--stub СЦЕНАРИЙ]"""
import argparse, concurrent.futures as cf, json, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); PILOT = os.path.join(HERE, '../../2026-12-25_ONION-01/bench'); sys.path[:0] = [HERE, PILOT]
import judge as J, pilot as X, purse as P, stub as Z      # noqa: E402

BRANCH = {'точно': ('exact', 'orig'), 'правило': ('rule', 'one')}      # имя для файлов, образ с установленными командами
CHAIN, SPARE = 0.35, 1.25      # доллары: сколько отложить на одну цепочку, пока ни одной нет (самая дорогая в пилоте - 0,26), и запас к самой дорогой из уже виденных
for b, (en, _) in BRANCH.items(): X.SETS[b], X.LATIN[b] = X.SETS['yaml'], en

TASK = '''/work/body is one body of code that is replacing several separate command-line programs. /work/body/common is the shared library, /work/body/commands holds one thin file for each command, and /work/body/BODY.md is a short map of the shared library (at most 60 lines, keep it up to date).
{have}
Your job: move the program `{p}` into the body. Its source is in /work/source/{p} and its user documentation in /work/docs/{p}.txt; both are read-only. The command `{p}` is installed in this container, so you can compare your version with it on any input. It will not be there later: nothing in the body may import or run it.

In this body every job is done in one place. A job is something like reading YAML, writing YAML, reading or writing JSON, opening the input, walking the data, or reporting an error and leaving. Before you write a function, look in common for the one that already does this job and use it. When this program needs something slightly different, give that function a parameter; do not write a second function for the same job, neither in common nor in the command. You may rewrite what is already in common, also when it was made for another program, as long as the commands that use it keep their behaviour. If this is the first program, shape the functions so that the next programs can use them. A command file declares its options, calls common and prints; everything else belongs in common. Before you stop, read common and all command files once more from beginning to end, and wherever two pieces of code do the same job, merge them into one.
Leave out what the documentation does not offer to users, such as support for old Python versions.

{rules}

The new command is /work/body/commands/{f}.py. It is run as `python3 /work/body/commands/{f}.py ARGS`, and /work/body is on PYTHONPATH. For every documented use its standard output and exit code must be the same as those of the installed command; --help and --version are not checked. The commands that are already in the body must keep their behaviour: run_checks runs the examples of all of them.
Examples: /work/examples/{p}.txt.'''

# обе просьбы одинаково подробно говорят, чем читается и пишется YAML: иначе прирост второй ветви дала бы сама подсказка, а не свобода. Каждая фраза первой сверена с таблицей исходных программ (test_branches.py, SAID)
RULES = {'точно': '''The programs sometimes disagree about the same input, for example about what `yes` or a repeated key means in YAML. In this body they still do: each command keeps the behaviour of its own original. The installed commands and the examples show it. This is how the originals differ.
- Reading: shyaml, cfn-flip and yamale read YAML with PyYAML (YAML 1.1). yes, no, on and off are booleans, 010 is 8, 1:30 is 90, and of two equal keys the last one wins. remarshal reads it with ruamel.yaml (YAML 1.2): yes, no, on, off and 1:30 are text, 010 is 10, and a repeated key is an error. `<<` is expanded, but cfn-flip refuses it. A value with an unknown tag keeps the tag in shyaml and remarshal and is an error in yamale. cfn-flip turns short function tags such as !Ref into their long form.
- Writing: shyaml writes YAML with PyYAML's CSafeDumper (the one written in C) and default_flow_style=False, cfn-flip with PyYAML's Dumper (the one written in Python), default_flow_style=False and allow_unicode=True, remarshal with ruamel.yaml, YAML(pure=True) and default_flow_style = False. Lists are indented under their key only in cfn-flip, letters outside ASCII are escaped only in shyaml, a tagged word is quoted only in cfn-flip, and words such as yes are left without quotes only in remarshal. A single value is followed by a line `...` only in cfn-flip and starts on a new line only in remarshal. A text with a line break is written in double quotes by cfn-flip and remarshal and in single quotes by shyaml.
- What else differs: options, line width, the layout of JSON, what a program does with several documents or an empty input, and the special styles of cfn-flip for long texts, for account numbers and, with -c, for texts with line breaks.''',
 'правило': '''The programs sometimes disagree about the same input, for example about what `yes` or a repeated key means in YAML. In this body they do not: one set of YAML rules holds for all commands. The installed commands and the examples already follow it. The source and the documentation of a program may say otherwise; then the rule wins.
- Reading: YAML is read the way PyYAML's SafeLoader reads it (YAML 1.1). yes, no, on and off are booleans, 010 is 8, 1:30 is 90, `<<` is expanded, and of two equal keys the last one wins. A value with an unknown tag is read as the plain value; a program that can print tags keeps the tag. cfn-flip still turns short function tags such as !Ref into their long form.
- Writing: YAML is written the way PyYAML's SafeDumper (the one written in Python, not the C one) writes it with default_flow_style=False, allow_unicode=True and sort_keys=False. So lists are not indented under their key, a tagged word is quoted, and a single value is followed by a line `...`. A text with a line break is written in double quotes.
- What stays different: options, line width, the layout of JSON, what a program does with several documents or an empty input, and the special styles of cfn-flip for long texts, for account numbers and, with -c, for texts with line breaks. With the format yaml-1.2 remarshal still reads YAML by the rules of YAML 1.2, as ruamel.yaml does, but writes it like all other YAML. The option -p ruamel of yamale stays as it is.'''}


def task(branch, p, done):
    return TASK.format(p=p, f=X.mod(p), rules=RULES[branch], have='Commands that are already in the body: ' + ', '.join(f'`{q}`' for q in done) + '.' if done else 'The body is still empty: this is the first program.')


class Branch(X.Bench):
    """Одна ветвь: своя папка наборов и записей, общий на две ветви кошелёк."""
    def __init__(self, a, client, branch, purse):
        self.branch = branch; en = BRANCH[branch][0]; super().__init__(argparse.Namespace(**{**vars(a), 'sets': f'{a.sets}/{en}', 'out': f'{a.out}/{en}', 'prior': ','.join(f'{d}/{en}' for d in (a.prior or '').split(',') if d)}), client); self.purse = purse

    def preflight(self, names):
        """До первой траты: установленные команды этой ветви дают на этой машине ровно записанный ответ."""
        def one(n): c = self.cases(n); c = c['открытые'] + c['закрытые']; r = J.run(self.box, BRANCH[self.branch][1], None, [n], c); return n, len(c), [x['id'] for x in r if not x['ok']]
        with cf.ThreadPoolExecutor(2) as ex: res = list(ex.map(one, names))
        print('перед тратами', self.branch, 'случаев', sum(r[1] for r in res), 'не сошлось', sum(len(r[2]) for r in res), flush=True)
        if any(r[2] for r in res) or J.FELL: raise SystemExit(f'правда на этой машине не повторилась: {[r for r in res if r[2]]} {J.FELL[:2]}')

    def job(self, rid, phase, _, ws, ro, image, judge_image, env, code, cmd, name, keep, seen=None, meta=None):
        return super().job(rid, phase, task(self.branch, name, keep), ws, ro, BRANCH[self.branch][1], judge_image, env, code, cmd, name, keep, seen, meta)


# сценарий one: эталон и исходные программы в папке _orig, вход в них - через общую функцию launch (6 строк, её зовут все четыре), рядом функция only (3 строки, её зовёт одна yamale): доли такого тела известны заранее - 6 из 9 строк функций, 5 из 7 исполнимых.
# Программа может выйти и не вернуться, поэтому её вызов - последняя строка launch
GATE = 'def launch(program):\n    import sys\n    sys.path.insert(0, "/work/body/_orig")\n    import _one\n    start = _one.run\n    return start(program)\n'
LONE = 'def only(x):\n    y = x\n    return y\n'


class Stub(Z.Client):
    """Заглушка пилота; сценарий one кладёт в тело эталон вместе с исходными программами."""
    def __init__(self, scenario, sets): super().__init__('good' if scenario == 'one' else scenario, sets); self.one = scenario == 'one'

    def plan(self, text):
        out = super().plan(text)      # исходный remarshal спрашивает свою версию у сведений о пакете: без них он не запускается, а заглушка пилота их не копирует
        out = [[(tool, {**x, 'command': x['command'].replace('for x in remarshal;', 'for x in remarshal $(cd "$S" && ls -d remarshal-*.dist-info);')}) if tool == 'bash' and 'command' in x else (tool, x) for tool, x in step] for step in out]      # у шагов spy команды может не быть
        if not self.one: return out
        p = next(q for q in X.SETS['yaml'] if f'move the program `{q}` into the body' in text); body = 'import sys\nfrom common.gate import launch\n' + ('from common.lone import only\nonly(1)\n' if p == 'yamale' else '') + f'sys.exit(launch("{p}"))\n'; done = False
        files = {'_orig/_one.py': open(HERE + '/one/_one.py', encoding='utf-8').read(), 'common/gate.py': GATE, 'common/lone.py': LONE}; put = [('bash', {'command': 'rm -f ' + ' '.join(f'/work/body/{f}' for f in files)}), *[('str_replace_based_edit_tool', {'command': 'create', 'path': f'/work/body/{f}', 'file_text': t}) for f, t in files.items()]]
        for step in out:
            for i, (tool, x) in enumerate(step):
                if x.get('path') == f'/work/body/commands/{X.mod(p)}.py' and x['command'] == 'create': step[i:i + 1] = [*put, (tool, {**x, 'file_text': body})]; done = True; break
        assert done, 'заглушка не нашла, куда положить эталон'; return out


def plan(repeats, only=None):
    """Порядок работ: по повторам, ветви внутри повтора - по жребию; кончатся деньги - целыми останутся первые пары."""
    rng = random.Random('ONION-01B/порядок ветвей'); order = X.orders('yaml', repeats); out = []
    for r in range(repeats): two = list(BRANCH); rng.shuffle(two); out += [(b, r + 1, order[r]) for b in two if only in (None, b)]
    return out


def dearest(benches):
    """Цена самой дорогой цепочки: средняя цена её шагов, умноженная на четыре. Смотрит на цены, а не на ответы."""
    by = {}
    for b in benches:
        for r in b.rows:
            if 'цена' in r: by.setdefault((b.branch, r['повтор']), []).append(r['цена'])
    return max([CHAIN, *(4 * sum(v) / len(v) for v in by.values())])


def waves(work, benches, purse, threads):
    """По нескольку цепочек сразу, ветви поровну. Новая пара не начинается, если денег на неё может не хватить: недостроенные пары сравнения не дают, а деньги тратят. Возвращает то, что не начато."""
    rest, step = list(work), len(benches)
    while rest:
        price = dearest(benches.values()); n = next((k for k in range(min(threads, len(rest)) // step * step, 0, -step) if purse.spent + SPARE * price * k <= purse.limit), 0); print('цепочек сразу', n, 'осталось', len(rest), 'потрачено', round(purse.spent, 4), 'цена цепочки', round(price, 4), flush=True)
        if not n: break
        now, rest = rest[:n], rest[n:]
        with cf.ThreadPoolExecutor(n) as ex: list(ex.map(lambda w: benches[w[0]].guard(benches[w[0]].build, w[0], w[1], w[2]), now))
    return rest


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--sets', required=True); ap.add_argument('--limit', type=float, required=True); ap.add_argument('--repeats', type=int, default=3); ap.add_argument('--threads', type=int, default=4); ap.add_argument('--prior', default=None); ap.add_argument('--stub', default=None); ap.add_argument('--only', choices=list(BRANCH), default=None); ap.add_argument('--flight', type=int, default=1)
    a = ap.parse_args(); a.model, a.effort, a.bodies, a.step_cost, a.sleep = 'haiku', 'medium', None, 0.0, time.sleep; os.makedirs(a.out, exist_ok=True)
    if a.stub: client = Stub(a.stub, f'{a.sets}/exact'); a.sleep = lambda s: None
    else:
        import anthropic; client = anthropic.Anthropic(max_retries=0, timeout=600.0)
    purse = P.Purse(a.limit, a.out + '/purse.json'); two = {b: Branch(a, client, b, purse) for b in BRANCH if a.only in (None, b)}; work = plan(a.repeats, a.only); print('ветви', list(two), 'тел', len(work), 'предел', a.limit, 'заглушка', a.stub, flush=True)
    if a.flight or not a.stub: [b.preflight(X.SETS['yaml']) for b in two.values()]
    left = waves(work, two, purse, a.threads); json.dump([[b, r] for b, r, _ in left], open(a.out + '/not-started.json', 'w'), ensure_ascii=False)
    json.dump(J.FELL, open(a.out + '/judge_fell.json', 'w'), ensure_ascii=False); bad = sum(b.errors for b in two.values())
    print('потрачено', round(purse.spent, 4), 'не начато', len(left), 'прогонов', sum(len(b.rows) for b in two.values()), 'сбоев стенда', bad, 'падений судьи', len(J.FELL), J.FELL[:3]); sys.exit(3 if bad else 0)


if __name__ == '__main__': main()
