#!/usr/bin/env python3
"""yaml-kinds SCHEMA KEY [DEFAULT] < STREAM — проверка потока документов YAML, у каждого свой вид.

Второй эталон ONION-01, написан только по spec.md. Коды выхода: 0 — все
документы прошли; 1 — есть непрошедшие; 2 — не читается SCHEMA или STREAM.
"""

import copy
import sys

import shyaml
import yamale
import yaml
from yamale.readers import parse_yaml
from yamale.schema import Schema


def merge(common, special):
    """Правило 4: SPECIAL поверх COMMON; отображения с обеих сторон сливаются так же."""
    merged = dict(common)
    for key, entry in special.items():
        if isinstance(entry, dict) and isinstance(common.get(key), dict):
            entry = merge(common[key], entry)
        merged[key] = entry
    return merged


class Kinds:
    """Схема yamale, где include — ещё и вид документа; ошибка в схеме — исключение."""

    def __init__(self, source):
        self.schema = yamale.make_schema(content=source)
        # make_schema заменяет выражения проверками на месте, поэтому для слияния
        # тексты выражений читаются ещё раз.
        self.common, *definitions = parse_yaml(content=source)
        self.includes = {}
        for definition in definitions:
            self.includes.update(definition)
        self.merged = {}

    def errors(self, kind, document):
        """Ошибки yamale для документа вида KIND, строгий режим."""
        if kind not in self.merged:
            expressions = copy.deepcopy(merge(self.common, self.includes[kind]))
            # Правило 5: include('X') берётся из исходной схемы, без общей части.
            self.merged[kind] = Schema(expressions, kind, includes=self.schema.includes)
        return self.merged[kind].validate(document, None, strict=True).errors


def kind_of(node, key, default):
    """Что печатает `shyaml get-value KEY [DEFAULT]` для одного документа; None — ошибка shyaml."""
    try:
        document = shyaml.ShyamlSafeLoader("").construct_document(node)
        value = shyaml.traverse(document, key, default=default)
    except (shyaml.InvalidPath, yaml.YAMLError):
        return None
    return shyaml.act("get-value", value, dump=shyaml.magic_dump)


def main(args):
    if len(args) not in (2, 3):
        print("usage: yaml-kinds SCHEMA KEY [DEFAULT] < STREAM", file=sys.stderr)
        return 2
    path, key = args[:2]
    default = args[2] if len(args) == 3 else None  # пустая строка — тоже DEFAULT

    try:
        with open(path) as file:
            kinds = Kinds(file.read())
        text = sys.stdin.read()
        documents = parse_yaml(content=text)  # так yamale читает данные
        nodes = list(yaml.compose_all(text, Loader=shyaml.ShyamlSafeLoader))  # а так — shyaml
    except Exception as error:
        print(f"yaml-kinds: {error}", file=sys.stderr)
        return 2

    lines, failed = [], 0
    for number, (document, node) in enumerate(zip(documents, nodes, strict=True), start=1):
        kind, errors = kind_of(node, key, default), []
        if kind is None:
            kind, verdict = "-", "no kind"
        elif kind not in kinds.includes:
            verdict = "unknown kind"
        else:
            errors = sorted(kinds.errors(kind, document))
            verdict = f"{len(errors)} errors" if errors else "ok"
        failed += verdict != "ok"
        lines.append(f"{number} {kind}: {verdict}")
        lines += ["\t" + error for error in errors]
    lines.append(f"{len(documents)} documents, {failed} failed")

    sys.stdout.buffer.write(("\n".join(lines) + "\n").encode("utf-8", "surrogateescape"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
