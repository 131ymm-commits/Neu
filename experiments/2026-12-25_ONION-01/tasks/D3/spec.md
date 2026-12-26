# csvrst: lint the reStructuredText inside CSV cells

    csvrst [--level LEVEL] [-p N] [-d DELIM] FILE.csv [FILE.csv ...]

Docs often keep tables in CSV files whose cells hold reStructuredText (Sphinx `csv-table`). When a cell is broken, the build names the directive, not the cell. `csvrst` prints the tables with footnote marks in the broken cells and the problems as Markdown footnotes below.

## Input

Files are read as `csvtomd FILE.csv ...` reads them; `-p` and `-d` are the options of `csvtomd`, with its defaults. Short rows, the header too, are filled up with empty cells; a blank line is a row of empty cells. Cells can contain line breaks.

## Rules

1. The text of every cell, header cells included, is linted on its own: as if a file had exactly this text and `rst-lint --level LEVEL` ran on this file alone. LEVEL has the values and the default of `rst-lint`. What one cell defines (a target, a role) is unknown in all other cells.
2. The path of that file is `FILE.csv[ROW,COLUMN]`: the file name as given, then the number of the row and of the column in the table, both from 1. The header is row 1. A row counts once, however many lines it takes in the CSV file.
3. Every problem that `rst-lint` reports gets a number N. The numbers start at 1 and run on through all files: files in the given order, rows from top to bottom, cells from left to right, the problems of one cell in the order in which `rst-lint` prints them.
4. In the printed tables a cell shows its text with every `|` written as `\|` and every line break as `<br>`, directly followed by `[^N]` for each of its problems, in order.
5. Every file is printed as a table exactly as `csvtomd` prints a CSV file with these cell texts; the marks count for the column widths. With several files, `csvtomd` also prints file names and empty lines; so does `csvrst`.
6. If a file has problems, its table is followed by an empty line and by one line for each problem of this file, in the order of the numbers: `[^N]: ` and then exactly the line that `rst-lint` prints for the problem, `TYPE PATH:LINE MESSAGE`, but with every line break inside the message written as `<br>`. With several files, the empty line before the name of the next file comes after these lines.

For a file `t.csv` with the two lines `name,text` and `a,*oops` the output is:

    name  |  text
    ------|-----------
    a     |  *oops[^1]

    [^1]: WARNING t.csv[2,2]:1 Inline emphasis start-string without end-string.

## Exit code

- 2: there is at least one problem.
- 0: there are no problems.
- 1, and nothing is printed: a file is missing or empty.

Standard error is not checked.
