#!/usr/bin/env python3
"""cfn-params TEMPLATE VALUES: a checked CloudFormation parameter list from a values file."""
import re
import sys

import cfn_flip
import cfn_tools
from remarshal.main import INPUT_FORMATS, _extension_to_format, decode, encode, format_options

NUMBER = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]+)?")


def read_template(path):
    with open(path, encoding="utf-8") as stream:
        text = stream.read()
    if path.endswith(".json"):
        return cfn_tools.load_json(text)
    if path.endswith((".yaml", ".yml")):
        return cfn_tools.load_yaml(text)
    return cfn_flip.load(text)[0]


def read_values(path):
    input_format = _extension_to_format(path, INPUT_FORMATS)
    with open(path, "rb") as stream:
        values = decode(input_format, stream.read())
    return {} if values is None and input_format == "yaml" else values


def scalar_text(value):
    if isinstance(value, str):
        return value
    printed = encode("json", value, options=format_options("json", stringify=True))
    return printed.decode("utf-8").rstrip("\n").strip('"')


def text_of(value, list_type):
    """The text of a value from VALUES, None if it has none."""
    if isinstance(value, dict):
        return None
    if isinstance(value, list):
        if not list_type or any(item is None or isinstance(item, (dict, list)) for item in value):
            return None
        return ",".join(scalar_text(item) for item in value)
    return scalar_text(value)


def convert(definition, value):
    """(text, problem) for a value that is not null."""
    kind = definition["Type"]
    list_type = kind == "CommaDelimitedList" or kind.startswith("List<")
    text = text_of(value, list_type)
    if text is None:
        return None, "bad value"
    pieces = [text]
    if list_type:
        pieces = text.split(",") if text else []
    if kind in ("Number", "List<Number>") and not all(NUMBER.fullmatch(piece) for piece in pieces):
        return text, "not a number"
    if "AllowedValues" in definition:
        allowed = {scalar_text(item) for item in definition["AllowedValues"]}
        if not all(piece in allowed for piece in pieces):
            return text, "not allowed"
    return text, None


def main(args):
    try:
        template, values = read_template(args[0]), read_values(args[1])
    except Exception as error:
        print("cfn-params: %s" % error, file=sys.stderr)
        return 2
    if not isinstance(template, dict) or not isinstance(values, dict):
        return 2
    parameters = template.get("Parameters", {})
    problems, entries = [], []
    for name, definition in parameters.items():
        if name not in values:
            if "Default" not in definition:
                problems.append((name, "missing"))
        elif values[name] is None:
            entries.append({"ParameterKey": name, "UsePreviousValue": True})
        else:
            text, problem = convert(definition, values[name])
            entries.append({"ParameterKey": name, "ParameterValue": text})
            if problem:
                problems.append((name, problem))
    problems += [(name, "unknown") for name in values if name not in parameters]
    if problems:
        out = "".join("%s: %s\n" % problem for problem in problems).encode("utf-8")
    else:
        out = encode("json", entries, options=format_options("json", indent=2))
    sys.stdout.buffer.write(out)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
