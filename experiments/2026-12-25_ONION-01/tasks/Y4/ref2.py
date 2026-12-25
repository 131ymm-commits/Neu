#!/usr/bin/env python3
"""cfn-params TEMPLATE VALUES — проверенный список параметров стека CloudFormation.

Второй эталон ONION-01, написан только по spec.md. Коды выхода: 0 — напечатан
список; 1 — напечатаны нарушения; 2 — файл не читается или в нём не отображение.
"""

import datetime
import re
import sys
from pathlib import Path

from cfn_flip import load, load_json, load_yaml
from remarshal import Defaults, decode, encode, format_options
from remarshal.document import TooManyValuesError, validate_value_count

JSON_NUMBER = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?")
PRINTED_SCALARS = (bool, int, float, datetime.date, datetime.time)  # datetime — тоже date


def read_template(path):
    """Шаблон, как его читает `cfn-flip TEMPLATE`: формат по расширению, иначе — угадан."""
    with open(path) as file:
        text = file.read()
    if path.endswith(".json"):
        return load_json(text)
    if path.endswith((".yaml", ".yml")):
        return load_yaml(text)
    return load(text)[0]


def only_comments(data):
    """Нет ли в файле YAML ничего, кроме пустых строк и комментариев."""
    lines = re.split(r"[\r\n]", data.decode("utf-8-sig"))
    return all(line.strip()[:1] in ("", "#") for line in lines)


def read_values(path):
    """Значения, как их читает remarshal: формат — по расширению."""
    extension = Path(path).suffix[1:]
    input_format = "yaml" if extension == "yml" else extension
    data = Path(path).read_bytes()
    values = decode(input_format, data)  # неизвестное расширение — ValueError
    validate_value_count(values, maximum=Defaults.MAX_VALUES)
    if values is None and input_format == "yaml" and only_comments(data):
        return {}  # а у документа `null` или `---` значение есть, и это не отображение
    return values


def scalar_text(value):
    """Текст строки, логического значения, числа, даты или времени; у прочего — None."""
    if isinstance(value, str):
        return value
    if isinstance(value, PRINTED_SCALARS):
        printed = encode("json", value, options=format_options("json", stringify=True))
        return printed.decode("utf-8").strip('"\n')
    return None


def is_list_type(kind):
    return kind == "CommaDelimitedList" or kind.startswith("List<")


def text_of(value, kind):
    """Текст значения для параметра типа KIND; None, если текста у него нет."""
    if isinstance(value, list) and is_list_type(kind):
        texts = [scalar_text(item) for item in value]
        return None if None in texts else ",".join(texts)
    return scalar_text(value)


def problem_of(definition, text):
    """Нарушение 3–5 для параметра, у значения которого текст TEXT; None — всё в порядке."""
    kind = definition["Type"]
    if text is None:
        return "bad value"
    pieces = [text]
    if is_list_type(kind):
        pieces = text.split(",") if text else []
    if kind in ("Number", "List<Number>"):
        if not all(JSON_NUMBER.fullmatch(piece) for piece in pieces):
            return "not a number"
    if "AllowedValues" in definition:
        allowed = [scalar_text(item) for item in definition["AllowedValues"]]
        if not all(piece in allowed for piece in pieces):
            return "not allowed"
    return None


def main(args):
    if len(args) != 2:
        print("usage: cfn-params TEMPLATE VALUES", file=sys.stderr)
        return 2
    try:
        template, values = read_template(args[0]), read_values(args[1])
        if not isinstance(template, dict) or not isinstance(values, dict):
            raise ValueError("TEMPLATE and VALUES must be mappings")
    except (Exception, TooManyValuesError) as error:  # второй — не Exception
        print(f"cfn-params: {error}", file=sys.stderr)
        return 2

    parameters = template.get("Parameters") or {}
    problems, entries = [], []
    for name, definition in parameters.items():
        if name not in values:
            if "Default" not in definition:
                problems.append(f"{name}: missing")
        elif values[name] is None:
            entries.append({"ParameterKey": name, "UsePreviousValue": True})
        else:
            text = text_of(values[name], definition["Type"])
            problem = problem_of(definition, text)
            if problem:
                problems.append(f"{name}: {problem}")
            entries.append({"ParameterKey": name, "ParameterValue": text})
    problems += [f"{name}: unknown" for name in values if name not in parameters]

    if problems:
        output = "".join(line + "\n" for line in problems).encode("utf-8")
    else:
        output = encode("json", entries, options=format_options("json", indent=2))
    sys.stdout.buffer.write(output)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
