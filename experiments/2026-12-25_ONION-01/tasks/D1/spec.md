# mdjoin: live JSON data next to a hand-kept CSV list

    mdjoin [-p N] [-d DELIM] KEY LIST.csv < DATA.json

A team keeps a list (hosts, services, owners) in a CSV file; the current facts come from an API as JSON. `mdjoin` prints the list as a Markdown table with the facts in extra columns, then the records that the list does not know.

## Input

- LIST.csv is read as `csvtomd LIST.csv` reads it; `-p` and `-d` are the options of `csvtomd`, with its defaults. The first row is the header, all rows after it are *list rows*. Short rows, the header too, are filled up with empty cells; a blank line is a row of empty cells.
- Standard input is read as `jtbl` reads it: a JSON array, one object, or JSON Lines.
- The *text* of a JSON value is what `jtbl --csv` writes for it before CSV quoting, that is Python's `str()` of the loaded value: `true` gives `True`, `1.50` gives `1.5`, `{"a": [1, "b"]}` gives `{'a': [1, 'b']}`. `null` and a missing field give the empty text.
- Cells and values contain no line breaks.

## Rules

1. A record *belongs* to every list row whose KEY cell equals the text of the record's field KEY. A record whose KEY text is empty belongs to no row.
2. The columns are the columns of the list, then every other field of the records that belong to a row, in order of first appearance in these records.
3. The list rows keep their order. A row is printed once for each record that belongs to it, in input order. A row without records is printed once, with empty cells in the new columns.
4. A field other than KEY that has the name of a list column gets no new column. Its text goes to the list column: an empty cell takes the text; a non-empty cell with a different non-empty text becomes `CELL (TEXT)`; otherwise the cell stays as it is.
5. If a name occurs twice in the header, KEY and rule 4 mean the first column with this name; the second one is printed unchanged.
6. The table is printed exactly as `csvtomd` prints a CSV file with these cells.
7. If some records belong to no row, there follow: an empty line, the line `Not in LIST.csv:` with the file name as given, an empty line, and these records in input order, all their fields, exactly as `jtbl --markdown` prints them.

## Exit code

- 0: every record belongs to a row, every list row has a record, and no cell became `CELL (TEXT)`.
- 3: the output is complete, but one of these three does not hold.
- 1, and nothing is printed: LIST.csv is missing or empty, KEY is not in the header, `jtbl` rejects standard input (nothing or only blanks, neither JSON nor JSON Lines), or a record is not an object.

`[]` is valid: there are no records. Standard error is not checked.
