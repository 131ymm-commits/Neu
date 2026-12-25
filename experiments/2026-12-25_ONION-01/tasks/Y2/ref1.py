#!/usr/bin/env python3
"""yaml-pick FORMAT KEY... < DOCUMENT: the chosen parts of a YAML document, at their places."""
import sys

import shyaml
import yaml
from remarshal.document import TaggedValue, envelopes_to_tags, tags_to_envelopes
from remarshal.main import encode, format_options

WHOLE = object()    # in a tree of choices: the place is taken with everything inside


def load(data):
    documents = list(yaml.load_all(data, Loader=shyaml.ShyamlSafeLoader))
    return documents[0] if documents else None


def matches(node, part):
    """[(key or index, child)] for the children that one part of a KEY leads to."""
    if part == "*":
        if isinstance(node, dict):
            return list(node.items())
        return list(enumerate(node)) if isinstance(node, list) else []
    try:
        child = shyaml.aget(node, [part])
    except (KeyError, IndexError, ValueError, TypeError):
        return []
    return [(range(len(node))[int(part)] if isinstance(node, list) else part, child)]


def select(node, parts):
    """The choice of one KEY: WHOLE, or {child key: choice}, empty when nothing is chosen."""
    if not parts:
        return WHOLE
    choice = {}
    for key, child in matches(node, parts[0]):
        deeper = select(child, parts[1:])
        if deeper:
            choice[key] = deeper
    return choice


def merge(one, two):
    if one is WHOLE or two is WHOLE:
        return WHOLE
    both = dict(one)
    for key, choice in two.items():
        both[key] = merge(both[key], choice) if key in both else choice
    return both


def build(node, choice):
    """The chosen part of node, made of the types that remarshal works with."""
    if isinstance(node, shyaml.EncapsulatedNode):
        return TaggedValue(type(node).__name__, str(node))
    if isinstance(node, dict):
        return {key: build(child, choice if choice is WHOLE else choice[key])
                for key, child in node.items() if choice is WHOLE or key in choice}
    if isinstance(node, list):
        return [build(child, choice if choice is WHOLE else choice[index])
                for index, child in enumerate(node) if choice is WHOLE or index in choice]
    return node


def main(args):
    output_format, keys = args[0], args[1:]
    try:
        document = load(sys.stdin.buffer.read())
        choice = {}
        for key in keys:
            chosen = select(document, list(shyaml.tokenize(key)))
            if not chosen:
                return 1
            choice = merge(choice, chosen)
        result = build(document, choice)
        result = (envelopes_to_tags if output_format == "yaml" else tags_to_envelopes)(result)
        options = format_options(output_format, expand_aliases=True, stringify=True)
        out = encode(output_format, result, options=options)
    except Exception as error:
        print("yaml-pick: %s" % error, file=sys.stderr)
        return 1
    sys.stdout.buffer.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
