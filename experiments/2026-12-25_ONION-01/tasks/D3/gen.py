"""Cases of task D3 (csvrst). The kind names the rule that a case is about."""
import csv
import io
import random

CLEAN = [
    'plain text', '*new*', '**bold**', '``make install``', 'H\\ :sub:`2`\\ O', '`docs <https://example.com>`_', '3 * 4 = 12',
    '\\*literal star', 'https://example.com/a_b', ':math:`a^2`', '42', '3.5 V', 'yes, no', 'say "hi"', '',
]
INLINE = [
    '*oops', '**bold', '``code', '`name', 'see install_', '|x| items', ':foo:`x`', 'old *new', 'a *b* and *c', '(*d', '__x__ `t`__ and y__',
]
MULTILINE = [
    '- one\n- two\nthree', 'Installation\n=====', 'Usage:\n\n    quote\nback', 'term\n  meaning\nnext', 'first\nsecond\n   third', '.. nope:: x',
    'one\n\ntwo *three', '.. note::\n\n   deep *inside\n', '1. a\n2. b\nc', 'code::\n\n  x = 1\ny = 2', 'line\n\n.. image::', '* a\n\n  * b *c\n',
]
FINE_MULTILINE = ['- one\n- two', 'first\n\nsecond', 'Title\n=====\n\nText', 'code::\n\n  x = *p', '| a\n| b', 'term\n  meaning', 'two\nlines']


def csv_text(rows, delimiter=','):
    """Rows as CSV text; an empty row gives a blank line."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=delimiter, lineterminator='\n')
    for row in rows:
        if row:
            writer.writerow(row)
        else:
            out.write('\n')
    return out.getvalue()


def cases():
    rng = random.Random(20261225)
    out = []

    def add(kind, files, *opts, delimiter=','):
        """files: name -> rows, the CSV text, or None for a file that does not exist."""
        texts = {name: rows if isinstance(rows, str) else csv_text(rows, delimiter) for name, rows in files.items() if rows is not None}
        out.append({'kind': kind, 'args': [*opts, *files], 'stdin': None, 'files': texts})

    def table(rows, columns, *bad, clean=CLEAN):
        """A table of clean cells with the bad ones at random places below the header."""
        cells = [rng.choice(clean) for _ in range(rows * columns - len(bad))]
        for text in bad:
            cells.insert(rng.randrange(len(cells) + 1), text)
        return [['name', 'text', 'note', 'more'][:columns]] + [cells[i:i + columns] for i in range(0, len(cells), columns)]

    # clean: no problems, no marks
    add('clean', {'t.csv': table(3, 2)})
    add('clean', {'t.csv': table(1, 3)})
    add('clean', {'t.csv': table(4, 3)}, '--level', 'error')
    add('clean', {'t.csv': table(2, 2, clean=FINE_MULTILINE)})
    add('clean', {'t.csv': [['name', 'text']]})
    add('clean', {'t.csv': table(2, 3), 'u.csv': table(2, 1)})
    add('clean', {'t.csv': table(2, 2, 'a | b', '|| c')})

    # inline: broken markup and unknown names on one line
    for text in INLINE:
        add('inline', {'t.csv': table(rng.randrange(1, 4), rng.randrange(2, 4), text)})
    add('inline', {'t.csv': table(3, 2, *INLINE[:3])})
    add('inline', {'t.csv': table(3, 3, *INLINE[3:8])})
    add('inline', {'t.csv': [['name', 'text'], ['a', 'see install_ and *more'], ['b', '*x **y ``z']]})
    add('inline', {'t.csv': [['name', 'text'], ['a', '|u| and |v| and |u|'], ['b', 'x_ y_ `z']]})

    add('inline', {'t.csv': table(4, 3, *rng.sample(INLINE, 5))})
    add('inline', {'t.csv': table(2, 4, *rng.sample(INLINE, 6))})

    # header: the header row is linted too
    add('header', {'t.csv': [['*name', 'text'], ['a', 'b']]})
    add('header', {'t.csv': [['name', 'size (*)', 'cost*', 'id_'], ['a', '1', '2', '3']]})
    add('header', {'t.csv': [['``a', '**b', '|c|']]})
    add('header', {'t.csv': [['name', 'in_', 'out_'], ['x', '*1', '2'], ['*y', '3', '4']]})
    add('header', {'t.csv': [['`name'], ['`name'], ['`name`']]}, '-p', '1')
    add('header', {'t.csv': [['Two\nlines *here', 'b'], ['c', 'd']]})
    add('header', {'t.csv': [['- a\n- b\nc', '|n|'], ['**1**', '|n|']]})
    add('header', {'t.csv': [['a_', 'b']], 'u.csv': [['a', 'b_'], ['a_', 'b']]})

    # multiline: cells with line breaks, problems below the first line of a cell
    for text in MULTILINE:
        add('multiline', {'t.csv': table(2, 2, text)})
    add('multiline', {'t.csv': table(3, 2, *MULTILINE[:2], clean=FINE_MULTILINE + ['x'])})
    add('multiline', {'t.csv': [['name', 'text'], ['a', MULTILINE[4]], ['b\nc', '*d'], [MULTILINE[0], 'e\n']]})
    for count in (2, 3, 4):
        add('multiline', {'t.csv': table(count, 3, *rng.sample(MULTILINE, count), clean=CLEAN + FINE_MULTILINE)})
    add('multiline', {'t.csv': '"na\nme",text\r\na,"*x\r\n\r\n*y"\r\n'})

    # apart: what one cell defines is unknown in the others
    target = '.. _install: https://example.com\n\nsee install_'
    role = '.. role:: key\n\n:key:`Enter`'
    unit = '.. |mm| replace:: millimetre\n\n5 |mm|'
    add('apart', {'t.csv': [['name', 'text'], ['a', target], ['b', 'see install_']]})
    add('apart', {'t.csv': [['name', 'text'], ['a', role], ['b', ':key:`Esc`']]})
    add('apart', {'t.csv': [['name', 'text'], ['a', ':key:`Esc`'], ['b', role], ['c', role]]})
    add('apart', {'t.csv': [['name', 'text'], ['a', unit], ['5 |mm|', 'c']]})
    add('apart', {'t.csv': [['name', 'text'], ['a', role]], 'u.csv': [['name'], [':key:`Tab`']]})
    add('apart', {'t.csv': [['name', 'text'], ['a', '.. default-role:: strong\n\n`x`'], ['b', '`y`']]})

    add('apart', {'t.csv': [['name', 'text'], ['a', '.. [1] A note.\n\nsee [1]_'], ['see [1]_', 'c']]})
    add('apart', {'t.csv': [['name', 'text'], ['a', '.. role:: ui(strong)\n\n:ui:`File`'], [':ui:`Edit`', ':UI:`View`']]}, '--level', 'info')

    # pipes: | in the text
    add('pipes', {'t.csv': [['a|b', 'text'], ['1', '``x | y``'], ['2', '*p|q']]})
    add('pipes', {'t.csv': [['name', 'text'], ['a', '| first\n| second *x'], ['b', '\\|c|']]})
    add('pipes', {'t.csv': [['name', 'text'], ['||', '|x|'], ['|', '|y|_']]}, '-p', '0')
    add('pipes', {'t.csv': [['name', 'text'], ['a|', '<br>'], ['[^1]', '`b|']]})
    add('pipes', {'t.csv': [['name', 'text'], ['a', '|x|\n|y| z'], ['b', '``c|d``|']]})
    add('pipes', {'t.csv': [['|a|', 'b||c'], ['``|', '|d|e']]})
    add('pipes', {'t.csv': [['a', 'b'], ['1|', '2*'], ['*3', '|4']]}, '-d', '|', delimiter='|')
    add('pipes', {'t.csv': [['name', 'text'], ['a', '+---+\n| x |\n+---+\nno'], ['b', '|']]})

    # level: --level, messages with line breaks
    info = [['name', 'text'], ['a', ':foo:`x`'], ['b', 'Title\n=='], ['c', '3. third'], ['d', '*e']]
    for level in ('debug', 'info', 'warning', 'error', 'severe'):
        add('level', {'t.csv': info}, '--level', level)
    add('level', {'t.csv': table(2, 2, '.. nope:: x', '`a <https://a.example>`_ and `a <https://b.example>`_')}, '--level', 'info')
    add('level', {'t.csv': table(2, 2, 'see install_', '``x')}, '--level', 'error')
    add('level', {'t.csv': table(2, 3, '.. _unused:\n\ntext', 'see `x y`_')}, '--level', 'info')
    add('level', {'t.csv': table(2, 2, '`a`__', '.. image::')})
    add('level', {'t.csv': table(2, 2, '*x', '- a\n- b\nc')}, '--level', 'severe', '-p', '1')

    # files: numbers run on, footnotes stand below their table
    add('files', {'a.csv': table(2, 2, '*x'), 'b.csv': table(2, 2, '``y')})
    add('files', {'a.csv': table(2, 2, '*x', 'y_'), 'b.csv': table(1, 2)})
    add('files', {'a.csv': table(1, 2), 'b.csv': table(2, 2, '|z|', '*x **y')})
    add('files', {'a.csv': table(1, 1, 'a_'), 'b.csv': table(1, 2), 'c.csv': table(1, 2, 'c_')})
    add('files', {'docs/a.csv': table(2, 2, 'one\n\n*x'), './b.csv': table(1, 2, '`y')}, '-p', '1')
    add('files', {'z.csv': table(1, 2, '*z'), 'a b.csv': table(1, 2, '*a')})
    add('files', {'a.csv': table(2, 2, '*x', '**y', '``z'), 'b.csv': table(1, 2, 'k_')}, '--level', 'error')
    add('files', {'a.csv': table(1, 3, *INLINE[1:3]), 'b.csv': [['name', 'text']], 'c.csv': table(2, 2, *INLINE[4:7])}, '-p', '0')
    add('files', {'a.csv': table(2, 2, MULTILINE[1], '*x'), 'b.csv': 'name\n\n"y\n\n*z"\n'}, '--level', 'info')
    add('files', {'a.csv': table(1, 1, '*x'), 'b.csv': table(1, 1, '*x'), 'c.csv': table(1, 1, '*x'), 'd.csv': table(1, 1, '*x')})
    add('files', {'a.csv': [['*n']], 'b.csv': [['*n']], 'c.csv': [['*n']]}, '-d', ';')

    # options: padding, delimiter, short rows, blank lines, other alphabets
    add('options', {'t.csv': table(3, 3, '*x', 'y_')}, '-p', '0')
    add('options', {'t.csv': table(2, 3, '``x', 'a;b *c')}, '-d', ';', delimiter=';')
    add('options', {'t.csv': table(2, 2, '**x')}, '-d', '\t', '-p', '4', delimiter='\t')
    add('options', {'t.csv': 'name,text\na;*b\n'}, '-d', ';')
    add('options', {'t.csv': 'name\na,*b\nc,d,**e\n'})
    add('options', {'t.csv': 'name:text\n"a:b":*c\n:d_:e'}, '-d', ':', '-p', '1')
    add('options', {'t.csv': 'name,text\n\n*a\n\n,*b\n'})
    add('options', {'t.csv': [['Größe', '価格'], ['*klein', '100円 *税込'], ['«groß»', '「*」']]})
    add('options', {'t.csv': [['имя', 'текст'], ['ёж', 'см. раздел_'], ['naïve `x', '😀 **ok']]}, '-p', '3')

    # bad: exit code 1, nothing printed
    add('bad', {'t.csv': None})
    add('bad', {'t.csv': ''})
    add('bad', {'t.csv': table(2, 2, '*x'), 'u.csv': None})
    add('bad', {'t.csv': table(2, 2), 'u.csv': '', 'v.csv': table(1, 2)})
    add('bad', {'a.csv': table(1, 2, 'a_'), 'b.csv': None, 'c.csv': table(1, 1)}, '-p', '1')
    add('bad', {'docs/t.csv': None, 't.csv': [['a']]}, '--level', 'info')
    return out
