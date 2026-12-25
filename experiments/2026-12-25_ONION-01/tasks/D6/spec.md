# rstpatch: what did this patch break?

    git diff | rstpatch [--level LEVEL] [-u] [-w N]

A patch can break a document far from the changed lines: it deletes a link target, and an untouched paragraph now has a dead reference. `rstpatch` lints every patched `.rst` file as it was before the patch and as it is now, and shows the new problems below the diff of their file.

## Input

- Standard input is a patch as `git diff` writes it, with any number of context lines; paths are ASCII and have no spaces. It is split into files and hunks as `ydiff` does it (so the lines of a pure rename or mode change go with the next file).
- In the current directory the patch is already applied.

## Rules

1. The *path* of a file is its `+++` line without `+++ ` and without the `b/` that follows. A file is *checked* if this path ends in `.rst`. All other files are skipped, deleted ones (`+++ /dev/null`) too.
2. The *present text* is the content of the file at this path. The *old text* is the present text with the patch taken back: in all hunks of this file the lines marked `+` are taken out and the lines marked `-` are put back in their places. For an added file it is empty.
3. Both texts are linted, each on its own, as if `rst-lint --level LEVEL PATH` ran alone on a file with this text. LEVEL has the values and the default of `rst-lint`.
4. Every present line that is not marked `+` *corresponds* to one line of the old text: the same line before the patch, often with another number. A line marked `+` corresponds to no line. A problem without a line number, or with a number after the last line, is at the *end* of its text; the ends of both texts correspond.
5. A present problem is *old* if the old text has a problem with the same type and message at the corresponding line or end. One problem of the old text makes at most one present problem old. All other present problems are *new*; so every problem at a line marked `+` is new.
6. For every checked file with new problems, in the order of the patch, these three parts are printed:
   - what `ydiff -c always -p cat` (with `-u` and `-w N`, if they are given) prints for this file, with its header lines, but without the separator line that `ydiff` puts between two files;
   - the new problems, exactly as `rst-lint` prints them, in its order;
   - an empty line.
7. The last line is always `N new, M old` with the numbers of new and old problems of all checked files together, like `1 new, 3 old`. Files with old problems only are counted but not shown. Problems that only the old text has are neither shown nor counted.

## Exit code

- 2: there is at least one new problem.
- 0: there are no new problems. Empty standard input gives `0 new, 0 old`.
- 1, and nothing is printed: a checked file does not exist. (A skipped file may be missing.)

Standard error is not checked.
