# prfiles: read a pull request from the GitHub API's JSON

    gh api repos/O/R/pulls/7/files | prfiles [--max N] [--cols=N] [-t] [-u] [-w N]

The API returns one record per changed file. Its `patch` has hunks but no file names, so no diff viewer accepts it. `prfiles` prints an overview table and then the coloured diffs.

## Input

Standard input is read as `jtbl` reads it: a JSON array, one object, or JSON Lines. A record has `filename` and `status` (strings), sometimes `previous_filename`, sometimes `patch`; all other fields are ignored. A `patch` is the text of one or more complete hunks, each beginning with its `@@` line; the line break at its end may be missing.

## Rules

1. NEW is `filename`. OLD is `previous_filename` if the record has it and it is not `null`, else `filename`.
2. The *diff* of a record is the line `--- a/OLD`, the line `+++ b/NEW` and the patch, with a line break added at the end if it is missing. If the status is `added`, the first line is `--- /dev/null`; if it is `removed`, the second line is `+++ /dev/null`. A record whose `patch` is missing, `null` or empty has no diff.
3. Lines are counted in the rows in which `ydiff` shows this diff side by side. A row with a line number only on the right is *added*, a row with a line number only on the left is *removed*, a row with both numbers whose lines differ is *edited*. A long line that `ydiff` wraps is still one row, and `-u` and `-w` do not change the counts.
4. The overview is exactly what `jtbl` prints (with `--cols=N` and `-t`, if they are given) for a JSON array with one object for each record, in input order. The fields of this object, in this order:
   - `file`: `OLD -> NEW` if the two names differ, else NEW;
   - `status`: as in the record;
   - `added`, `removed`, `edited`: the three counts as numbers, or `null` if there is no diff;
   - `diff`: `none` if there is no diff; `long` if the sum of the three counts is greater than the N of `--max` (default 200); else `shown`.
5. If at least one record is `shown`, there follow an empty line and all `shown` diffs in input order, exactly as one single run of `ydiff -c always -p cat` (with `-u` and `-w N`, if they are given) prints them from standard input. Diffs that are `long` are left out.

## Exit code

- 0: all records are `shown`, or there are no records (`[]`; the output is then what `jtbl` prints for `[]`).
- 3: at least one record is `none` or `long`; the output is complete.
- 1, and nothing is printed: `jtbl` rejects standard input (nothing or only blanks, neither JSON nor JSON Lines), a record is not an object, or a record has no `filename` or one that is not a string.

Standard error is not checked.
