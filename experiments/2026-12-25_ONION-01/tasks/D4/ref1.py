"""prfiles: reference solution of task D4 (jtbl x ydiff)."""
import argparse
import io
import json
import subprocess
import sys

import ydiff
from jtbl.cli import check_data, get_json


def read_records(data):
    """The records as `jtbl` loads them, or None if the input is not usable."""
    ok, records = get_json(data, columns=80)
    if ok:
        ok, _ = check_data(records, columns=80)
    if not ok or not all(isinstance(r, dict) and isinstance(r.get('filename'), str) for r in records):
        return None
    return records


def names(record):
    new, old = record['filename'], record.get('previous_filename')
    return (new if old is None else old), new


def file_diff(record):
    """The patch with the two lines that the API leaves out."""
    old, new = names(record)
    first = '/dev/null' if record.get('status') == 'added' else f'a/{old}'
    second = '/dev/null' if record.get('status') == 'removed' else f'b/{new}'
    patch = record['patch']
    return f'--- {first}\n+++ {second}\n{patch}' + ('' if patch.endswith('\n') else '\n')


def count_rows(diff):
    """Rows of the side-by-side view: only right, only left, both sides but different."""
    added = removed = edited = 0
    for part in ydiff.DiffParser(io.BytesIO(diff.encode())).parse():
        for hunk in part._hunks:
            for old, new, changed in hunk.mdiff():
                if not changed:
                    continue
                if not old[0]:
                    added += 1
                elif not new[0]:
                    removed += 1
                else:
                    edited += 1
    return added, removed, edited


def output_of(command, text):
    return subprocess.run(command, input=text.encode(), stdout=subprocess.PIPE).stdout


def main():
    parser = argparse.ArgumentParser(prog='prfiles')
    parser.add_argument('--max', type=int, default=200)
    parser.add_argument('--cols', type=int)
    parser.add_argument('-t', action='store_true')
    parser.add_argument('-u', action='store_true')
    parser.add_argument('-w', type=int)
    args = parser.parse_args()

    records = read_records(sys.stdin.read())
    if records is None:
        print('prfiles: standard input is not a list of changed files', file=sys.stderr)
        return 1

    rows, shown = [], []
    for record in records:
        old, new = names(record)
        added = removed = edited = None
        state = 'none'
        if record.get('patch'):
            diff = file_diff(record)
            added, removed, edited = count_rows(diff)
            state = 'long' if added + removed + edited > args.max else 'shown'
            if state == 'shown':
                shown.append(diff)
        rows.append({
            'file': new if old == new else f'{old} -> {new}', 'status': record.get('status'),
            'added': added, 'removed': removed, 'edited': edited, 'diff': state,
        })

    cols = [] if args.cols is None else [f'--cols={args.cols}']
    out = output_of(['jtbl', *cols, *['-t'] * args.t], json.dumps(rows))
    if shown:
        width = [] if args.w is None else ['-w', str(args.w)]
        out += b'\n' + output_of(['ydiff', '-c', 'always', '-p', 'cat', *['-u'] * args.u, *width], ''.join(shown))
    sys.stdout.buffer.write(out)
    return 0 if all(row['diff'] == 'shown' for row in rows) else 3


if __name__ == '__main__':
    sys.exit(main())
