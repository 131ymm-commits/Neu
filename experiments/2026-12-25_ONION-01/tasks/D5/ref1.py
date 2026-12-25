"""rstbase: reference solution of task D5 (jtbl x rst-lint)."""
import argparse
import json
import os
import subprocess
import sys

from jtbl.cli import check_data, get_json

LEVELS = ['debug', 'info', 'warning', 'error', 'severe']      # the numbers of rst-lint are 0 to 4


def read_baseline(name):
    """The records as `jtbl` loads them, or None if they are not usable."""
    try:
        with open(name, encoding='utf-8') as f:
            ok, records = get_json(f.read(), columns=80)
    except (OSError, ValueError):
        return None
    if ok:
        ok, _ = check_data(records, columns=80)
    if not ok or not all(isinstance(record, dict) for record in records):
        return None
    return records


def match(problems, records):
    """For every problem whether it is known; the records that nothing used."""
    unused = list(records)
    known = [False] * len(problems)

    def take(i, record):
        known[i] = True
        del unused[next(k for k, other in enumerate(unused) if other is record)]

    def fitting(problem):
        return [r for r in unused if all(r[f] == problem[f] for f in ('source', 'type', 'message'))]

    for i, problem in enumerate(problems):
        same = [r for r in fitting(problem) if r['line'] == problem['line']]
        if same:
            take(i, same[0])
    for i, problem in enumerate(problems):
        near = [] if known[i] else fitting(problem)
        if near:                                              # min() returns the first of equally near ones
            take(i, min(near, key=lambda r: abs((r['line'] or 0) - (problem['line'] or 0))))
    return known, unused


def main():
    parser = argparse.ArgumentParser(prog='rstbase')
    parser.add_argument('--level', choices=LEVELS, default='warning')
    parser.add_argument('--cols', type=int)
    parser.add_argument('-t', action='store_true')
    parser.add_argument('baseline')
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()

    records = read_baseline(args.baseline)
    if records is None or not all(os.path.isfile(name) for name in args.files):
        print('rstbase: cannot read the baseline or a file', file=sys.stderr)
        return 1
    lint = subprocess.run(['rst-lint', '--format', 'json', '--level', args.level, *args.files], stdout=subprocess.PIPE)
    problems = json.loads(lint.stdout)

    counting = [r for r in records if r['source'] in args.files and r['level'] >= LEVELS.index(args.level)]
    known, fixed = match(problems, counting)
    new = [problem for problem, is_known in zip(problems, known) if not is_known]

    out = ''.join('{type} {source}:{line} {message}\n'.format(**problem) for problem in new)
    if fixed:
        rows = [{field: record[field] for field in ('source', 'line', 'type', 'message')} for record in fixed]
        cols = [] if args.cols is None else [f'--cols={args.cols}']
        table = subprocess.run(['jtbl', *cols, *['-t'] * args.t], input=json.dumps(rows).encode(), stdout=subprocess.PIPE)
        out += 'Fixed:\n' + table.stdout.decode()
    out += f'{len(new)} new, {sum(known)} known, {len(fixed)} fixed\n'
    sys.stdout.buffer.write(out.encode())
    return 2 if new else 0


if __name__ == '__main__':
    sys.exit(main())
