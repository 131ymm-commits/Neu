#!/usr/bin/env python3
"""recast SCHEMA FORMAT INPUT — вернуть настройкам, записанным строками, их типы по схеме yamale.

Второй эталон ONION-01, написан только по spec.md. Коды выхода: 0 — напечатаны
новые данные; 1 — напечатаны ошибки; 2 — не годится SCHEMA, не читается INPUT
или FORMAT не вмещает данные.
"""

import sys
from pathlib import Path

import yamale
from remarshal import Defaults, decode, encode, format_options
from remarshal.document import TooManyValuesError, validate_value_count
from yamale.schema.datapath import DataPath
from yamale.validators import Any, Include, List, Map

FORMATS = ("toml", "json", "yaml")


def read(data, input_format):
    """Данные, как их читает remarshal; исключение, если он отказывается."""
    document = decode(input_format, data)
    validate_value_count(document, maximum=Defaults.MAX_VALUES)
    return document


def read_input(path):
    """INPUT; формат — по расширению, неизвестное расширение — исключение."""
    extension = Path(path).suffix[1:]
    return read(Path(path).read_bytes(), "yaml" if extension == "yml" else extension)


def accepts(schema, validators, value, strict):
    """Есть ли среди VALIDATORS проверка, по которой у yamale нет ошибок для VALUE."""
    for validator in validators:
        try:
            if not schema._validate(validator, value, DataPath(), strict):
                return True
        except TypeError:  # yamale падает, сравнивая дату с датой и временем: это не «принял»
            pass
    return False


def meant(schema, validators, text, strict):
    """Правила 2–4: чем заменить строку TEXT на месте, которое описывают VALIDATORS."""
    if accepts(schema, validators, text, strict):
        return text
    try:
        value = read(text.encode("utf-8"), "yaml")
    except (Exception, TooManyValuesError):  # второй — не Exception
        return text
    return value if accepts(schema, validators, value, strict) else text


def unwrap(schema, validators, strict):
    """Проверки без обёрток include() и any(), у каждой — свой строгий режим."""
    for validator in validators:
        if isinstance(validator, Include):
            own = strict if validator.strict is None else validator.strict
            yield from unwrap(schema, [schema.includes[validator.include_name]._schema], own)
        elif isinstance(validator, Any):
            yield from unwrap(schema, validator.validators, strict)
        else:
            yield validator, strict


def offered(validator, container, key):
    """Какие проверки VALIDATOR даёт месту KEY внутри CONTAINER; никаких — место не описано."""
    static, repeated = (dict, Map) if isinstance(container, dict) else (list, List)
    if isinstance(validator, repeated):
        return validator.validators
    if isinstance(validator, static):
        known = key in validator if static is dict else key < len(validator)
        return [validator[key]] if known else []
    return []


def recast(schema, validators, value, strict):
    """Новое значение места, которое описывают VALIDATORS; списки и отображения — на месте."""
    if not validators:
        return value
    if isinstance(value, str):
        return meant(schema, validators, value, strict)
    if isinstance(value, (dict, list)):
        keys = list(value) if isinstance(value, dict) else range(len(value))
        for validator, own in unwrap(schema, validators, strict):
            for key in keys:
                value[key] = recast(schema, offered(validator, value, key), value[key], own)
    return value


def main(args):
    if len(args) != 3 or args[1] not in FORMATS:
        print("usage: recast SCHEMA toml|json|yaml INPUT", file=sys.stderr)
        return 2
    schema_path, output_format, input_path = args
    try:
        schema = yamale.make_schema(schema_path)
        data = read_input(input_path)
    except (Exception, TooManyValuesError) as error:
        print(f"recast: {error}", file=sys.stderr)
        return 2

    data = recast(schema, [schema._schema], data, strict=True)
    errors = schema.validate(data, None, strict=True).errors
    if errors:
        output = "".join(error + "\n" for error in sorted(errors)).encode("utf-8")
    else:
        try:
            options = format_options(output_format, stringify=True)
            output = encode(output_format, data, options=options)
        except Exception as error:
            print(f"recast: {error}", file=sys.stderr)
            return 2
    sys.stdout.buffer.write(output)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
