#!/usr/bin/env python3
"""yaml-kinds SCHEMA KEY [DEFAULT] < STREAM: validate documents that name their own kind."""
import copy
import sys

import shyaml
import yamale
from yamale import readers
from yamale.schema import Schema


def merge(common, special):
    """Rule 4. Neither argument is changed."""
    if not (isinstance(common, dict) and isinstance(special, dict)):
        return special
    merged = dict(common)
    for key, value in special.items():
        merged[key] = merge(common[key], value) if key in common else value
    return merged


def kind_of(document, key, default):
    """What `shyaml get-value KEY [DEFAULT]` prints, or None if it reports an error."""
    try:
        return shyaml.magic_dump(shyaml.traverse(document, key, default))
    except shyaml.InvalidPath:
        return None


class Kinds:
    def __init__(self, path):
        yamale.make_schema(path)        # raises for everything that yamale does not accept
        raw = readers.parse_yaml(path)
        self.common, self.include_documents = raw[0], raw[1:]
        self.includes = {}
        for document in self.include_documents:
            self.includes.update(document)
        self.schemas = {}

    def schema(self, kind):
        """The yamale schema for documents of one kind. Schema() changes its argument, so copy."""
        if kind not in self.schemas:
            schema = Schema(copy.deepcopy(merge(self.common, self.includes[kind])))
            for document in self.include_documents:
                schema.add_include(copy.deepcopy(document))
            self.schemas[kind] = schema
        return self.schemas[kind]

    def check(self, document, kind):
        """The rest of the line of a document and the lines below it."""
        if kind is None:
            return "-: no kind", []
        if kind not in self.includes:
            return kind + ": unknown kind", []
        errors = sorted(self.schema(kind).validate(document, "", True).errors)
        return kind + (": %d errors" % len(errors) if errors else ": ok"), errors


def main(args):
    path, key, default = args[0], args[1], args[2] if len(args) > 2 else None
    try:
        kinds = Kinds(path)
        documents = readers.parse_yaml(content=sys.stdin.buffer.read().decode("utf-8"))
    except Exception as error:
        print("yaml-kinds: %s" % error, file=sys.stderr)
        return 2
    lines, failed = [], 0
    for number, document in enumerate(documents, 1):
        verdict, errors = kinds.check(document, kind_of(document, key, default))
        failed += not verdict.endswith(": ok")
        lines.append("%d %s" % (number, verdict))
        lines += ["\t" + error for error in errors]
    lines.append("%d documents, %d failed" % (len(documents), failed))
    sys.stdout.buffer.write("".join(line + "\n" for line in lines).encode("utf-8"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
