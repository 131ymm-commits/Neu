# Label functions by the job they do

You get a listing of functions taken from small Python command-line programs. An entry looks like this:

    === F001 | file | name | N lines
    text of the function

Give every function ONE code: its main job, the thing without which the function would not exist.

## Codes
- `args` — command line: options, help and usage text, checks of option combinations
- `read` — open a file or standard input and get its bytes or text; input encoding
- `write` — write the finished result to a file or standard output; final newline, flushing, output encoding
- `fail` — report an error to the user, exception classes, exit codes, the top-level wrapper that starts a command and catches its errors
- `yaml-in` — turn YAML text into data: loader, constructors, merge keys, duplicate keys, tags while reading, several documents
- `yaml-out` — turn data into YAML text: dumper, representers, string styles, indentation, tags while writing
- `json-in` — turn JSON text into data
- `json-out` — turn data into JSON text, including dates and unusual keys
- `toml` — read or write TOML
- `cbor-msgpack` — read or write CBOR or MessagePack
- `python-out` — write data as a Python literal
- `csv` — read or write CSV
- `detect` — find out the data format from a file name, an option or the content; tables of known formats
- `convert` — drive the whole run of a converter: read, transform and write in this order
- `walk` — go through a data tree and do something generic to every node or key
- `kind` — tell what kind of value something is: string, list, mapping, date, number; names of types
- `path` — find a part of the data by a path or a key
- `count-limit` — count values and stop above a limit
- `starlark` — run Starlark code given by the user
- `cfn` — CloudFormation functions: short and long form, Join to Sub, special resource properties
- `schema` — parse a validation schema and its expressions, includes
- `check` — validators and constraints that test data values; messages of failed checks
- `files` — find files in folders, find a schema file in parent folders, exclude by pattern, run checks in parallel
- `table` — lay out rows and columns as a text table: column widths, padding, header line, Markdown or HTML
- `fit` — fit text to the width of the screen: find the terminal width, wrap, cut, count visible width
- `colour` — colours, themes, escape codes
- `pager` — send output to a pager program
- `diff-in` — parse a diff stream into files, hunks and lines
- `diff-show` — pair and mark changed lines, side-by-side or unified view of a diff
- `vcs` — detect revision control and run it
- `rst` — check reStructuredText with docutils
- `other: two or three words` — only when no code above fits

## How to choose
- Judge by what the function does, not by the name of its file or class.
- A thin wrapper gets the job of the thing it wraps.
- When a function does several jobs, take the one that fills most of its lines.
- A function that builds or reads command-line options is `args`, even when the options talk about formats.
- A function whose whole point is the order of steps (read, transform, write) is `convert`.
- Do not count, compare or judge anything else. Only label.

## Output
One JSON object with every F-number of the listing: `{"F001": "yaml-in", "F002": "other: random numbers", ...}`

Work only with the files named in your task: do not open other files of the repository and do not search the web. Read the listing completely, in parts if it is long. Label by reading, not by a script that matches words. When the file is written, run the checker named in your task and fix what it reports.
