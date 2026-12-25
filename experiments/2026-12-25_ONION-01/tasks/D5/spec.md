# rstbase: fail only on new reStructuredText problems

    rstbase [--level LEVEL] [--cols=N] [-t] BASELINE.json FILE.rst [FILE.rst ...]

Old docs have many lint problems that nobody will fix today. Save them once with `rst-lint --format json FILE.rst ... > BASELINE.json`; from then on `rstbase` reports only the new problems and shows which old ones are gone, even if lines have moved.

## Input

- BASELINE.json is read as `jtbl` reads its standard input: a JSON array, one object, or JSON Lines. Every record has the six fields that `rst-lint --format json` writes (`line`, `source`, `level`, `type`, `message`, `full_message`), with values of the same kind; `line` may be `null`. `[]` is an empty baseline.
- Every FILE is a file, not a folder, and is given once.

## Rules

1. The *problems* are those that `rst-lint --level LEVEL FILE.rst ...`, run once for all files, reports, in its order. LEVEL has the values and the default of `rst-lint`.
2. A record *counts* if its `source` is one of the FILE arguments and its `level` is not below LEVEL (0 debug, 1 info, 2 warning, 3 error, 4 severe). Paths are compared as text: `./a.rst` is not `a.rst`. All other records are ignored: they are neither known nor fixed.
3. A record *fits* a problem if `source`, `type` and `message` are equal in both. Each record is used for one problem at most. Records are used in two passes over the problems, each in the order of rule 1:
   - first pass: a problem takes the first unused counting record, in baseline order, that fits and has the same `line`;
   - second pass: a problem that got no record takes the unused counting record that fits and whose `line` is nearest to its own; if two are equally near, the one that comes first in the baseline. Here a missing line number (`null`) counts as 0.
4. Problems with a record are *known* and are only counted. All others are *new*; so are all problems of a file without records. New problems are printed first, in the order of rule 1, exactly as `rst-lint` prints them.
5. Counting records that no problem took are *fixed*. If there are any, there follow the line `Fixed:` and a table, exactly what `jtbl` prints (with `--cols=N` and `-t`, if they are given) for a JSON array of these records, in baseline order, each with only the fields `source`, `line`, `type`, `message`, in this order.
6. The last line is always `N new, M known, K fixed` with the three numbers, for example `0 new, 12 known, 1 fixed`. There are no empty lines between the parts.

## Exit code

- 2: there is at least one new problem.
- 0: there are no new problems; known and fixed ones do not matter.
- 1, and nothing is printed: BASELINE.json is missing, `jtbl` rejects its content (nothing or only blanks, neither JSON nor JSON Lines), a record is not an object, or a FILE does not exist.

Standard error is not checked.
