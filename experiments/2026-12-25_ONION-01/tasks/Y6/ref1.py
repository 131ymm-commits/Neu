#!/usr/bin/env python3
"""recast SCHEMA FORMAT INPUT: give a config made of strings its types back, by a yamale schema."""
import sys

import yamale
from remarshal.main import INPUT_FORMATS, _extension_to_format, decode, encode, format_options
from yamale import validators as val
from yamale.schema.datapath import DataPath


def reread(text):
    """The text read as a whole YAML file; the text itself if remarshal cannot read that."""
    try:
        return decode("yaml", text.encode("utf-8"))
    except Exception:
        return text


def below(validator, data):
    """{key or index: validators} for the children of data that the schema describes."""
    if isinstance(data, dict):
        if isinstance(validator, dict):
            return {key: [validator[key]] for key in data if key in validator}
        if isinstance(validator, val.Map):
            return dict.fromkeys(data, validator.validators)
    if isinstance(data, list):
        if isinstance(validator, list):
            return {index: [child] for index, child in enumerate(validator)}
        if isinstance(validator, val.List):
            return dict.fromkeys(range(len(data)), validator.validators)
    return {}


def recast(schema, options, data, strict):
    """The new value of a place where one accepting validator out of options is enough."""
    if isinstance(data, str):
        for value in (data, reread(data)):
            if any(not schema._validate(option, value, DataPath(), strict) for option in options):
                return value
        return data
    if len(options) != 1:           # not described, or a scalar that is not a string
        return data
    option = options[0]
    if isinstance(option, val.Any):
        return recast(schema, option.validators, data, strict)
    if isinstance(option, val.Include):
        inner = schema.includes[option.include_name]
        return recast(inner, [inner._schema], data, strict if option.strict is None else option.strict)
    places = below(option, data)
    if isinstance(data, dict):
        return {key: recast(schema, places.get(key, []), child, strict) for key, child in data.items()}
    if isinstance(data, list):
        return [recast(schema, places.get(index, []), child, strict) for index, child in enumerate(data)]
    return data


def main(args):
    schema_path, output_format, path = args
    try:
        schema = yamale.make_schema(schema_path)
        with open(path, "rb") as stream:
            data = decode(_extension_to_format(path, INPUT_FORMATS), stream.read())
    except Exception as error:
        print("recast: %s" % error, file=sys.stderr)
        return 2
    data = recast(schema, [schema._schema], data, True)
    errors = schema.validate(data, "", True).errors
    if errors:
        sys.stdout.buffer.write("".join(error + "\n" for error in sorted(errors)).encode("utf-8"))
        return 1
    try:
        out = encode(output_format, data, options=format_options(output_format, stringify=True))
    except Exception as error:
        print("recast: %s" % error, file=sys.stderr)
        return 2
    sys.stdout.buffer.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
