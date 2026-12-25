"""rstpatch: reference solution of task D6 (ydiff x rst-lint)."""
import argparse
import sys
from collections import Counter

import ydiff
from docutils.parsers.rst import roles
from restructuredtext_lint import lint
from restructuredtext_lint.cli import LEVEL_MAP

ADDED = -1          # stands for the old number of a line that came with the patch


def problems(text, path, level):
    """What `rst-lint --level LEVEL PATH` reports for a file with this text."""
    roles._roles.clear()          # docutils keeps roles defined by an earlier text of the same process
    return [problem for problem in lint(text, path) if problem.level >= level]


def place(problem, lines):
    """The line number of a problem; the end of the text has the number after the last line."""
    end = len(lines) + 1
    return end if problem.line is None or problem.line > end else problem.line


def take_back(diff, present):
    """The old lines and, for every present line number and for the end, the old number or ADDED."""
    old, number = [], [0]                      # number[0] is not used

    def keep(stop):
        """The present lines before line `stop` are the same in the old text."""
        while len(number) < stop:
            old.append(present[len(number) - 1])
            number.append(len(old))

    for hunk in diff._hunks:
        start, length = hunk._new_addr
        keep(start if length else start + 1)   # "+5,0" means: nothing is left after line 5
        for mark, line in hunk._hunk_list:
            if mark != '+':
                old.append(line)
            if mark != '-':
                number.append(len(old) if mark == ' ' else ADDED)
    keep(len(present) + 1)
    number.append(len(old) + 1)                # the ends of both texts
    return old, number


def main():
    parser = argparse.ArgumentParser(prog='rstpatch')
    parser.add_argument('--level', choices=list(LEVEL_MAP), default='warning')
    parser.add_argument('-u', action='store_true')
    parser.add_argument('-w', type=int, default=0)
    args = parser.parse_args()

    level = LEVEL_MAP[args.level]
    marker = ydiff.DiffMarker(side_by_side=not args.u, width=args.w, tab_width=8, wrap=True, theme='default')
    out, new_count, old_count = [], 0, 0
    for diff in ydiff.DiffParser(sys.stdin.buffer).parse():
        path = diff._new_path[len('+++ '):].rstrip('\n').removeprefix('b/')
        if not path.endswith('.rst'):
            continue
        try:
            with open(path, encoding='utf-8') as f:
                present = f.readlines()
        except OSError as error:
            print(f'rstpatch: {error}', file=sys.stderr)
            return 1
        old, old_number = take_back(diff, present)
        before = Counter((p.type, p.message, place(p, old)) for p in problems(''.join(old), path, level))
        new = []
        for p in problems(''.join(present), path, level):
            key = p.type, p.message, old_number[place(p, present)]
            if before[key]:
                before[key] -= 1
                old_count += 1
            else:
                new.append(f'{p.type} {p.source}:{p.line} {p.message}\n')
        if new:
            out += [*marker.markup(diff), *new, '\n']
            new_count += len(new)
    out.append(f'{new_count} new, {old_count} old\n')
    sys.stdout.buffer.write(''.join(out).encode())
    return 2 if new_count else 0


if __name__ == '__main__':
    sys.exit(main())
