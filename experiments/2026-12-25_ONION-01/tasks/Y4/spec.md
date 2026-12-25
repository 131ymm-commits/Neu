# cfn-params — turn a values file into the checked parameter list of a CloudFormation stack

    cfn-params TEMPLATE VALUES

`aws cloudformation deploy` wants parameters as a JSON list in which every value is a string. People keep values in TOML, YAML or JSON. This command makes the list and checks it against the template before anything is deployed.

## Input

TEMPLATE is a path, read as `cfn-flip TEMPLATE` reads it. Only its `Parameters` matter: a mapping from names to definitions. A definition is a mapping with a string `Type`; it may have `Default` and `AllowedValues` (a list of scalars without null). If `Parameters` is absent, there are none.

VALUES is a path, read as `remarshal` reads it; its extension gives the format. It is a mapping from names (strings) to values, without custom tags. A YAML file that is empty or has only comments is an empty mapping.

## Text of a value

- A string is its own text.
- The text of a boolean, number, date or time is what `remarshal -k -t json` prints for it, without quotes (`true`, `1.5`, `2026-05-01`).
- The text of a list is the texts of its items joined by `,`. This holds only for a parameter of a *list type* (`Type` is `CommaDelimitedList` or starts with `List<`) and only if no item is a list, a mapping or null.
- Every other list, and every mapping, has no text.

`null` is not turned into text. It means: keep the value that the stack has now.

## Problems

A name has at most one problem, the first of these that applies:

1. `unknown`: the name is in VALUES, but not in `Parameters`;
2. `missing`: the parameter is not in VALUES, and its definition has no entry `Default`;
3. `bad value`: the value has no text;
4. `not a number`: `Type` is `Number` or `List<Number>`, and the text is not a number in JSON syntax;
5. `not allowed`: there are `AllowedValues`, and the text differs from the text of each of them.

For a list type, 4 and 5 look at every piece of the text between commas (spaces count) instead of the whole text; an empty text has no pieces. A null value can only be `unknown`.

## Output

If there are problems, print only them, a line `NAME: problem` each: first the parameters in the order of TEMPLATE, then the unknown names in the order of VALUES. The exit code is 1.

Otherwise print a JSON list exactly as `remarshal -t json --indent 2` prints it. It has one entry for every parameter that is in VALUES, in the order of TEMPLATE; the entry is

    {"ParameterKey": NAME, "ParameterValue": TEXT}

or, for null,

    {"ParameterKey": NAME, "UsePreviousValue": true}

The exit code is 0.

If one of the programs cannot read its file (missing, broken or, for VALUES, with an unknown extension), or if TEMPLATE or VALUES is not a mapping, print nothing and exit with 2. Standard error is not checked.
