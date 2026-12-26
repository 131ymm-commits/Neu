"""csvtdiff: reference solution of task D2 (csvtomd x ydiff)."""
import argparse
import difflib
import re
import subprocess
import sys

from csvtomd import check_negative, csv_to_table, md_table, normalize_cols


def read(name, delimiter):
    """All rows of the CSV file, filled up to the same length."""
    with open(name, 'r') as f:
        return normalize_cols(csv_to_table(f, delimiter))


def arrange(table, columns, key):
    """The table with these columns, rows sorted by the column `key`."""
    header, body = table[0], table[1:]
    if key is not None:
        body = sorted(body, key=lambda row: row[header.index(key)])
    places = [header.index(name) if name in header else None for name in columns]
    return [['' if i is None else row[i] for i in places] for row in [header, *body]]


def layout(old, new, padding):
    """Lines of both tables with common column widths."""
    lines = md_table(old + new, padding=padding).split('\n')
    divider, second = lines[1], len(old) + 1          # the header of NEW is a row in the middle
    return lines[:second], [lines[second], divider, *lines[second + 1:]]


def compare(old, new, old_name, new_name):
    """The unified diff as text; hunks far from the top repeat the header line."""
    diff = []
    for line in difflib.unified_diff(old, new, old_name, new_name, lineterm=''):
        hunk = re.match(r'@@ -(\d+)', line)
        if hunk and hunk[1] != '1':
            line += ' ' + new[0]
        diff.append(line + '\n')
    return ''.join(diff)


def main():
    parser = argparse.ArgumentParser(prog='csvtdiff')
    parser.add_argument('-u', action='store_true')
    parser.add_argument('-w', type=int)
    parser.add_argument('-p', type=check_negative, default=2)
    parser.add_argument('-d', default=',')
    parser.add_argument('-k')
    parser.add_argument('old')
    parser.add_argument('new')
    args = parser.parse_args()

    try:
        old, new = read(args.old, args.d), read(args.new, args.d)
    except (OSError, ValueError) as error:
        print(f'csvtdiff: {error}', file=sys.stderr)
        return 2
    if args.k is not None and not (args.k in old[0] and args.k in new[0]):
        print(f'csvtdiff: no column {args.k}', file=sys.stderr)
        return 2

    columns = new[0] + [name for name in old[0] if name not in new[0]]
    old, new = arrange(old, columns, args.k), arrange(new, columns, args.k)
    old, new = layout(old, new, args.p)
    diff = compare(old, new, args.old, args.new)
    if not diff:
        return 0
    width = max(map(len, old + new)) if args.w is None else args.w
    command = ['ydiff', '-c', 'always', '-p', 'cat', '-w', str(width)] + ['-u'] * args.u
    sys.stdout.buffer.write(subprocess.run(command, input=diff.encode(), stdout=subprocess.PIPE).stdout)
    return 1


if __name__ == '__main__':
    sys.exit(main())
