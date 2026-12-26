# recast — give a config made of strings its types back

    recast SCHEMA FORMAT INPUT

Web forms, spreadsheets and environment variables turn every value into a string: `"8080"`, `"true"`, `"[a, b]"`. This command uses a `yamale` schema to restore the values that were meant, and writes the result as a new config file. Strings that only look like other values (`"01234"`, `"1.10"`) survive if the schema wants strings there.

## Input

SCHEMA is the path of a `yamale` schema file. INPUT is the path of a config file, read as `remarshal` reads it (the extension gives the format). FORMAT is `toml`, `json` or `yaml`.

## Rules

1. Only values that are strings can change. Keys of mappings and values of other types never do.
2. A string that `yamale` accepts at its place stays as it is.
3. Any other string is read again: its text is taken as a whole YAML file and read as `remarshal` reads it. If that works and `yamale` accepts the resulting value at the same place, this value replaces the string. So `"8080"` becomes 8080 under `int()`, `"[a, b]"` becomes a list under `list(str())`, and `""` becomes null under `int(required=False)`.
4. Otherwise the string stays.
5. A value put in by rule 3 is final: strings inside it are not looked at.
6. Strings at places that the schema does not describe stay: entries and items unknown to it, everything inside an `any()`, `list()` or `map()` without validators, everything below a list or mapping that stands where the schema wants something else.

`yamale` accepts a value at a place if it reports, in strict mode (unless an include sets its own `strict`), no error for this value there. Every place is judged alone, so a limit on the length of a list does not matter for its items. If the schema offers several validators for one place (`any(int(), bool())`, `list(int(), bool())`), one that accepts is enough.

## Output

The new data is validated by `yamale` in strict mode as a whole.

- No errors: the new data is printed exactly as `remarshal -k -t FORMAT` prints it. Exit code 0.
- Errors: only they are printed, worded exactly as `yamale` prints them, but without the tab, each on its own line, sorted by code points. Exit code 1.

Exit code 2 and an empty standard output, if SCHEMA is not a valid `yamale` schema file, if `remarshal` cannot read INPUT (in both cases also when the file is missing), or if the data has no errors, but `remarshal` cannot write it as FORMAT. Standard error is not checked.

Example: with the SCHEMA

    port: int()
    zip: str()
    ids: list(int(), max=3)

`recast schema.yaml yaml input.json` for `{"zip": "01234", "ids": ["7", "0x10"], "port": "80"}` prints

    zip: '01234'
    ids:
    - 7
    - 16
    port: 80

and for `{"zip": "01234", "ids": "[1, 2, 3, 4]", "port": "80"}`, where the list is too long, it prints

    ids: '[1, 2, 3, 4]' is not a list.

## Limits of the input

SCHEMA has no `subset` and `ip`, and defines all its includes. Where it offers several validators for one place, they describe scalars. INPUT has no custom tags and no aliases.
