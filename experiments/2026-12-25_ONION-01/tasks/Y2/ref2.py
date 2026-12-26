#!/usr/bin/env python3
"""yaml-pick FORMAT KEY... < DOCUMENT — выбранные места документа YAML в TOML, JSON или YAML.

Второй эталон ONION-01, написан только по spec.md. Коды выхода: 0 — напечатано;
1 — документ не читается, какой-то KEY не выбрал ничего или формат не вмещает итог.
"""

import sys

import shyaml
import yaml
from remarshal import Defaults, encode, format_options
from remarshal.document import (
    TaggedValue,
    TooManyValuesError,
    envelopes_to_tags,
    tags_to_envelopes,
    validate_value_count,
)

FORMATS = ("toml", "json", "yaml")
NOTHING = object()


def read_document(stream):
    """Документ, как его читает shyaml; пустой ввод — null."""
    documents = list(yaml.load_all(stream, Loader=shyaml.ShyamlSafeLoader))
    if len(documents) > 1:
        raise ValueError("more than one YAML document")
    return documents[0] if documents else None


def leads(part, node, place):
    """Ведёт ли часть ключа из отображения или последовательности NODE в PLACE."""
    if part == "*":
        return True
    if isinstance(node, dict):
        return part == place
    try:
        return range(len(node))[int(part)] == place  # int() — как в shyaml
    except (ValueError, IndexError):
        return False


def pick(node, routes):
    """Часть NODE, которую выбирают пути ROUTES (списки частей ключа), или NOTHING."""
    if not routes:
        return NOTHING
    if [] in routes:  # место выбрано целиком, что бы ни выбирали другие ключи внутри
        return node
    if isinstance(node, dict):
        entries = node.items()
    elif isinstance(node, list):
        entries = enumerate(node)
    else:
        return NOTHING

    picked = []
    for place, child in entries:
        below = [route[1:] for route in routes if leads(route[0], node, place)]
        part = pick(child, below)
        if part is not NOTHING:
            picked.append((place, part))
    if not picked:
        return NOTHING
    return dict(picked) if isinstance(node, dict) else [part for _, part in picked]


def to_remarshal(node):
    """Те же данные, как их держит в памяти remarshal: скаляр с меткой — TaggedValue."""
    if isinstance(node, shyaml.EncapsulatedNode):
        return TaggedValue(type(node).__name__, str(node))
    if isinstance(node, dict):
        return {to_remarshal(key): to_remarshal(value) for key, value in node.items()}
    if isinstance(node, (list, tuple, set)):  # пары и множества дают !!omap, !!pairs, !!set
        return type(node)(to_remarshal(item) for item in node)
    return node


def render(data, output_format):
    """Байты, которые печатает `remarshal -k --yaml-tags --yaml-expand-aliases -t FORMAT`."""
    # Те же шаги и в том же порядке, что в remarshal.main.remarshal().
    validate_value_count(data, maximum=Defaults.MAX_VALUES)
    data = to_remarshal(data)
    data = envelopes_to_tags(data) if output_format == "yaml" else tags_to_envelopes(data)
    options = format_options(output_format, stringify=True, expand_aliases=True)
    return encode(output_format, data, options=options)


def main(args):
    if len(args) < 2 or args[0] not in FORMATS:
        print("usage: yaml-pick toml|json|yaml KEY... < DOCUMENT", file=sys.stderr)
        return 1
    output_format, *keys = args
    routes = [list(shyaml.tokenize(key)) for key in keys]

    try:
        document = read_document(sys.stdin)
        for key, route in zip(keys, routes):
            if pick(document, [route]) is NOTHING:
                raise LookupError(f"KEY {key!r} chooses no place")
        output = render(pick(document, routes), output_format)
    except (Exception, TooManyValuesError) as error:  # второй — не Exception
        print(f"yaml-pick: {error}", file=sys.stderr)
        return 1

    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
