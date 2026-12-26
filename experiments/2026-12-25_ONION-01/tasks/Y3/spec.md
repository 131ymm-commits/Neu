# yaml-kinds — validate a stream of YAML documents that name their own kind

    yaml-kinds SCHEMA KEY [DEFAULT] < STREAM

Checks a file like the ones `kubectl apply` gets: several YAML documents, each of its own kind (`kind: Service`, `kind: Deployment`). One schema file describes all kinds.

## Input

SCHEMA is the path of a `yamale` schema file. Its first document is the common part: what every document of STREAM contains. The later documents define includes, as usual in `yamale`. An include also describes the kind that has its name: what documents of that kind contain besides the common part.

STREAM comes on standard input: any number of YAML documents without custom tags, read as `yamale` reads a data file. (An empty STREAM has no documents.)

## Kind of a document

It is the text that `shyaml get-value KEY [DEFAULT]` prints when this document alone is its input. So `kind: yes` gives `True`, and an empty value gives `None`. The document has no kind if `shyaml` reports an error for it. DEFAULT helps only where it helps `shyaml`: a missing entry or an index out of range, not a KEY that goes into a scalar.

## Check

1. A document without a kind fails.
2. A document whose kind is not the name of an include fails.
3. Any other document is validated by `yamale` in strict mode against the common part merged with the include of its kind.
4. Merging two mappings: an entry that only one of them has is kept; an entry that is a mapping in both is merged by this same rule; otherwise the entry of the include replaces the common one.
5. `include('X')` in SCHEMA always means the include X as it is written there, never merged with the common part.

## Output

One line for every document, N counts them from 1:

    N KIND: ok
    N KIND: E errors
    N KIND: unknown kind
    N -: no kind

E is the number of errors (also `1 errors`). Under such a line stand the E errors, each on its own line after a tab, worded exactly as `yamale` prints them for this document, and sorted by code points (`yamale` itself has no stable order).

The last line is `D documents, F failed`; every document whose line does not end in `ok` has failed.

Example: with KEY `kind` and the SCHEMA

    kind: str()
    meta: {name: str()}
    ---
    Job:
      meta: {tries: int(max=5)}

the STREAM

    kind: Job
    meta: {name: a, tries: 9, x: 1}
    ---
    {kind: Pod}
    ---
    meta: {}

gives

    1 Job: 2 errors
    	meta.tries: 9 is greater than 5
    	meta.x: Unexpected element
    2 Pod: unknown kind
    3 -: no kind
    3 documents, 3 failed

## Exit code

0 if nothing failed, 1 if something failed. 2 if SCHEMA is not a valid `yamale` schema file (also when it is missing or empty) or STREAM is not valid YAML; then standard output is empty. Standard error is not checked.

## Limits of the input

The value found by KEY is a scalar without line breaks and not a date. Names of includes are strings. The common part and every include whose name occurs as a kind are mappings.
