#!/usr/bin/env python3
"""cfn-rules RULES TEMPLATE — ресурсы шаблона CloudFormation, которые нарушают правила дома.

Второй эталон ONION-01, написан только по spec.md. Коды выхода: 0 — ошибок
нет; 1 — есть; 2 — не годится RULES или не читается TEMPLATE.
"""

import json
import sys

import yamale
from cfn_flip import flip
from yamale.readers import parse_yaml
from yamale.schema import Schema

NO_VALUE = {"Ref": "AWS::NoValue"}


class Function(dict):
    """Функция CloudFormation: печатается как обычный dict, но значение её неизвестно."""


class Rules(Schema):
    """Схема yamale, в которой функция подходит на любое место (правило 2)."""

    def _validate(self, validator, data, path, strict):
        if isinstance(data, Function):
            return []
        return super()._validate(validator, data, path, strict)


def read_rules(path):
    """Для каждого типа ресурса — схема его свойств; исключение, если yamale файл не берёт."""
    with open(path) as file:
        source = file.read()
    yamale.make_schema(content=source)  # годится ли файл, решает сам yamale
    types, *definitions = parse_yaml(content=source)
    includes = {}  # общий словарь: include может ссылаться на определённые позже
    for definition in definitions:
        for name, expression in definition.items():
            includes[name] = Rules(expression, name, includes=includes)
    return {
        kind: Rules(expression, kind, includes=includes) for kind, expression in types.items()
    }


def read_template(path):
    """Структура, которую печатает `cfn-flip -j TEMPLATE`; исключение, если это не объект."""
    with open(path) as file:
        text = file.read()
    # Без знакомого расширения -j означает, что на входе YAML.
    in_format = "json" if path.endswith(".json") else "yaml"
    # Через напечатанные байты: одиночный суррогат cfn-flip напечатать не может.
    printed = flip(text, in_format=in_format, out_format="json")
    template = json.loads(printed.encode("utf-8", "surrogateescape").decode("utf-8"))
    if not isinstance(template, dict):
        raise ValueError("cfn-flip -j prints no JSON object")
    return template


def choose(node, item):
    """Правило 3: вместо каждой Fn::If — пункт ITEM её списка, на любой глубине."""
    if isinstance(node, dict):
        if list(node) == ["Fn::If"]:
            return choose(node["Fn::If"][item], item)
        return {key: choose(value, item) for key, value in node.items()}
    if isinstance(node, list):
        return [choose(value, item) for value in node]
    return node


def is_function(node):
    """Правило 2: отображение из одной записи, ключ которой — Ref или начинается с Fn::."""
    return len(node) == 1 and all(key == "Ref" or key.startswith("Fn::") for key in node)


def settle(node):
    """Правило 4: убрать всё, что равно AWS::NoValue; функции, какие остались, пометить."""
    if isinstance(node, dict):
        node = {key: settle(value) for key, value in node.items() if value != NO_VALUE}
        return Function(node) if is_function(node) else node
    if isinstance(node, list):
        return [settle(value) for value in node if value != NO_VALUE]
    return node


def main(args):
    if len(args) != 2:
        print("usage: cfn-rules RULES TEMPLATE", file=sys.stderr)
        return 2
    try:
        rules, template = read_rules(args[0]), read_template(args[1])
    except Exception as error:
        print(f"cfn-rules: {error}", file=sys.stderr)
        return 2

    output = ""
    for name, resource in template.get("Resources", {}).items():
        kind = resource["Type"]
        if kind not in rules:
            continue
        errors = set()
        for item in (1, 2):
            properties = settle(choose(resource.get("Properties", {}), item))
            errors.update(rules[kind].validate(properties, None, strict=True).errors)
        if errors:
            output += f"{name} ({kind})\n"
            output += "".join(f"\t{error}\n" for error in sorted(errors))

    sys.stdout.buffer.write(output.encode("utf-8"))
    return 1 if output else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
