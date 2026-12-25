"""csvrst: reference solution of task D3 (csvtomd x rst-lint)."""
import argparse
import sys

from csvtomd import check_negative, csv_to_table, md_table, normalize_cols
from docutils.parsers.rst import roles
from restructuredtext_lint import lint
from restructuredtext_lint.cli import LEVEL_MAP


def problems(text, path, level):
    """What `rst-lint --level LEVEL PATH` reports for a file with this text."""
    roles._roles.clear()          # docutils keeps roles defined by an earlier text of the same process
    return [problem for problem in lint(text, path) if problem.level >= level]


def one_line(text):
    return text.replace('\n', '<br>')


def main():
    parser = argparse.ArgumentParser(prog='csvrst')
    parser.add_argument('--level', choices=list(LEVEL_MAP), default='warning')
    parser.add_argument('-p', type=check_negative, default=2)
    parser.add_argument('-d', default=',')
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()

    tables = []
    for name in args.files:
        try:
            with open(name, 'r') as f:
                tables.append(normalize_cols(csv_to_table(f, args.d)))
        except (OSError, ValueError) as error:
            print(f'csvrst: {name}: {error}', file=sys.stderr)
            return 1

    out, number = [], 0
    for name, table in zip(args.files, tables):
        notes = []
        for r, row in enumerate(table, 1):
            for c, cell in enumerate(row, 1):
                shown = one_line(cell.replace('|', '\\|'))
                for problem in problems(cell, f'{name}[{r},{c}]', LEVEL_MAP[args.level]):
                    number += 1
                    shown += f'[^{number}]'
                    line = f'{problem.type} {problem.source}:{problem.line} {one_line(problem.message)}'
                    notes.append(f'[^{number}]: {line}')
                row[c - 1] = shown
        if out:
            out.append('')
        if len(tables) > 1:
            out += [name, '']
        out.append(md_table(table, padding=args.p))
        if notes:
            out += ['', *notes]
    print('\n'.join(out))
    return 2 if number else 0


if __name__ == '__main__':
    sys.exit(main())
