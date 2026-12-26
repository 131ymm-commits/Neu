# cfn-uses — list every use of a logical name in a CloudFormation template

    cfn-uses NAME [KEY] < TEMPLATE

Run it before you rename or delete a parameter or a resource: it shows every place that still refers to NAME.

## Input

TEMPLATE comes on standard input, as JSON or YAML. All rules below speak about the structure that `cfn-flip -j < TEMPLATE` prints. There functions have long names: `!Ref X` is `{"Ref": "X"}`, `!GetAtt X.Arn` is `{"Fn::GetAtt": ["X", "Arn"]}`.

## What is a use

1. A mapping with the single entry `Ref`, whose value is NAME.
2. A mapping with the single entry `Fn::GetAtt`, whose value is a list with NAME as its first item, or a string that starts with `NAME.`.
3. A mapping with the single entry `Fn::Sub`, if its text contains `${NAME}` or `${NAME.`. The text is the value itself, or the first item when the value is a list. Exception: when the second item of that list is a mapping with a key NAME, NAME is a local variable there, and the `Fn::Sub` is not a use.
4. The `DependsOn` of a resource (exactly `Resources.<some name>.DependsOn`, nowhere else), if it is NAME or a list that contains NAME. This is one use, not one per item.

Names are compared exactly: `BucketPolicy` is not a use of `Bucket`. The whole template is searched, also the arguments of functions, including those of an `Fn::Sub` that is not a use itself.

## KEY

KEY is a `shyaml` key into the same structure, as in `shyaml get-value KEY` (so `\.`, `\\` and negative indexes work). With KEY, only the uses at that place or below it are listed. The place of a use is the place of the mapping in rules 1–3, and the place of the value of `DependsOn` in rule 4.

## Output

Uses are listed in the order of the template, an outer one before those inside it. For each use:

- one line with the `shyaml` key of its place, always complete from the root of the template, even when KEY is given. The parts are joined by `.`; inside a part `\` is written `\\` and `.` is written `\.`; list indexes count from 0 and are never negative;
- then the mapping, exactly as `cfn-flip` prints it when this mapping alone is its JSON input, every line indented by four spaces. In rule 4 the mapping is `{"DependsOn": <its value>}`.

Example: for NAME `Bucket` and the template

    Resources:
      Policy:
        DependsOn: Bucket
        Properties:
          Names: [!Ref Other, !Ref Bucket]

the output is

    Resources.Policy.DependsOn
        DependsOn: Bucket
    Resources.Policy.Properties.Names.1
        !Ref 'Bucket'

## Exit code

- 0: at least one use was listed;
- 1: there is none;
- 2: `cfn-flip -j` fails on TEMPLATE or prints something that is not a JSON object, or `shyaml get-value KEY` would report an error on that structure.

With 1 and 2 standard output is empty. Standard error is not checked.

## Limits of the input

The template itself is not a function, `Resources` (if present) is a mapping of mappings, and `cfn-flip` can print every function of the template.
