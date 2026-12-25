# csvtdiff: what changed between two CSV files, as readable tables

    csvtdiff [-u] [-w N] [-p N] [-d DELIM] [-k COLUMN] OLD.csv NEW.csv

A raw diff of CSV is hard to read, and in a diff of two Markdown tables every line changes as soon as one cell gets wider. `csvtdiff` lays out both files as tables of one shape and shows only the rows that really changed.

## Input

Both files are read as `csvtomd FILE.csv` reads them; `-p` and `-d` are the options of `csvtomd`, with its defaults. The first row is the header. Short rows are filled up with empty cells; a blank line is a row of empty cells. No row is longer than the header, the column names in one header are all different, and cells contain no line breaks.

## Rules

1. Both tables get the same columns: the columns of NEW in the order of NEW, then the columns that only OLD has, in the order of OLD. A file that lacks a column gets empty cells there, in the header row too.
2. With `-k COLUMN` the rows below the header are sorted in both tables by the text of their cell in this column, in the order in which Python sorts strings (`10` before `9`, `B` before `a`); rows with equal texts keep their order. Without `-k` all rows keep their order.
3. Both tables are laid out as `csvtomd` prints them (header line, divider line, one line per row, no spaces at the ends of lines), but with common widths: a column is as wide as its widest cell in the two tables together, headers included. So both tables have the same divider line.
4. The lines of the two tables are compared as Python's `difflib.unified_diff` compares them, with 3 lines of context. The diff begins with `--- OLD.csv` and `+++ NEW.csv`: the file names as given, nothing after them.
5. Far from the top the reader does not see the column names. So every `@@ -A,B +C,D @@` line whose A is not 1 is followed, on the same line, by a space and the header line of the NEW table. The other `@@` lines have nothing after the second `@@`.
6. This diff is printed exactly as `ydiff -c always -p cat` prints it when it reads it from standard input. `-u` and `-w N` are passed on to `ydiff`. Without `-w` the width given to `ydiff` is the number of characters in the longest line of the two tables.

## Exit code

- 0, and nothing is printed: both tables have the same lines.
- 1: there are differences.
- 2, and nothing is printed: a file is missing or empty, or COLUMN is missing from at least one of the two headers.

Standard error is not checked.
