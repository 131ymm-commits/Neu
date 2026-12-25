"""Cases of task D5 (rstbase). The kind names the rule that a case is about.

A case has an older and a present state of the files; BASELINE.json holds the problems of the older state,
written down as rst-lint with docutils 0.23.2 reports them.
"""
import json
import random

WARNING, ERROR = ('WARNING', 2), ('ERROR', 3)
# name: text, line of the problem inside the text, type and level, message, step (0 parser, 1 substitutions, 2 references)
BROKEN = {
    'emphasis': ('The *quick start comes first.', 0, WARNING, 'Inline emphasis start-string without end-string.', 0),
    'strong': ('This is **very important.', 0, WARNING, 'Inline strong start-string without end-string.', 0),
    'literal': ('Run ``make install to build it.', 0, WARNING, 'Inline literal start-string without end-string.', 0),
    'later': ('A paragraph of two lines\nwith a *mark in the second.', 0, WARNING, 'Inline emphasis start-string without end-string.', 0),
    'title': ('Installation\n=====', 1, WARNING, 'Title underline too short.', 0),
    'list': ('- one\n- two\nthree', 2, WARNING, 'Bullet list ends without a blank line; unexpected unindent.', 0),
    'target': ('See install_ for details.', 0, ERROR, 'Unknown target name: "install".', 2),
    'faq': ('Read `the faq`_ before you ask.', 0, ERROR, 'Unknown target name: "the faq".', 2),
    'version': ('Version |release| is out.', 0, ERROR, 'Undefined substitution referenced: "release".', 1),
    'video': ('.. youtube:: abc', 0, ERROR, 'Unknown directive type "youtube".', 0),
    'key': ('Press :kbd:`Enter` now.', 0, ERROR, 'Unknown interpreted text role "kbd".', 0),
}
# what rst-lint reports at level info before the error itself
NOTES = {
    'video': 'No directive entry for "youtube" in module "docutils.parsers.rst.languages.en".\nTrying "youtube" as canonical directive name.',
    'key': 'No role entry for "kbd" in module "docutils.parsers.rst.languages.en".\nTrying "kbd" as canonical role name.',
}
PLAIN = ['Welcome to the guide.', 'Use *pip* to install it.', '- red\n- green', 'All settings live in one file.', 'Ask in the chat.',
         'An example::\n\n    make all', 'Größe: 10 m, `docs <https://example.com>`__.', 'Two lines\nof text.']
HEAD = 'Guide\n====='


def compose(blocks):
    """The text of the blocks and its problems in the order in which rst-lint reports them."""
    lines, found = [], []
    for block in blocks:
        text, *problem = BROKEN.get(block, (block,))
        if lines:
            lines.append('')
        if problem:
            offset, (kind, level), message, step = problem
            line = len(lines) + 1 + offset
            if block in NOTES:
                found.append((0, line, 'INFO', 1, NOTES[block]))
            found.append((step, line, kind, level, message))
        lines += text.split('\n')
    found.sort(key=lambda problem: problem[0])
    return '\n'.join(lines) + '\n', found


def record(source, line, kind, level, message):
    return {'line': line, 'source': source, 'level': level, 'type': kind, 'message': message, 'full_message': message}


def baseline(files, level=2):
    """What `rst-lint --format json` writes for these files."""
    return [record(name, *problem[1:]) for name, blocks in files.items() for problem in compose(blocks)[1] if problem[3] >= level]


def json_lines(records):
    return ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in records)


def cases():
    rng = random.Random(20261225)
    out = []

    def add(kind, records, present, *opts, name='baseline.json'):
        """records: a list, the text of the baseline, or None (no such file); present: file name -> blocks, None (no such file)."""
        files = {} if records is None else {name: records if isinstance(records, str) else json.dumps(records, ensure_ascii=False)}
        files.update({f: compose(blocks)[0] for f, blocks in present.items() if blocks is not None})
        out.append({'kind': kind, 'args': [*opts, name, *present], 'stdin': None, 'files': files})

    def doc(*broken, plain=3):
        """A title, plain paragraphs and the broken ones at random places, in the given order."""
        places = sorted(rng.sample(range(plain + len(broken)), len(broken)))
        texts = rng.sample(PLAIN, plain)
        for place, block in zip(places, broken):
            texts.insert(place, block)
        return [HEAD] + texts

    def some(count):
        return rng.sample(sorted(BROKEN), count)

    one = {'guide.rst': doc('emphasis')}
    every = {'guide.rst': doc(*BROKEN, plain=2)}

    # known: every problem is in the baseline, at the same line
    add('known', baseline(one), one)
    add('known', baseline(every), every)
    for count in (2, 3, 4):
        files = {'guide.rst': doc(*some(count)), 'faq.rst': doc(*some(count - 1), plain=2)}
        add('known', baseline(files), files)
    files = {'guide.rst': doc('strong', 'literal', 'list')}
    add('known', baseline(files), {'guide.rst': [block if block in BROKEN else 'The text of this paragraph is different now.' if '\n' not in block else block
                                                 for block in files['guide.rst']]})
    add('known', list(reversed(baseline(every))), every)
    files = {'docs/a.rst': doc('emphasis', 'title'), 'docs/b.rst': doc('strong')}
    add('known', baseline(files), dict(reversed(files.items())))

    files = {'my docs/part 1.rst': doc('strong', 'key')}
    add('known', baseline(files), files, name='known.json')
    files = {'b.rst': doc('list', 'later'), 'a.rst': doc('video', 'strong', 'literal')}
    add('known', baseline(files), files, '--cols=20', '-t')

    # new: problems that no record fits
    add('new', baseline(one), {'guide.rst': one['guide.rst'] + ['strong']})
    add('new', baseline(one), {'guide.rst': one['guide.rst'], 'new.rst': doc('emphasis', 'literal')})
    add('new', baseline(one), {'guide.rst': one['guide.rst'] + ['target', 'version', 'title']})
    files = {'guide.rst': doc('strong', 'faq')}
    add('new', baseline(files), {'guide.rst': [block if block != 'faq' else 'target' for block in files['guide.rst']]})
    add('new', baseline({'guide.rst': [HEAD, 'title']}), {'guide.rst': [HEAD, 'title', 'Usage\n====', 'list']})
    for count in (1, 2, 3, 4):
        old = {'guide.rst': doc(*some(count)), 'faq.rst': doc(plain=2)}
        add('new', baseline(old), {'guide.rst': old['guide.rst'] + some(2), 'faq.rst': old['faq.rst'] + some(count)})

    where = compose(one['guide.rst'])[1][0][1]
    add('new', [record('guide.rst', where, 'ERROR', 3, BROKEN['emphasis'][3])], one)
    # rst-lint keeps a role that an earlier file of the same run has defined
    role, use = '.. role:: ui', 'Press :ui:`File` now.'
    add('new', baseline(one), {'a.rst': [role, use], 'b.rst': [use, 'strong']})
    add('new', baseline(one), {'b.rst': [use, 'strong'], 'a.rst': [role, use]})

    # moved: the same problems at other lines; which record is used
    add('moved', baseline(one), {'guide.rst': [HEAD, 'A new paragraph.', 'And one more.'] + one['guide.rst'][1:]})
    add('moved', baseline(every), {'guide.rst': [HEAD, 'An introduction\nof three\nlines.'] + every['guide.rst'][1:]})
    add('moved', baseline(every), {'guide.rst': [every['guide.rst'][0]] + every['guide.rst'][:0:-1]})
    e, text = ('WARNING', 2, BROKEN['emphasis'][3]), 'Plain text.'

    def at(*lines, total=12):
        """One line of text at every odd line; the emphasis is broken at the given ones."""
        return {'guide.rst': ['emphasis' if line in lines else text for line in range(1, 2 * total, 2)]}

    for old, now in [
        ((3, 7), (5,)), ((7, 3), (5,)), ((7,), (5, 7)), ((3, 21), (9, 11)), ((9, 21), (11, 13)), ((5, 9, 13), (7, 11)),
        ((1, 23), (13,)), ((15, 5, 11), (9, 11)), ((3, 5, 7), (5, 9, 23)), ((None, 9), (5,)), ((11, None), (5,)),
    ]:
        add('moved', [record('guide.rst', line, *e) for line in old], at(*now))
    files = {'a.rst': [text, 'emphasis', text, text], 'b.rst': [text, text, 'emphasis', text]}
    add('moved', baseline(files), {'a.rst': files['b.rst'], 'b.rst': files['a.rst']})

    for count in (3, 6):
        old = doc(*some(count))
        now = old[1:] + ['One more paragraph.', 'And another one.']
        rng.shuffle(now)
        add('moved', baseline({'guide.rst': old}), {'guide.rst': [HEAD] + now})

    # repeat: the same problem several times, more or fewer records
    for had, has in [(1, 3), (3, 1), (2, 4), (4, 2), (3, 3)]:
        old, now = doc(*['literal'] * had, plain=2), doc(*['literal'] * has, plain=4)
        add('repeat', baseline({'guide.rst': old}), {'guide.rst': now})
    twice = {'guide.rst': [text, 'Both *here and *there.', text]}
    add('repeat', [record('guide.rst', 3, *e)], twice)
    add('repeat', [record('guide.rst', 3, *e)] * 2, twice)
    add('repeat', [record('guide.rst', line, *e) for line in (3, 1, 3, 5)], twice)
    add('repeat', baseline({'guide.rst': doc('target', 'faq', 'target')}), {'guide.rst': doc('faq', 'target', 'faq')})

    add('repeat', baseline({'a.rst': doc('strong', 'strong'), 'b.rst': doc('strong')}), {'a.rst': doc('strong'), 'b.rst': doc(*['strong'] * 3)})

    # fixed: records that nothing used are listed
    add('fixed', baseline(one), {'guide.rst': doc()})
    add('fixed', baseline(every), {'guide.rst': doc('version', plain=2)})
    files = {'docs/setup/linux.rst': doc('title', 'key'), 'a.rst': doc('faq')}
    add('fixed', baseline(files), {name: doc() for name in files})
    add('fixed', baseline(files), {'a.rst': files['a.rst'], 'docs/setup/linux.rst': [HEAD, text]})
    add('fixed', [record('a.rst', line, *e) for line in (None, 7, 100)], {'a.rst': [HEAD, text]})
    for count in (2, 3, 5):
        old = {'guide.rst': doc(*some(count)), 'b.rst': doc(*some(2))}
        add('fixed', baseline(old), {'guide.rst': doc(*some(2)), 'b.rst': old['b.rst'][:-2]})
    add('fixed', list(reversed(baseline(every))), {'guide.rst': doc('strong', 'video')})

    # ignored: records of other files or below the level
    other = baseline({'old.rst': doc('emphasis', 'strong'), './guide.rst': one['guide.rst']})
    add('ignored', other, one)
    add('ignored', baseline(one) + other, one)
    add('ignored', other + baseline(one), {'guide.rst': doc()})
    add('ignored', baseline(one), {'./guide.rst': one['guide.rst']})
    add('ignored', baseline({'docs/guide.rst': one['guide.rst']}), {'guide.rst': one['guide.rst'], 'docs/guide.rst': doc()})
    add('ignored', baseline(every, level=1), every)
    add('ignored', baseline(every, level=1), {'guide.rst': doc('strong')})
    two = {'a.rst': doc('strong', 'video'), 'b.rst': doc('key')}
    add('ignored', baseline(two, level=1), {'b.rst': two['b.rst'] + ['title']})

    # level: --level for the problems and for the records
    add('level', baseline(every), every, '--level', 'error')
    add('level', baseline(every), {'guide.rst': doc('emphasis', 'title', 'faq')}, '--level', 'error')
    add('level', baseline(every, level=1), every, '--level', 'info')
    add('level', baseline(two), two, '--level', 'info')
    add('level', baseline(two, level=1), {'a.rst': doc('key'), 'b.rst': doc('strong')}, '--level', 'debug')
    add('level', baseline(every), every, '--level', 'severe')
    add('level', baseline(every, level=3), every, '--level', 'warning')
    add('level', baseline(two, level=1), {'a.rst': [text], 'b.rst': [text]}, '--level', 'info', '--cols=70')
    add('level', baseline({'a.rst': doc('faq', 'later', 'faq')}), {'a.rst': doc('faq', 'later', plain=5)}, '--level', 'error')

    # forms: JSON Lines, one object, an empty baseline
    add('forms', json_lines(baseline(two)), two)
    add('forms', '\n' + json_lines(baseline(every)[:2]) + ' \n' + json_lines(baseline(every)[2:4]), every)
    add('forms', json.dumps(baseline(one)[0]), {'guide.rst': doc('emphasis', 'emphasis')})
    add('forms', json.dumps(baseline(two), indent=2) + '\n', {'a.rst': doc(), 'b.rst': two['b.rst']})
    add('forms', '[]', every)
    add('forms', '[]\n', {'a.rst': doc(), 'b.rst': [text]})
    add('forms', '[ ]', one, '--level', 'error')
    add('forms', [], {'empty.rst': [], 'guide.rst': doc('literal')}, name='notes/known problems.json')
    add('forms', [record('Größe.rst', 1, 'ERROR', 3, 'Unknown target name: "größe".')], {'Größe.rst': ['Die größe_ fehlt.', 'Eine länge_ auch.']})

    # table: --cols=N and -t change only the list of fixed problems
    known = baseline(files) + baseline({'guide.rst': doc('list', 'video', 'emphasis', 'version')})
    for opts in [('--cols=60',), ('--cols=60', '-t'), ('-t',), ('--cols=200',), ('--cols=40', '-t')]:
        add('table', known, {'docs/setup/linux.rst': doc('strong'), 'a.rst': [text], 'guide.rst': doc('literal')}, *opts)
    add('table', baseline(one), {'guide.rst': doc()}, '--cols=30')
    add('table', baseline(one), one, '--cols=30', '-t')
    add('table', baseline(two), {'b.rst': [text]}, '--cols=50', '--level', 'error')
    add('table', baseline(two), {'b.rst': [text], 'a.rst': doc('key')}, '--cols=45')

    # bad: exit code 1, nothing printed
    good = baseline(one)
    add('bad', None, one)
    add('bad', '', one)
    add('bad', ' \n', one)
    add('bad', json.dumps(good)[:-2], one)
    add('bad', json_lines(good) + 'WARNING guide.rst:3 broken\n', one)
    add('bad', '"guide.rst"', one)
    add('bad', '[' + json.dumps(good[0]) + ', 5]', one)
    add('bad', good, {'gone.rst': None})
    add('bad', good, {'guide.rst': one['guide.rst'], 'gone.rst': None}, '--level', 'error')
    for case in out:
        assert sum(len(content.encode()) for content in case['files'].values()) <= 4096, case['args']
    return out
