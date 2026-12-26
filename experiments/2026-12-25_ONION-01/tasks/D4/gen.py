"""Cases of task D4 (prfiles). The kind names the rule that a case is about."""
import difflib
import json
import random

CODE = '''import os
import sys


def main():
    name = sys.argv[1]
    print("Hello", name)
    return 0


def size(path):
    return os.stat(path).st_size


if __name__ == "__main__":
    sys.exit(main())'''.split('\n')
CONFIG = '''[server]
host = localhost
port = 8080
debug = true
workers = 4

[log]
level = info
file = app.log
rotate = daily
keep = 7

[cache]
size = 64
ttl = 300'''.split('\n')
GUIDE = '''# Guide

Install the package with pip.
Then run the program once.

## Settings

All settings live in one file.
Change the port if it is taken.
Restart the server after a change.

## Help

Ask in the chat or open an issue.'''.split('\n')
TEXTS = [CODE, CONFIG, GUIDE]
LINES = ['', 'timeout = 30', '    pass', 'See the changelog for details.', '# TODO: tests', '\tmake all', 'name = "Zoë"', 'x']


def edit(lines, *steps):
    """A changed copy; steps: (number, new text), (number, None) to delete, ('+', number, texts) to insert before the line."""
    lines = [[line] for line in lines] + [[]]
    for step in steps:
        if step[0] == '+':
            lines[step[1]][:0] = step[2]
        else:
            lines[step[0]][-1:] = [] if step[1] is None else [step[1]]
    return [line for group in lines for line in group]


def patch(old, new, context=3, heading=None):
    """The hunks as the API gives them: no file names, no line break at the end."""
    out = list(difflib.unified_diff(old, new, n=context, lineterm=''))[2:]
    if heading:
        out = [f'{line} {heading}' if line.startswith('@@ ') and not line.startswith('@@ -1,') else line for line in out]
    return '\n'.join(out)


def changed(name, old, *steps, status='modified', **more):
    return {'filename': name, 'status': status, 'patch': patch(old, edit(old, *steps)), **more}


def new_file(name, lines, **more):
    return {'filename': name, 'status': 'added', 'patch': patch([], lines), **more}


def gone(name, lines, **more):
    return {'filename': name, 'status': 'removed', 'patch': patch(lines, []), **more}


def cases():
    rng = random.Random(20261225)
    out = []

    def add(kind, records, *opts):
        """records: a list of records or the text of standard input."""
        text = records if records is None or isinstance(records, str) else json.dumps(records, ensure_ascii=False)
        out.append({'kind': kind, 'args': list(opts), 'stdin': text, 'files': {}})

    def some(name, count, text=None):
        """A file with `count` random changes."""
        old = text or rng.choice(TEXTS)
        steps = []
        while edit(old, *steps) == old:
            steps = []
            for i in sorted(rng.sample(range(len(old)), count)):
                what = rng.random()
                if what < 0.5:
                    steps.append((i, rng.choice([old[i] + ' # new', old[i].upper() + '.', old[i][:-3] + '...', *LINES])))
                elif what < 0.7:
                    steps.append((i, None))
                else:
                    steps.append(('+', i, rng.sample(LINES, rng.randrange(1, 4))))
        return changed(name, old, *steps)

    # modified: one or more files with small changes
    add('modified', [changed('app.conf', CONFIG, (2, 'port = 9090'))])
    add('modified', [changed('src/main.py', CODE, (6, '    print("Hi", name)'), (11, '    return os.path.getsize(path)'))])
    add('modified', [changed('docs/guide.md', GUIDE, (2, None), ('+', 13, ['Read the FAQ first.', '']))])
    add('modified', [changed('app.conf', CONFIG, ('+', 5, ['threads = 2'])), changed('src/main.py', CODE, (0, None))])
    add('modified', [{'filename': 'src/main.py', 'status': 'modified', 'patch': patch(CODE, edit(CODE, (11, '    return None')), heading='def size(path):')}])
    add('modified', [{'filename': 'app.conf', 'status': 'modified', 'patch': patch(CONFIG, edit(CONFIG, (1, 'host = 0.0.0.0'), (14, 'ttl = 60')), context=1)}])
    for count in (2, 3, 4):
        add('modified', [some('src/main.py', count, CODE), some('app.conf', 2, CONFIG)])
        add('modified', [some(name, 1 + count % 3) for name in ('a.txt', 'lib/b.txt', 'c')[:count]])

    # new-or-gone: status added and removed
    add('new-or-gone', [new_file('notes.txt', ['one', 'two', 'three'])])
    add('new-or-gone', [gone('old/notes.txt', ['one', 'two', 'three'])])
    add('new-or-gone', [new_file('VERSION', ['1.0'])])
    add('new-or-gone', [gone('VERSION', ['1.0']), new_file('src/version.py', ['VERSION = "1.0"'])])
    add('new-or-gone', [new_file('src/main.py', CODE), changed('app.conf', CONFIG, (3, 'debug = false'))])
    add('new-or-gone', [gone('app.conf', CONFIG[:6]), gone('guide.md', GUIDE[:4]), new_file('README', ['See docs.', ''])])
    add('new-or-gone', [new_file('a.txt', ['x'] * 5), new_file('b.txt', [])])
    add('new-or-gone', [{'filename': 'copy.conf', 'status': 'added', 'previous_filename': 'app.conf', 'patch': patch([], CONFIG[:3])}])
    add('new-or-gone', [{**new_file('run.sh', ['#!/bin/sh', 'exec python main.py']), 'patch': patch([], ['#!/bin/sh', 'exec python main.py']) + '\n\\ No newline at end of file'}])
    add('new-or-gone', [gone('data.csv', ['id,name', '1,Ann', '-- end', '++ more'])])

    # renamed: previous_filename, with and without a patch
    add('renamed', [changed('src/app.py', CODE, (6, '    print(name)'), status='renamed', previous_filename='src/main.py')])
    add('renamed', [{'filename': 'docs/guide.md', 'status': 'renamed', 'previous_filename': 'GUIDE.md'}])
    add('renamed', [changed('b/app.conf', CONFIG, (4, 'workers = 8'), status='renamed', previous_filename='a/app.conf'),
                    {'filename': 'b/run.sh', 'status': 'renamed', 'previous_filename': 'a/run.sh', 'patch': ''}])
    add('renamed', [changed('app.conf', CONFIG, (4, 'workers = 8'), previous_filename='app.conf')])
    add('renamed', [changed('app.conf', CONFIG, (4, None), previous_filename=None)])
    add('renamed', [changed('new.conf', CONFIG, (8, 'file = new.log'), status='copied', previous_filename='app.conf'), some('app.conf', 1, CONFIG)])
    add('renamed', [{**gone('b.txt', ['bye']), 'previous_filename': 'a.txt'}])
    add('renamed', [changed('a -> b.txt', GUIDE, (0, '# The guide'), status='renamed', previous_filename='a.txt')], '-u')

    add('renamed', [changed('café.md', GUIDE, *[(i, GUIDE[i] + ' ') for i in (2, 3, 7, 8, 9)], status='renamed', previous_filename='Кафе.md'),
                    some('app.conf', 1, CONFIG)], '--max', '4')

    # counts: how ydiff pairs old and new lines
    for old, new in [
        (['alpha', 'beta', 'gamma'], ['alpha', 'BETA', 'gamma']),
        (['alpha one', 'beta two', 'gamma three'], ['alpha 1', 'gamma 3']),
        (['a', 'b', 'c', 'd'], ['a', 'x', 'y', 'z', 'd']),
        (['a', 'one long line of text', 'z'], ['a', 'something else', 'one long line of the text', 'more', 'z']),
        (['def f(x):', '    return x', ''], ['def f(x, y):', '    y = y or x', '    return x + y', '']),
        (['x = 1', 'y = 2'], ['y = 2', 'x = 1']),
        (['', '', 'end'], ['', 'end', '']),
        (['    if a:', '        b()', 'c()'], ['if a:', '    b()', 'c()']),
        (['value: 10  ', 'tab\there'], ['value: 10', 'tab    here']),
        (['- item', '-- option', '--- rule'], ['+ item', '++ option', '--- rule', '+++ rule']),
        (['1', '2', '3', '4', '5', '6'], ['2', '4', '6', '8']),
        (['the quick brown fox', 'jumps over', 'the lazy dog'], ['the quick red fox', 'the lazy dogs', 'sleep']),
    ]:
        add('counts', [{'filename': 'file.txt', 'status': 'modified', 'patch': patch(old, new)}])
    add('counts', [some('a.txt', 6), some('b.txt', 5)])
    add('counts', [{'filename': 'app.conf', 'status': 'modified', 'patch': patch(CONFIG, edit(CONFIG, (1, None), (3, 'debug = no'), (4, None), ('+', 9, ['zip = 1'])), context=0)}])
    add('counts', [changed('main.py', CODE, (5, '    who = sys.argv[1]'), (6, '    greeting = "Hello"'), (7, '    print(greeting, who)'), ('+', 8, ['    return 0', '']))])

    # max: a diff with more than N rows changed is not shown
    three = (1, 'host = example.org'), (7, 'level = debug'), (13, 'size = 128')
    for limit in ('3', '2', '0'):
        add('max', [changed('app.conf', CONFIG, *three)], '--max', limit)
    add('max', [new_file('a.txt', ['x', 'y', 'z']), changed('app.conf', CONFIG, *three, (4, None)), gone('b.txt', ['x', 'y'])], '--max', '3')
    add('max', [new_file('a.txt', ['x'] * 5), gone('b.txt', ['y'] * 4), new_file('c.txt', ['z'] * 6)], '--max', '4', '-u')
    add('max', [changed('app.conf', CONFIG, *three), changed('main.py', CODE, (0, None))], '--max', '1')
    add('max', [new_file('ids.txt', [str(i % 10) for i in range(200)])], '-u')
    add('max', [new_file('ids.txt', [str(i % 10) for i in range(201)]), some('a.conf', 1, CONFIG)])
    add('max', [{'filename': 'x.txt', 'status': 'modified', 'patch': patch(['a', 'b', 'c'], ['a', 'x', 'y', 'c'])}], '--max', '2')
    add('max', [changed('app.conf', CONFIG, (2, 'port = 1'), (10, 'keep = 1')), {'filename': 'logo.png', 'status': 'added'}], '--max', '0')

    # none: records without a diff
    add('none', [{'filename': 'logo.png', 'status': 'added'}])
    add('none', [{'filename': 'logo.png', 'status': 'modified', 'patch': None}, changed('app.conf', CONFIG, (0, '[web]'))])
    add('none', [changed('app.conf', CONFIG, (0, '[web]')), {'filename': 'empty.txt', 'status': 'added', 'patch': ''}, some('main.py', 2, CODE)])
    add('none', [{'filename': 'a.bin', 'status': 'removed'}, {'filename': 'b.bin', 'status': 'renamed', 'previous_filename': 'c.bin'}])
    add('none', [{'filename': 'run.sh', 'status': 'changed', 'additions': 0, 'deletions': 0}, new_file('a', ['1'])], '--max', '1')

    add('none', [{'filename': 'img/a.png', 'status': 'added'}, {'filename': 'img/b.png', 'status': 'removed'}], '--cols=30', '-u')
    add('none', [{'filename': 'a.bin', 'status': 'modified'}, new_file('b', ['1', '2', '3']), changed('c.conf', CONFIG, (3, None))], '--max', '2')

    # forms: JSON Lines, one object, no records, other fields
    full = {'sha': '6dcb09b5', 'filename': 'app.conf', 'status': 'modified', 'additions': 9, 'deletions': 9, 'changes': 18,
            'blob_url': 'https://example.com/blob', 'patch': patch(CONFIG, edit(CONFIG, (14, 'ttl = 600')))}
    add('forms', [full, {'sha': None, **new_file('b.txt', ['b'])}])
    add('forms', json.dumps(full))
    add('forms', '\n'.join(json.dumps(r) for r in [full, gone('b.txt', ['b', ''])]) + '\n')
    add('forms', json.dumps(some('guide.md', 2, GUIDE)) + '\n\n' + json.dumps({'filename': 'x.bin', 'status': 'added'}))
    add('forms', json.dumps([full, some('c.txt', 1)], indent=2))
    add('forms', json.dumps({**full, 'status': 'renamed', 'previous_filename': 'b.conf'}, indent=4) + '\n', '-u')
    add('forms', '[]')
    add('forms', '[]\n', '--cols=20', '-u')
    add('forms', [{**full, 'patch': full['patch'] + '\n'}, new_file('Größe/日本語.txt', ['größer', '日本語のテキスト', 'x'])])

    # table: --cols=N and -t change only the overview
    longer = [changed('services/billing/config/production.conf', CONFIG, (2, 'port = 81'), status='renamed', previous_filename='config/billing.conf'),
              new_file('docs/one/two/three.md', ['three'])]
    for opts in [(), ('--cols=60',), ('--cols=60', '-t'), ('-t',), ('--cols=200',), ('--cols=40', '-u')]:
        add('table', longer, *opts)
    add('table', [some('src/main.py', 2, CODE)], '--cols=30')
    add('table', [some('src/main.py', 2, CODE)], '--cols=30', '-t')
    add('table', [{'filename': '100', 'status': 'added', 'patch': patch([], ['a'])}, {'filename': '7', 'status': 'added', 'patch': patch([], ['b', 'c'])}], '--cols=50')
    add('table', [{'filename': 'assets/images/logo.png', 'status': 'added'}], '--cols=25', '-t')

    add('table', [*longer, {'filename': 'x', 'status': 'removed'}], '--cols=45', '-t', '-u')

    # view: -u and -w N change only the diffs
    wide = changed('README', GUIDE, (7, 'All settings live in one file, `app.conf`, in the folder where the program was started.'), (3, 'Then run it.'))
    for opts in [('-u',), ('-w', '20'), ('-w', '60'), ('-w', '0'), ('-u', '-w', '10'), ()]:
        add('view', [wide], *opts)
    add('view', [some('a.conf', 3, CONFIG), new_file('b.txt', ['\tindented', 'a\tb'])], '-u')
    add('view', [some('a.conf', 3, CONFIG), new_file('b.txt', ['\tindented', 'a\tb'])], '-w', '25')
    add('view', [new_file('東京.txt', ['東京は日本の首都です。人口は約千四百万人です。', '大阪'])], '-w', '16')
    add('view', [new_file('a.txt', ['0123456789', '']), changed('b.conf', CONFIG, (6, '[logging]'))], '-w', '8')
    add('view', [some('main.py', 4, CODE)], '-w', '30', '--cols=70', '--max', '50')

    # bad: exit code 1, nothing printed
    good = changed('app.conf', CONFIG, (0, '[web]'))
    add('bad', None)
    add('bad', '\n \n')
    add('bad', {'message': 'Not Found', 'documentation_url': 'https://docs.example.com/rest', 'status': '404'})
    add('bad', [good, {'status': 'added', 'patch': patch([], ['a'])}])
    add('bad', [{**good, 'filename': None}])
    add('bad', [good, 'app.conf'])
    add('bad', '[' + json.dumps(good))
    add('bad', json.dumps(good) + '\nerror: rate limit\n', '-u')
    add('bad', [{**good, 'filename': 7}], '--max', '3')
    return out
