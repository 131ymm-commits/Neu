# cfn-rules — check the resources of a CloudFormation template against house rules

    cfn-rules RULES TEMPLATE

RULES says which properties the resources of each type must and may have ("every bucket is encrypted and has tags"). The command finds the resources that break these rules before anything is deployed.

## Input

RULES is the path of a `yamale` schema file. Its first document is a mapping: from a resource type (`AWS::S3::Bucket`) to the schema for the `Properties` of such a resource. The later documents define includes, as usual in `yamale`.

TEMPLATE is the path of a CloudFormation template. All rules below speak about the structure that `cfn-flip -j TEMPLATE` prints: there functions have long names (`!Ref X` is `{"Ref": "X"}`) and dates are strings.

## Rules

1. Every entry of `Resources` whose `Type` is in the first document of RULES is checked: its `Properties` (if absent, an empty mapping) are validated by `yamale` in strict mode against the schema of this type. Resources of other types are skipped.
2. A function is a mapping with a single entry whose key is `Ref` or starts with `Fn::`. Its value is not known before deployment, so a function satisfies every validator, and also a place where the schema has a mapping, a list or an include. Nothing inside it is checked. (A property unknown to the schema stays an error, whatever its value.)
3. `Fn::If` is different: both outcomes must be good. So the properties are checked twice, once with every `Fn::If` replaced by the second item of its list, once with every `Fn::If` replaced by the third item. The replacement is done at every depth, also inside the item that was put in and inside other functions.
4. `{"Ref": "AWS::NoValue"}` means that there is nothing. After the replacement of rule 3 every mapping entry and every list item with this value is removed, also at every depth; later list items move up. Rules 1 and 2 are applied to the result.

## Output

For every resource with errors, in the order of TEMPLATE:

- a line `NAME (TYPE)`;
- every different error of the two checks once, each on its own line after a tab, sorted by code points.

An error is worded exactly as `yamale` prints it for a data file with these properties (after rules 3 and 4) at its top.

Nothing else is printed; without errors, nothing at all.

Example: with the RULES

    AWS::SQS::Queue:
      QueueName: str()
      DelaySeconds: int(max=900, required=False)

the TEMPLATE

    Resources:
      Topic: {Type: AWS::SNS::Topic}
      Jobs:
        Type: AWS::SQS::Queue
        Properties:
          QueueName: !If [Prod, !Ref AWS::NoValue, !Ref Name]
          DelaySeconds: !If [Prod, 1000, 5]
          Fifo: true

gives

    Jobs (AWS::SQS::Queue)
    	DelaySeconds: 1000 is greater than 900
    	Fifo: Unexpected element
    	QueueName: Required field missing

## Exit code

0 without errors, 1 with errors. 2, and an empty standard output, if RULES is not a valid `yamale` schema file or `cfn-flip -j` fails on TEMPLATE (in both cases also when the file is missing) or prints something that is not a JSON object. Standard error is not checked.

## Limits of the input

RULES defines all its includes. `Resources`, if present, is a mapping. Every resource is a mapping with a string `Type`; its `Properties` are a mapping, not a function. The value of `Fn::If` is a list of three items.
