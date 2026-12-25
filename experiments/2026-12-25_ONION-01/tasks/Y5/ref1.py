#!/usr/bin/env python3
"""cfn-rules RULES TEMPLATE: check resource properties against yamale schemas, one per type."""
import copy
import json
import sys

import cfn_flip
import yamale
from yamale import readers
from yamale.schema import Schema

NOTHING = object()      # the value of {"Ref": "AWS::NoValue"}


def is_function(node):
    if not isinstance(node, dict) or len(node) != 1:
        return False
    key = next(iter(node))
    return key == "Ref" or key.startswith("Fn::")


class RuleSchema(Schema):
    """A yamale schema that is satisfied by any CloudFormation function (rule 2)."""

    def add_include(self, type_dict):
        for name, custom_type in type_dict.items():
            self.includes[name] = RuleSchema(
                custom_type, name=name, validators=self.validators, includes=self.includes)

    def _validate(self, validator, data, path, strict):
        if is_function(data):
            return []
        return super()._validate(validator, data, path, strict)


def outcome(node, branch):
    """Rules 3 and 4: every Fn::If replaced by the item `branch` of its list, no AWS::NoValue."""
    if isinstance(node, list):
        items = [outcome(item, branch) for item in node]
        return [item for item in items if item is not NOTHING]
    if not isinstance(node, dict):
        return node
    if is_function(node):
        (function, value), = node.items()
        if function == "Fn::If":
            return outcome(value[branch], branch)
        if function == "Ref" and value == "AWS::NoValue":
            return NOTHING
    entries = {key: outcome(value, branch) for key, value in node.items()}
    return {key: value for key, value in entries.items() if value is not NOTHING}


def read_rules(path):
    """{resource type: schema}"""
    yamale.make_schema(path)        # raises for everything that yamale does not accept
    raw = readers.parse_yaml(path)
    rules = {}
    for resource_type, properties in raw[0].items():
        rules[resource_type] = RuleSchema(copy.deepcopy(properties))
        for includes in raw[1:]:
            rules[resource_type].add_include(copy.deepcopy(includes))
    return rules


def read_template(path):
    """The structure that `cfn-flip -j PATH` prints."""
    with open(path, encoding="utf-8") as stream:
        text = stream.read()
    in_format = "json" if path.endswith(".json") else "yaml"
    template = json.loads(cfn_flip.flip(text, in_format=in_format, out_format="json"))
    if not isinstance(template, dict):
        raise ValueError("the template is not a mapping")
    return template


def main(args):
    try:
        rules, template = read_rules(args[0]), read_template(args[1])
    except Exception as error:
        print("cfn-rules: %s" % error, file=sys.stderr)
        return 2
    lines = []
    for name, resource in template.get("Resources", {}).items():
        schema = rules.get(resource["Type"])
        if schema is None:
            continue
        errors = set()
        for branch in (1, 2):
            properties = outcome(resource.get("Properties", {}), branch)
            errors.update(schema.validate(properties, "", True).errors)
        if errors:
            lines.append("%s (%s)" % (name, resource["Type"]))
            lines += ["\t" + error for error in sorted(errors)]
    sys.stdout.buffer.write("".join(line + "\n" for line in lines).encode("utf-8"))
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
