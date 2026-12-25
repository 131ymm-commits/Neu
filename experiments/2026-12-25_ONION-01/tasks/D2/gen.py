"""Cases of task D2 (csvtdiff). The kind names the rule that a case is about."""
import csv
import io
import random

STOCK = [
    ['sku', 'item', 'price', 'stock', 'note'],
    ['A-101', 'Hammer', '12.50', '40', 'steel'],
    ['A-102', 'Saw', '18.00', '7', ''],
    ['A-103', 'Nails 3x60', '4.20', '1200', 'per box'],
    ['A-104', 'Screwdriver', '6.75', '85', 'PH2'],
    ['B-201', 'Bucket', '3.10', '60', '10 l'],
    ['B-202', 'Broom', '7.90', '22', ''],
    ['B-203', 'Rope', '0.80', '500', 'per metre'],
    ['C-301', 'Lamp', '24.00', '9', 'LED'],
    ['C-302', 'Cable', '1.35', '340', '3x1.5'],
    ['C-303', 'Socket', '2.60', '75', ''],
    ['D-401', 'Paint', '31.00', '12', 'white, 5 l'],
    ['D-402', 'Brush', '2.25', '48', ''],
    ['D-403', 'Tape', '1.10', '160', '50 m'],
    ['E-501', 'Gloves', '5.40', '33', 'size 9'],
    ['E-502', 'Mask', '0.95', '410', 'FFP2'],
    ['E-503', 'Helmet', '19.80', '6', 'yellow'],
]
EXTRA = [
    ['F-601', 'Ladder', '89.00', '2', 'aluminium, 6 steps'], ['A-105', 'Pliers', '9.30', '31', ''],
    ['B-204', 'Hose', '14.40', '18', '25 m'], ['C-304', 'Fuse', '0.45', '900', '16 A'],
]
WORDS = ['blue', 'to order', 'sold out', 'x', '', 'see the new catalogue', '1', 'PH3']


def table(n, columns='sku item price stock note'):
    """The first n rows of the stock list with these columns."""
    places = [STOCK[0].index(name) for name in columns.split()]
    return [[row[i] for i in places] for row in STOCK[:n + 1]]


def csv_text(rows, delimiter=',', quoting=csv.QUOTE_MINIMAL):
    out = io.StringIO()
    csv.writer(out, delimiter=delimiter, lineterminator='\n', quoting=quoting).writerows(rows)
    return out.getvalue()


def edit(rows, *steps):
    """A changed copy: ('set', row, column, text), ('del', row), ('add', row, cells), ('swap', row, row),
    ('col+', place, name, texts), ('col-', name), ('col>', name, place), ('name', old, new)."""
    rows = [list(row) for row in rows]
    for step, *a in steps:
        header = rows[0]
        if step == 'set':
            rows[a[0]][header.index(a[1])] = a[2]
        elif step == 'del':
            del rows[a[0]]
        elif step == 'add':
            rows.insert(a[0], list(a[1]))
        elif step == 'swap':
            rows[a[0]], rows[a[1]] = rows[a[1]], rows[a[0]]
        elif step == 'col+':
            for i, row in enumerate(rows):
                row.insert(a[0], a[1] if i == 0 else a[2][(i - 1) % len(a[2])])
        elif step == 'col-':
            i = header.index(a[0])
            for row in rows:
                del row[i]
        elif step == 'col>':
            i = header.index(a[0])
            for row in rows:
                row.insert(a[1], row.pop(i))
        elif step == 'name':
            header[header.index(a[0])] = a[1]
    return rows


def cases():
    rng = random.Random(20261225)
    out = []

    def add(kind, old, new, *opts, names=('old.csv', 'new.csv'), delimiter=','):
        """old, new: rows, the CSV text, or None for a file that does not exist."""
        files = {}
        for name, rows in zip(names, (old, new)):
            if rows is not None:
                files[name] = rows if isinstance(rows, str) else csv_text(rows, delimiter)
        out.append({'kind': kind, 'args': [*opts, *names], 'stdin': None, 'files': files})

    def changed(table, count):
        """A copy with `count` random changes of rows and cells, always different from the table."""
        rows = table
        while rows == table:
            rows = [list(row) for row in table]
            for _ in range(count):
                r = rng.randrange(1, len(rows))
                what = rng.random()
                if what < 0.6 or len(rows) < 4:
                    c = rng.randrange(min(1, len(rows[0]) - 1), len(rows[0]))
                    rows[r][c] = rng.choice(WORDS + [rows[r][c] + '0', rows[r][c][:-1]])
                elif what < 0.8:
                    del rows[r]
                else:
                    extra = rng.choice(EXTRA)
                    rows.insert(r, [extra[STOCK[0].index(name)] for name in rows[0]])
        return rows

    # widths: the change makes a column wider or narrower
    five = table(5)
    for new in [
        edit(five, ('set', 2, 'note', 'japanese, folding')), edit(five, ('set', 3, 'item', 'Nails')),
        edit(five, ('set', 1, 'price', '112.50'), ('set', 1, 'stock', '4')), edit(five, ('add', 6, EXTRA[0])),
        edit(five, ('del', 4)), edit(five, ('del', 1), ('set', 2, 'stock', '12000')),
        edit(five, ('set', 3, 'stock', '12')), edit(five, ('set', 2, 'item', 'Saw, fine'), ('set', 5, 'note', '')),
    ]:
        add('widths', five, new)
    add('widths', table(1), edit(table(1), ('set', 1, 'item', 'Claw hammer')))
    add('widths', table(0), table(2))
    add('widths', table(3, 'item'), table(4, 'item'))
    for n in (4, 6, 8):
        rows = table(n, rng.choice(['sku item note', 'item price stock', 'sku price note stock']))
        add('widths', rows, edit(changed(rows, 2), ('set', 1, rows[0][1], rng.choice(['a much longer text', '-']))))

    # columns: added, dropped, moved, renamed
    four = table(4)
    for old, new in [
        (four, edit(four, ('col+', 5, 'place', ['hall 1', 'hall 2']))),
        (four, edit(four, ('col+', 0, 'id', ['1', '2', '3', '4']))),
        (four, edit(four, ('col-', 'note'))),
        (four, edit(four, ('col-', 'sku'), ('col-', 'price'))),
        (four, edit(four, ('name', 'stock', 'left'))),
        (four, edit(four, ('col>', 'note', 1))),
        (four, edit(four, ('col>', 'price', 0), ('set', 2, 'price', '17.00'))),
        (four, edit(four, ('col-', 'item'), ('col+', 2, 'ean', ['', '4006381']), ('set', 3, 'stock', '1100'))),
        (edit(four, ('col+', 2, 'old id', ['7', '', '9'])), edit(four, ('del', 2))),
        (table(3, 'sku item'), table(3, 'price stock')),
        (table(3, 'sku price'), edit(table(3, 'price sku'), ('add', 4, ['1.00', 'Z-9']))),
        (edit(four, ('col+', 1, 'b', ['x']), ('col+', 0, 'a', ['y'])), edit(four, ('col+', 5, 'c', ['z']))),
    ]:
        add('columns', old, new)

    # sort: -k COLUMN
    for n, key, steps in [
        (6, 'sku', []), (6, 'item', [('set', 2, 'price', '17.50')]), (5, 'price', [('set', 3, 'price', '9.00')]),
        (5, 'stock', [('set', 1, 'stock', '800')]), (6, 'note', [('del', 3)]), (7, 'note', [('set', 1, 'note', '')]),
        (4, 'sku', [('add', 2, EXTRA[1])]), (5, 'item', [('name', 'note', 'remark')]), (4, 'stock', [('col>', 'stock', 0), ('set', 2, 'stock', '100')]),
        (6, 'sku', [('col-', 'price'), ('add', 1, ['B-204', 'Hose', '18', '25 m'])]),
    ]:
        rows = table(n)
        new = edit(rows, *steps)
        body = new[1:]
        rng.shuffle(body)
        add('sort', rows, [new[0]] + body, '-k', key)
    words = [['name', 'n'], ['zoe', '10'], ['Bob', '9'], ['ann', '100'], ['Émile', '9'], ['', '1'], ['Bob', '2']]
    add('sort', words, edit(words, ('swap', 1, 5), ('set', 3, 'n', '99')), '-k', 'name')
    add('sort', words, edit(words, ('swap', 2, 6), ('swap', 1, 4)), '-k', 'n')
    nine = table(9)
    new = edit(nine, ('set', 3, 'price', '4.35'), ('del', 7))
    add('sort', nine, [new[0]] + new[:0:-1], '-u', '-k', 'item')
    new = edit(four, ('set', 4, 'price', '675'), ('set', 1, 'note', ''))
    add('sort', four, [new[0]] + new[:0:-1], '-d', ';', '-k', 'price', delimiter=';')

    # far: hunks that do not begin at the first line repeat the header line
    for n, columns, steps in [
        (10, 'sku item price', [('set', 9, 'price', '1.45')]), (12, 'sku item stock', [('set', 2, 'stock', '8'), ('set', 11, 'stock', '0')]),
        (12, 'item note', [('del', 10)]), (16, 'sku price', [('set', 8, 'price', '25.00'), ('del', 16)]),
        (16, 'item stock', [('set', 1, 'stock', '41'), ('set', 8, 'stock', '10'), ('set', 15, 'stock', '400')]),
        (9, 'sku item note', [('add', 10, EXTRA[0][:2] + ['new'])]), (7, 'sku item', [('set', 6, 'item', 'Broom, wide')]),
        (6, 'sku item', [('set', 5, 'item', 'Bin')]), (10, 'sku stock', [('set', 1, 'stock', '39'), ('set', 8, 'stock', '8')]),
        (10, 'sku stock', [('set', 1, 'stock', '39'), ('set', 9, 'stock', '341')]),
        (11, 'item price', [('col+', 2, 'checked', ['']), ('set', 10, 'price', '2.61')]),
    ]:
        rows = table(n, columns)
        add('far', rows, edit(rows, *steps))
    checked = edit(table(11, 'item price'), ('col+', 0, 'checked', ['']))
    add('far', checked, edit(checked, ('col-', 'checked'), ('set', 11, 'price', '30.00')))
    ids = table(15, 'sku stock')
    add('far', ids, edit(ids, ('add', 15, ['E-500', '1']), ('del', 1)))
    rows = table(14, 'item price')
    add('far', rows, edit(rows, ('set', 12, 'price', '2.30')), '-k', 'price')

    # unified: -u
    for n, columns, count, opts in [
        (3, 'sku item price', 1, ()), (5, 'sku item price stock note', 2, ()), (12, 'sku item stock', 3, ()), (8, 'item note', 2, ('-k', 'item')),
        (6, 'sku price', 2, ('-p', '0')), (4, 'item stock note', 1, ('-w', '10')), (14, 'sku item', 4, ()),
    ]:
        rows = table(n, columns)
        add('unified', rows, changed(rows, count), '-u', *opts)
    add('unified', four, edit(four, ('col-', 'note'), ('set', 2, 'price', '19.00')), '-u')
    add('unified', table(9, 'sku item'), edit(table(9, 'sku item'), ('set', 9, 'item', 'Cable, red')), '-u')
    items = table(16, 'item')
    add('unified', items, edit(items, ('set', 3, 'item', 'Nails 4x70'), ('set', 14, 'item', 'Glove')), '-u')
    add('unified', four, edit(four, ('col>', 'stock', 0), ('set', 4, 'stock', '84')), '-u', '-w', '0')
    add('unified', table(5, 'sku note'), edit(table(5, 'sku note'), ('add', 1, ['A-100', 'the "old" one'])), '-u')
    add('unified', table(2, 'sku stock'), edit(table(2, 'sku stock'), ('set', 1, 'stock', '41')), '-u')

    # width: -w N
    for n, columns, count, width in [
        (3, 'sku item price', 1, '12'), (4, 'sku item price stock note', 2, '30'), (3, 'item note', 1, '100'), (5, 'sku item stock', 2, '0'),
        (4, 'sku price stock', 2, '20'), (10, 'sku item', 3, '16'), (2, 'item', 1, '8'), (3, 'sku note', 1, '200'),
    ]:
        rows = table(n, columns)
        add('width', rows, changed(rows, count), '-w', width)
    prices = table(13, 'sku price')
    add('width', prices, edit(prices, ('set', 2, 'price', '18.50'), ('set', 12, 'price', '2.30')), '-w', '9')
    add('width', five, edit(five, ('col-', 'note')), '-w', '40')
    add('width', table(3, 'sku item'), table(4, 'sku item'), '-w', '15', '-p', '1')
    add('width', table(9, 'sku stock'), edit(table(9, 'sku stock'), ('set', 8, 'stock', '10')), '-w', '11', '-k', 'sku')

    # same: nothing to print
    mixed = [five[0]] + [five[i] for i in (4, 2, 5, 1, 3)]
    add('same', five, five)
    add('same', five, mixed, '-k', 'sku')
    add('same', five, csv_text(five, quoting=csv.QUOTE_ALL), '-u')
    add('same', four, edit(four, ('col>', 'note', 0)))
    add('same', 'sku,item,note\nA-1,Saw,\nA-2,Axe,\n', 'sku,item,note\nA-1,Saw\nA-2,Axe\n')
    add('same', 'sku,item\nA-1,Saw  \nA-2,Axe\n', 'sku,item\r\nA-1,Saw\r\nA-2,Axe\r\n')
    add('same', table(0), table(0), '-w', '40')

    # options: padding, delimiter, other alphabets, names of files
    towns = [['Stadt', 'Einwohner'], ['Köln', '1084000'], ['Łódź', '655000'], ['東京', '13960000'], ['Αθήνα', '643000']]
    add('options', towns, edit(towns, ('set', 3, 'Einwohner', '14094000')))
    add('options', towns, edit(towns, ('set', 2, 'Stadt', 'Lodz'), ('add', 4, ['京都', '1460000'])), '-k', 'Stadt', '-w', '20')
    add('options', towns, edit(towns, ('del', 1)), '-u', '-p', '1')
    add('options', four, edit(four, ('set', 1, 'note', 'steel, 500 g')), '-d', ';', delimiter=';')
    add('options', four, edit(four, ('set', 1, 'note', '')), '-d', '\t', '-p', '0', delimiter='\t')
    add('options', table(3, 'sku item'), edit(table(3, 'sku item'), ('swap', 1, 2)), '-p', '4', names=('v1/stock.csv', 'v2/stock.csv'))
    add('options', table(2), edit(table(2), ('del', 2)), names=('stock 2024.csv', 'stock 2025.csv'))
    add('options', 'a,b\n1,2\n\n3,4\n', 'a,b\n1,2\n3,4\n')
    add('options', 'a,b\n-- x,1\n++ y,2\n', 'a,b\n++ y,2\n-- z,1\n')
    add('options', 'a,b\n-- x,1\n', 'a,b\n++ y,2\n', '-u')
    add('options', 'a|b,c\n1|2,3\n', 'a|b,c\n1|2,4\n', '-p', '1')

    # bad: exit code 2, nothing printed
    add('bad', None, four)
    add('bad', four, None)
    add('bad', '', four)
    add('bad', four, '', '-u')
    add('bad', None, None)
    add('bad', four, five, '-k', 'colour')
    add('bad', four, edit(four, ('col-', 'sku')), '-k', 'sku')
    add('bad', table(3, 'item price'), four, '-k', 'sku', '-w', '20')
    return out
