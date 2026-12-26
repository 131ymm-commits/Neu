"""Cases of task D6 (rstpatch). The kind names the rule that a case is about.

A case is made from the old and the new texts of some files: the patch goes to standard input, the new texts to the folder.
"""
import difflib
import hashlib
import random
import re

GUIDE = [
    'Guide\n=====',
    'Get the package from the server_ and unpack it.',
    '.. _server: https://example.com/pkg',
    'Run ``make`` and then ``make install``.\nIt takes a minute.',
    'Settings\n--------',
    'Set *PREFIX* to choose the target folder.\nThe default is |prefix|.',
    '.. |prefix| replace:: /opt',
    '- bin\n- lib\n- share',
    'Read `the faq`_ before you ask in the chat.',
    '.. _the faq: https://example.com/faq',
    'License\n=======',
    'Free for all, see [1]_ for the text.',
    '.. [1] The file LICENSE.',
]
NOTES = ['Notes\n=====', 'The first release.', 'It has *one* command.', 'More will follow.', 'Please report bugs.', 'Thank you.']
BROKEN = {
    'emphasis': 'The *quick start comes first.',
    'strong': 'This is **very important.',
    'literal': 'Run ``make install to build it.',
    'later': 'A paragraph of two lines\nwith a *mark in the second.',
    'title': 'Installation\n=====',
    'list': '- one\n- two\nthree',
    'target': 'See install_ for details.',
    'version': 'Version |release| is out.',
    'video': '.. youtube:: abc',
    'key': 'Press :kbd:`Enter` now.',
    'quote': 'As they say:\n\n    never change\na running system.',
}
FINE = ['A new paragraph.', 'Two new lines\nof plain text.', '- red\n- green', 'See the `site <https://example.com>`__.', 'code::\n\n    x = *p']


def edit(blocks, *steps):
    """A changed copy; steps: (number, new block), (number, None) to delete, ('+', number, blocks) to insert before it."""
    groups = [[block] for block in blocks] + [[]]
    for step in steps:
        if step[0] == '+':
            groups[step[1]][:0] = step[2]
        else:
            groups[step[0]][-1:] = [] if step[1] is None else [step[1]]
    return [block for group in groups for block in group]


def text_of(blocks):
    """The text of a file; a list of blocks gets blank lines between them."""
    return blocks if blocks is None or isinstance(blocks, str) else '\n\n'.join(blocks) + '\n'


def blob(text):
    data = text.encode()
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()[:7]


def git_diff(old_path, new_path, old, new, context=3):
    """One file of a patch as git writes it; None means that the file does not exist on this side."""
    assert old != new or old_path != new_path, old_path
    out = [f'diff --git a/{old_path} b/{new_path}\n']
    if old is None:
        out += ['new file mode 100644\n', f'index 0000000..{blob(new)}\n']
    elif new is None:
        out += ['deleted file mode 100644\n', f'index {blob(old)}..0000000\n']
    else:
        if old_path != new_path:
            alike = round(100 * difflib.SequenceMatcher(None, old, new).ratio())
            out += [f'similarity index {alike}%\n', f'rename from {old_path}\n', f'rename to {new_path}\n']
        if old == new:
            return ''.join(out)
        out.append(f'index {blob(old)}..{blob(new)} 100644\n')
    a, b = (old or '').splitlines(keepends=True), (new or '').splitlines(keepends=True)
    names = '/dev/null' if old is None else f'a/{old_path}', '/dev/null' if new is None else f'b/{new_path}'
    for line in difflib.unified_diff(a, b, *names, n=context):
        start = re.match(r'@@ -(\d+)', line)
        if start:                    # git repeats the last line above the hunk that begins with a letter
            above = [t for t in a[:max(int(start[1]) - 1, 0)] if re.match(r'[A-Za-z_$]', t)]
            line = line.rstrip('\n') + (f' {above[-1].strip()}' if above else '') + '\n'
        out.append(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n')
    return ''.join(out)


def cases():
    rng = random.Random(20261225)
    out = []

    def add(kind, files, *opts, context=3, absent=()):
        """files: path or (old path, path) -> (old blocks, new blocks) or the lines of the patch itself.
        None: no such file on this side; absent: files that are not in the folder."""
        patch, folder = [], {}
        for path, texts in files.items():
            if isinstance(texts, str):
                patch.append(texts)
                continue
            old_path, new_path = path if isinstance(path, tuple) else (path, path)
            old, new = map(text_of, texts)
            patch.append(git_diff(old_path, new_path, old, new, context))
            if new is not None and new_path not in absent:
                folder[new_path] = new
        out.append({'kind': kind, 'args': list(opts), 'stdin': ''.join(patch), 'files': folder})

    def broken(*names):
        return [BROKEN[name] for name in names]

    def some(count):
        return broken(*rng.sample(sorted(BROKEN), count))

    def mess(*names, base=GUIDE):
        """The document with broken blocks at random places, but not before the title."""
        blocks = list(base)
        for block in broken(*names):
            blocks.insert(rng.randrange(1, len(blocks) + 1), block)
        return blocks

    # added: problems on lines that came with the patch
    for name in BROKEN:
        before = 0 if name in ('title', 'key') else rng.randrange(1, 4)
        old = mess(*rng.sample(sorted(BROKEN), before), base=GUIDE if len(name) > 5 else NOTES)
        add('added', {'guide.rst': (old, edit(old, ('+', rng.randrange(1, len(old) + 1), broken(name))))})
    add('added', {'guide.rst': (GUIDE, edit(GUIDE, (1, 'Get the package from the *server_ and unpack it.')))})
    flawed = GUIDE + broken('emphasis')
    add('added', {'guide.rst': (flawed, edit(flawed, (4, 'All settings\n--------'), (7, '- bin\n- lib\nshare')))})

    # far: the patch takes away or doubles something that an unchanged line needs
    add('far', {'guide.rst': (GUIDE, edit(GUIDE, (2, None)))})
    add('far', {'guide.rst': (flawed, edit(flawed, (6, None), (9, '.. _faq: https://example.com/faq')))})
    add('far', {'guide.rst': (flawed, edit(flawed, (12, None)))})
    add('far', {'guide.rst': (flawed, edit(flawed, ('+', 11, ['.. _server: https://example.org/other'])))})
    flawed = mess('target', 'strong')
    add('far', {'guide.rst': (flawed, [b.replace('.. _the faq', '.. _faq').replace('_server', '_Server') for b in flawed])})
    whole = text_of(mess('strong'))
    add('far', {'guide.rst': (whole, whole.replace('unpack it.\n\n..', 'unpack it.\n..'))})
    add('far', {'guide.rst': (whole, whole.replace('- share\n\n', '- share\n'))})
    roles = ['Keys\n====', '.. role:: key', 'Press :key:`Esc` to stop.', 'Text.', 'A *text.', 'Press :key:`Tab` to go on.']
    add('far', {'keys.rst': (roles, edit(roles, (1, None)))})
    add('far', {'keys.rst': (roles, edit(roles, (1, '.. role:: button'), (5, 'Press :button:`Tab` to go on.')))})
    levels = ['A\n=====', 'B\n-----', 'C\n~~~~~', 'Text.', 'D\n=====', 'E\n-----', 'A ``text.', 'F\n~~~~~', 'Text.']
    add('far', {'tree.rst': (levels, edit(levels, (5, None)))})
    add('far', {'tree.rst': (levels, edit(levels, (5, 'E\n~~~~~')))})
    many = ['Links\n=====', 'See home_.', 'Text.', 'Text.', 'See home_ and home_.', 'See `home`_.', '.. _home: https://example.com', 'See shop_.']
    add('far', {'links.rst': (many, edit(many, (6, None)))})
    add('far', {'links.rst': (many, edit(many, (6, None), ('+', 8, ['.. _shop: https://example.com/shop'])))})
    links = ['Links\n=====', 'See `this page`__ and `that page`__.', 'A *text.', '.. __: https://example.com/this', 'More.', '.. __: https://example.com/that', 'The end.']
    add('far', {'links.rst': (links, edit(links, (3, None)))})
    add('far', {'links.rst': (links[:-1], edit(links[:-1], (5, None)))})
    add('far', {'notes.rst': (NOTES + ['An example::\n\n    make all'], NOTES + ['An example::'])})

    # paragraph: rst-lint reports at the first line of a paragraph
    lines = ['one line of text', 'and a second one', 'the third', 'the last line']

    def paragraph(*changes, base=lines):
        """The paragraph between two others, with some of its lines replaced; None deletes a line."""
        new = [dict(changes).get(i, line) for i, line in enumerate(base)]
        return ['Before *this.', '\n'.join(line for line in new if line is not None), 'After.']

    starred = paragraph((1, 'and a *second one'))
    for old, new in [
        (paragraph(), paragraph((2, 'the *third'))), (starred, paragraph((1, 'and a *second one'), (3, 'the *last line'))),
        (starred, paragraph((0, 'one line of new text'), (1, 'and a *second one'))), (starred, paragraph((0, None), (1, 'and a *second one'))),
        (starred, paragraph((0, 'a new line\none line of text'), (1, 'and a *second one'))), (starred, paragraph((1, 'and a second one'), (2, 'the *third'))),
        (paragraph((1, 'and *a *second one')), paragraph((1, 'and *a second one'), (2, '*the *third'))),
        (starred, paragraph((1, 'and a *second one'), (2, 'the **third'))), (paragraph((0, '*one'), (2, 'see x_')), paragraph((0, '*one'), (2, 'see x_ y_'))),
    ]:
        add('paragraph', {'text.rst': (old, new)})
    add('paragraph', {'text.rst': (starred, paragraph((1, 'and a *second one\n'), (2, 'the *third')))})
    whole = text_of(starred)
    add('paragraph', {'text.rst': (whole, whole.replace('text\nand', 'text\n\nand'))})
    add('paragraph', {'text.rst': (whole, whole.replace('*this.\n\n', '*this.\n'))})
    add('paragraph', {'text.rst': (whole, whole.replace('Before *this.\n\n', ''))})

    # old: problems that were there before, usually at another line
    for steps in [(('+', 1, FINE[:2]),), ((1, None), (3, 'Thanks.')), (('+', 2, FINE[2:4]), (4, None))]:
        blocks = mess('emphasis', 'title', 'target', 'video', base=NOTES)
        add('old', {'notes.rst': (blocks, edit(blocks, *steps))})
    blocks = NOTES[:1] + some(5)
    add('old', {'notes.rst': (blocks, blocks[:1] + ['One more line.'] + blocks[1:])}, '-u')
    add('old', {'notes.rst': (blocks, blocks[:1] + blocks[3:])})
    add('old', {'notes.rst': (blocks, NOTES + broken('list'))})
    links.remove('.. __: https://example.com/that')          # a problem at the end of the text, with or without a line number
    add('old', {'links.rst': (links, edit(links, ('+', 1, FINE[:1]), ('+', 6, broken('strong'))))})
    add('old', {'links.rst': (links[:4], links[:4] + ['The *end.'])})
    add('old', {'notes.rst': (NOTES + ['An example::'], NOTES[:1] + NOTES[2:] + broken('target') + ['An example::'])})
    add('old', {'notes.rst': (NOTES[:1] + blocks[3:], NOTES[:1] + FINE + blocks[4:]), 'other.rst': (blocks, ['Intro.'] + blocks)})

    # mixed: old and new problems in one file, several hunks
    for count in (1, 2, 3, 4, 5, 6):
        old = mess(*rng.sample(sorted(BROKEN), count % 4 + 1), base=GUIDE if count < 4 else NOTES)
        steps = [('+', place, some(1) if rng.random() < 0.6 else [rng.choice(FINE)]) for place in sorted(rng.sample(range(1, len(old) + 1), count))]
        add('mixed', {'guide.rst': (old, edit(old, *steps, (rng.randrange(1, len(old)), None)))}, *[(), ('-u',), ('-w', '30')][count % 3])
    old = mess('emphasis', 'emphasis', base=NOTES)
    add('mixed', {'notes.rst': (old, [old[0], *broken('emphasis'), *old[1:], *broken('emphasis')])})
    for context in (0, 0, 1, 2):
        old = mess('strong', 'target')
        add('mixed', {'guide.rst': (old, edit(old, (2, None), ('+', 5, some(1)), ('+', len(old), some(1))))}, context=context)
    for opts in [(), ('-u',), ('--level', 'error')]:
        old = mess(*rng.sample(sorted(BROKEN), 4), base=NOTES)
        new = old[1:]
        rng.shuffle(new)
        add('mixed', {'notes.rst': (old, [old[0], *new, *some(1)])}, *opts)

    # files: several files in one patch
    a, b = mess('strong', base=NOTES), mess('literal', base=GUIDE[:7])
    add('files', {'a.rst': (a, a + broken('list')), 'b.rst': (b, b + broken('target'))})
    add('files', {'a.rst': (a, a + FINE[:1]), 'b.rst': (b, edit(b, (1, None), ('+', 2, broken('emphasis'))))})
    add('files', {'docs/a.rst': (a, a + broken('key')), 'docs/deep/b.rst': (NOTES, NOTES + broken('video')), 'z.rst': (a, FINE[:1] + a)}, '-u')
    add('files', {'a.rst': (NOTES, NOTES + broken('strong')), 'b.rst': (NOTES, NOTES + broken('strong'))}, '-w', '20')
    add('files', {'a.rst': (roles, edit(roles, (3, 'Words.'))), 'b.rst': (NOTES, NOTES + ['Press :key:`F1`.'])})
    add('files', {'README.rst': (a, edit(a, (0, 'Read me\n====='))), 'setup.py': ('import os\n', 'import sys\n'), 'x.rst': (a, FINE[1:2] + a)})

    add('files', {'a.rst': (NOTES, NOTES + broken('later')), 'b.rst': (a, FINE[:2] + a), 'c.rst': (b, b[:1] + b[2:]), 'd.rst': (NOTES, NOTES[1:])})
    add('files', {name: (blocks, edit(blocks, ('+', 2, some(1)))) for name, blocks in (('a.rst', a), ('b.rst', NOTES), ('c.rst', b[:4]))}, '--level', 'error')

    # skipped: other files, deleted files; added and renamed files
    code = 'x = 1\ny = *2\n'
    add('skipped', {'main.py': (code, code + 'z = "*'), 'notes.txt': (NOTES, NOTES + broken('strong'))})
    add('skipped', {'gone.rst': (mess('strong', base=NOTES), None), 'notes.rst': (NOTES, NOTES + broken('strong'))})
    add('skipped', {'main.py': (code, None), 'tool.rst.in': (None, broken('strong')), 'tool.rst': (None, broken('strong'))}, absent=['tool.rst.in'])
    add('skipped', {'new.rst': (None, NOTES[:2] + broken('title', 'version'))})
    add('skipped', {'empty.rst': (NOTES[:2] + broken('emphasis'), ''), 'new.rst': (None, FINE[:2])})
    add('skipped', {('old.rst', 'new.rst'): (GUIDE, GUIDE), 'notes.rst': (a, edit(a, ('+', 3, broken('emphasis'))))})
    add('skipped', {'run.rst': 'diff --git a/run.rst b/run.rst\nold mode 100644\nnew mode 100755\n', 'z.rst': (a, a + broken('version'))})
    picture = 'diff --git a/logo.png b/logo.png\nindex 0ddf2ba..76c2f0c 100644\nBinary files a/logo.png and b/logo.png differ\n'
    add('skipped', {'a.rst': (a, a + broken('title')), 'logo.png': picture, 'z.rst': (a, a + broken('target'))})
    add('skipped', {('a/guide.rst', 'b/guide.rst'): (a, a + broken('list'))})
    add('skipped', {('guide.rst', 'guide.txt'): (a, a + broken('list')), ('notes.txt', 'notes.rst'): (a, FINE[:1] + a)})
    add('skipped', {'last.rst': ('Text.\n\nThe *end', 'Text.\n\nThe *end\n\n**now')})

    # level: --level
    for level in ('debug', 'info', 'warning', 'error', 'severe'):
        old = ['Guide\n=====', *broken('key', 'emphasis')]
        add('level', {'guide.rst': (old, FINE[:1] + old + ['3. third'] + broken('video', 'strong', 'target'))}, '--level', level)
    add('level', {'guide.rst': (GUIDE, edit(GUIDE, (1, 'Get the package.'), ('+', 8, ['License\n-------'])))}, '--level', 'info')
    add('level', {'guide.rst': (GUIDE, edit(GUIDE, (2, None), (3, 'Run ``make.')))}, '--level', 'error', '-u')
    add('level', {'notes.rst': (NOTES, NOTES + ['Title\n=='] + broken('strong'))}, '--level', 'info', '-w', '40')

    # view: -u and -w N change only the diffs
    old = mess('later', base=NOTES)
    new = edit(old, (0, 'All notes\n========='), (3, 'It has **many commands, and every one of them has a page of its own in the manual.'), ('+', 5, ['\tTab *here']))
    for opts in [('-u',), ('-w', '20'), ('-w', '60'), ('-w', '0'), ('-u', '-w', '10'), ()]:
        add('view', {'notes.rst': (old, new)}, *opts)
    add('view', {'groesse.rst': (['Größe', '価格は *100円 です。'], ['Größe', '価格は *200円 です。', '日本語の **長い文章がここに続きます。'])}, '-w', '12')

    # edge: empty input, files that do not exist
    out.append({'kind': 'edge', 'args': [], 'stdin': None, 'files': {'guide.rst': text_of(mess('strong'))}})
    out.append({'kind': 'edge', 'args': ['--level', 'info', '-u'], 'stdin': '', 'files': {}})
    add('edge', {'guide.rst': (GUIDE, GUIDE + broken('strong'))}, absent=['guide.rst'])
    add('edge', {'a.rst': (NOTES, NOTES + broken('strong')), 'b.rst': (NOTES, NOTES + FINE[:1])}, absent=['b.rst'])
    add('edge', {'a.rst': (NOTES, NOTES + broken('strong')), 'b.txt': (NOTES, NOTES + FINE[:1])}, absent=['b.txt'])
    add('edge', {'one.rst': ('*x', '*y')})
    add('edge', {'one.rst': ('*x\n', 'y\n')})
    for case in out:
        texts = [case['stdin'] or '', *case['files'].values()]
        assert sum(len(text.encode()) for text in texts) <= 4096, (case['kind'], case['args'])
    return out
