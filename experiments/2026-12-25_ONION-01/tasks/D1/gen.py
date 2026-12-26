"""Cases of task D1 (mdjoin). The kind names the rule that a case is about."""
import csv
import io
import json
import random

HOSTS = ['web1', 'web2', 'db1', 'db2', 'cache', 'mail', 'build', 'vpn', 'ldap', 'proxy']
CELLS = {
    'owner': ['Ann', 'Bob', 'Chen', 'Dora', 'Émile', 'Ольга'],
    'role': ['frontend', 'database', 'queue', 'backup'],
    'rack': ['A1', 'A2', 'B7', 'C12'],
    'region': ['eu-west', 'us-east', 'ap-south-1'],
}
VALUES = {
    'status': ['up', 'down', 'degraded'],
    'cpu': [3, 17, 45, 99, 100],
    'load': [0.07, 1.5, 3.25, 12.0],
    'region': CELLS['region'],
    'up': [True, False],
    'tags': [[], ['prod'], ['prod', 'x86']],
}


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


def json_lines(records):
    return ''.join(json.dumps(record, ensure_ascii=False) + '\n' for record in records)


def cases():
    rng = random.Random(20261225)
    out = []

    def add(kind, key, rows, data, *opts, name='hosts.csv', delimiter=','):
        """rows: list of rows or the CSV text; data: records or the text of standard input."""
        text = data if data is None or isinstance(data, str) else json.dumps(data, ensure_ascii=False)
        files = {name: rows if isinstance(rows, str) else csv_text(rows, delimiter)}
        out.append({'kind': kind, 'args': [*opts, key, name], 'stdin': text, 'files': files})

    def record(host, *fields):
        return {'host': host, **{field: rng.choice(VALUES[field]) for field in fields}}

    def mixed(kind, *opts, empty=0.0, clash=0.0, lost=0.0, again=0.0, strays=0, new=2, **more):
        """A random list and random records; the numbers are the chances of each complication."""
        hosts = rng.sample(HOSTS, rng.randrange(3, 7) + strays)
        listed = hosts[strays:]
        columns = ['host'] + rng.sample(sorted(CELLS), rng.randrange(1, 4))
        rng.shuffle(columns)
        rows = [columns]
        for host in listed:
            rows.append([host if c == 'host' else '' if rng.random() < empty else rng.choice(CELLS[c]) for c in columns])
        fields = rng.sample([f for f in VALUES if f not in columns], new)
        shared = [c for c in columns if c != 'host'] if empty or clash else []
        data = [record(host, *fields) for host in hosts[:strays]]
        for host, row in zip(listed, rows[1:]):
            if rng.random() < lost:
                continue
            for _ in range(1 + (rng.random() < again) + (rng.random() < again)):
                one = {'host': host}
                for column in shared:
                    cell = row[columns.index(column)]
                    if not cell or rng.random() < clash:
                        one[column] = rng.choice(CELLS[column])
                    elif rng.random() < 0.5:
                        one[column] = cell
                one.update({field: rng.choice(VALUES[field]) for field in fields})
                data.append(one)
        rng.shuffle(data)
        add(kind, 'host', rows, data, *opts, **more)

    # simple: exactly one record for every row
    for n in range(1, 7):
        hosts = rng.sample(HOSTS, n)
        columns = ['host'] + ['owner', 'role', 'rack'][:[1, 2, 0, 2, 3, 1][n - 1]]
        fields = ['status', 'cpu', 'region', 'load'][:1 + n % 4]
        rows = [columns] + [[host] + [rng.choice(CELLS[c]) for c in columns[1:]] for host in hosts]
        data = [record(host, *fields) for host in hosts]
        add('simple', 'host', rows, data)
        rng.shuffle(data)
        add('simple', 'host', [row[1:] + row[:1] for row in rows], [dict(reversed(r.items())) for r in data])

    # several: many records for a row, many rows for a record, rows without records
    plain = [['host', 'owner'], ['web1', 'Ann'], ['web2', 'Bob'], ['db1', 'Chen']]
    ports = [['host', 'port', 'owner'], ['web1', '80', 'Ann'], ['web1', '443', 'Bob'], ['db1', '5432', 'Chen']]
    for rows, hosts in [
        (plain, 'web2 web1 web2 db1 web2'), (plain, 'web1 db1'), (plain, 'web2'), (plain, 'db1 db1 db1'),
        (ports, 'web1 db1'), (ports, 'db1 web1 web1'), (ports, 'web1 web1 web1'),
    ]:
        add('several', 'host', rows, [record(host, 'status', 'cpu') for host in hosts.split()])
    add('several', 'host', plain, [
        {'host': 'web2', 'status': 'up', 'cpu': 45},
        {'host': 'web1', 'cpu': 17, 'since': '2024-05-01', 'status': 'down'},
        {'host': 'web1', 'zone': 'z1'},
        {'host': 'db1', 'since': '2023-11-20'},
    ])
    add('several', 'host', plain, [
        {'host': 'mail', 'zone': 'z1', 'cpu': 1, 'status': 'up'},
        {'host': 'web2', 'status': 'up', 'cpu': 45},
        {'zone': 'z2', 'cpu': 17, 'host': 'web1'},
    ])
    for _ in range(5):
        mixed('several', lost=0.3, again=0.5, new=rng.randrange(1, 4))

    # fill: an empty cell takes the text of the field with the same name
    gaps = [['host', 'owner', 'port'], ['web1', '', '80'], ['web2', 'Bob', ''], ['db1', '', ''], ['mail', 'Dora', '25']]
    for data in [
        [{'host': 'web1', 'owner': 'Ann'}, {'host': 'web2', 'owner': 'Bob'}, {'host': 'db1', 'owner': None}, {'host': 'mail'}],
        [{'host': 'web1', 'port': 80}, {'host': 'web2', 'port': 0}, {'host': 'db1', 'port': 5432}, {'host': 'mail', 'port': 25}],
        [{'host': 'web1', 'owner': False}, {'host': 'web2', 'port': []}, {'host': 'db1', 'owner': {}, 'port': 1.50}, {'host': 'mail', 'owner': ''}],
        [{'host': 'web1', 'owner': ''}, {'host': 'web2', 'port': ''}, {'host': 'db1', 'owner': 'Ann', 'port': ''}, {'host': 'mail', 'port': None}],
        [{'host': 'web1', 'owner': 'Ann', 'up': True}, {'host': 'web1', 'owner': 'Ольга', 'up': False}, {'host': 'web1', 'up': True},
         {'host': 'web2', 'owner': 'Bob'}, {'host': 'db1'}, {'host': 'mail'}],
        [{'host': 'mail', 'cpu': 3, 'port': 25, 'load': 0.5, 'owner': 'Dora'}, {'host': 'db1', 'load': 2.0, 'port': 5432},
         {'host': 'web2', 'port': 8080, 'cpu': 9}, {'host': 'web1', 'owner': 'a very long name'}],
    ]:
        add('fill', 'host', gaps, data)
    for _ in range(6):
        mixed('fill', empty=0.5, new=rng.randrange(0, 3))

    # conflict: CELL (TEXT)
    known = [['host', 'owner', 'port'], ['web1', 'Ann', '80'], ['web2', 'Bob', '8.0'], ['db1', 'true', '5432']]
    for data in [
        [{'host': 'web1', 'owner': 'Bob'}, {'host': 'web2', 'owner': 'Bob'}, {'host': 'db1'}],
        [{'host': 'web1', 'port': 80}, {'host': 'web2', 'port': 8}, {'host': 'db1', 'port': 5432.0}],
        [{'host': 'web1', 'owner': 'ann'}, {'host': 'web2', 'owner': ['Bob', 'Ann']}, {'host': 'db1', 'owner': True}],
        [{'host': 'web1', 'owner': 'Ann', 'port': 443}, {'host': 'web1', 'owner': 'Chen', 'port': 80}, {'host': 'web2'}, {'host': 'db1'}],
        [{'host': 'web1', 'owner': None, 'port': ''}, {'host': 'web2', 'port': 8.0}, {'host': 'db1', 'port': '5432', 'owner': 'true'}],
        [{'host': 'db1', 'port': '5432 ', 'up': True}, {'host': 'web2', 'owner': 'Bob (Ann)'}, {'host': 'cache', 'port': 6379}],
    ]:
        add('conflict', 'host', known, data)
    for _ in range(6):
        mixed('conflict', clash=0.5, empty=0.2, again=0.3, new=rng.randrange(0, 3))

    # stray: records that belong to no row
    for data in [
        [{'host': 'mail', 'cpu': 5}],
        [record('web1', 'status'), record('web2', 'status'), record('db1', 'status'), record('vpn', 'status', 'cpu', 'load')],
        [record('web1', 'cpu'), {'host': None, 'cpu': 1}, {'cpu': 2, 'load': 0.5}, {'host': '', 'cpu': 30}],
        [record('Web1', 'status'), record(' web1', 'status'), record('web1', 'status'), record('web', 'status')],
        [record('mail', 'up', 'tags'), {'name': 'spare', 'up': None}, record('vpn', 'load', 'tags')],
        [{}, record('db1', 'cpu'), {'host': 'web1|web2', 'cpu': 1e3}],
    ]:
        add('stray', 'host', plain, data)
    ids = [['id', 'item'], ['7', 'rope'], ['8', 'lamp'], ['True', 'mask'], ['1.5', 'nail']]
    add('stray', 'id', ids, [{'id': 7, 'price': 2.5}, {'id': 8.0, 'price': 30}, {'id': True, 'price': 1}, {'id': 1.50, 'price': 0.01}])
    add('stray', 'id', ids, [{'id': '7', 'n': 1}, {'id': '07', 'n': 2}, {'id': 'true', 'n': 3}, {'id': [7], 'n': 4}, {'id': {'a': 1}, 'n': None}])
    add('stray', 'host', plain, [record('mail', 'cpu')], name='lists/all hosts.csv')
    add('stray', 'host', [['host', 'owner']], [record('web1', 'cpu', 'region'), record('db1', 'region', 'cpu')], name='./new.csv')
    for _ in range(5):
        mixed('stray', strays=rng.randrange(1, 4), lost=0.2, clash=rng.choice([0, 0.4]), new=rng.randrange(1, 4))

    # values: how JSON values look in the cells of new columns
    three = [['host'], ['web1'], ['web2'], ['db1']]
    for values in [
        [None, True, False], [1e3, -0.5, 12345678901234567890], [[], [1, 'b', None], [[1], {'c': 2.50}]],
        [{'a': 1}, {'a': {'b': [True]}}, {}], ['a|b', 'say "hi"', 'x, y'], ['日本語', 'ß', 'né'], ['', ' ', '  x  '],
        ['\\n', '`code`', '*star*'], ['1.0', 1.0, 1], ['😀', '\u00a0', 'e\u0301'],
    ]:
        add('values', 'host', three, [{'host': row[0], 'value': value, 'n': n} for n, (row, value) in enumerate(zip(three[1:], values))])
    add('values', 'host', three, [{'host': 'web1', 'a b': 1, 'Größe': '10 m'}, {'host': 'web2', '': 'no name', 'Host': 'x'}, {'host': 'db1'}])

    # jagged: short rows, short header, blank lines, a name twice, empty keys
    for text, key, data in [
        ('host,owner,port\nweb1\nweb2,Bob\ndb1,Chen,5432\n', 'host',
         [{'host': 'web1', 'owner': 'Ann'}, {'host': 'web2', 'port': 80}, {'host': 'db1', 'port': 5433}]),
        ('host\nweb1,Ann\nweb2,Bob,80\n', 'host', [{'host': 'web1', 'cpu': 3}, {'host': 'web2', 'cpu': 4}]),
        ('host,owner\nweb1,Ann\n\nweb2,Bob\n', 'host', [{'host': 'web1', 'cpu': 3}, {'host': 'web2', 'cpu': 4}]),
        ('host,owner\nweb1,Ann\nweb2,Bob\n\n\n', 'owner', [{'owner': 'Bob', 'host': 'web3'}, {'owner': 'Ann', 'mail': 'ann@example.com'}]),
        ('host,note,note\nweb1,old,\nweb2,,new\n', 'host', [{'host': 'web1', 'note': 'x'}, {'host': 'web2', 'note': 'y'}]),
        ('host,host,owner\nweb1,db1,Ann\ndb1,web1,\n', 'host', [{'host': 'db1', 'owner': 'Bob'}]),
        ('owner,host\nAnn,\n,web1\n,\n', 'host', [{'host': '', 'owner': 'Bob'}, {'host': 'web1', 'owner': 'Chen'}, {'host': None}]),
        ('host,owner', 'host', [{'host': 'web1'}]),
        ('host,owner\r\nweb1,Ann\r\n"web2","Bob, Jr."\r\n', 'host', [{'host': 'web2', 'cpu': 1}, {'host': 'web1', 'cpu': 2}]),
        ('host,owner\n"web1",  Ann\n web2,"""Bob"""\n', 'host', [{'host': 'web1', 'owner': 'Ann'}, {'host': 'web2', 'owner': 'Bob'}]),
    ]:
        add('jagged', key, text, data)

    # options: padding and delimiter
    for opts, delimiter in [
        (('-p', '0'), ','), (('-p', '1'), ','), (('-p', '5'), ','), (('-d', ';'), ';'), (('-d', '\t'), '\t'), (('-d', '|'), '|'),
        (('-p', '0', '-d', ';'), ';'), (('-d', ':', '-p', '3'), ':'), (('-d', ';'), ','),
    ]:
        if opts == ('-d', ';') and delimiter == ',':     # the whole line is one cell
            add('options', 'host,owner', plain, [{'host,owner': 'web1,Ann', 'cpu': 4}], *opts)
        else:
            mixed('options', *opts, empty=0.3, clash=0.2, strays=rng.randrange(0, 2), new=2, delimiter=delimiter)

    # forms: JSON Lines, one object, an empty array, indented JSON
    two = [record('web1', 'status', 'cpu'), record('db1', 'cpu', 'load')]
    add('forms', 'host', plain, json_lines(two))
    add('forms', 'host', plain, '\n' + json_lines(two[:1]) + '\n  \n' + json_lines([record('vpn', 'tags')]))
    add('forms', 'host', plain, json.dumps(two[1]))
    add('forms', 'host', plain, json.dumps(two[0], indent=4) + '\n')
    add('forms', 'host', plain, json.dumps(two + [record('web2', 'load')], indent=2))
    add('forms', 'host', plain, '[]')
    add('forms', 'host', [['host', 'owner']], ' [ ]\n')
    add('forms', 'host', plain, '{"host": "\\u0077eb1", "owner": "\\u00c9mile"}\n{"host": "web2", "owner": null}\n')
    add('forms', 'host', plain, '{}')

    # bad: exit code 1, nothing printed
    good = json.dumps(two)
    add('bad', 'name', plain, good)
    add('bad', 'host', '', good)
    add('bad', 'host', plain, None)
    add('bad', 'host', plain, ' \n\n')
    add('bad', 'host', plain, '[{"host": "web1"},')
    add('bad', 'host', plain, '{"host": "web1"}\nhost=web2\n')
    add('bad', 'host', plain, '["web1", "db1"]')
    add('bad', 'host', plain, '[{"host": "web1"}, null]')
    out.append({'kind': 'bad', 'args': ['host', 'lost.csv'], 'stdin': good, 'files': {'hosts.csv': csv_text(plain)}})
    return out
