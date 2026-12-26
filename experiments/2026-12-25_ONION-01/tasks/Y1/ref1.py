#!/usr/bin/env python3
"""cfn-uses NAME [KEY] < TEMPLATE: every use of a logical name in a CloudFormation template."""
import json
import sys

import cfn_flip
import shyaml


def load(text):
    """The structure that `cfn-flip -j` prints; None if it fails or prints no JSON object."""
    try:
        data = json.loads(cfn_flip.flip(text, out_format="json"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def locate(root, key):
    """The path of a shyaml KEY, indexes made non-negative. shyaml's errors go through."""
    path, node = (), root
    for token in shyaml.tokenize(key):
        child = shyaml.aget(node, [token])
        path += (range(len(node))[int(token)],) if isinstance(node, list) else (token,)
        node = child
    return path


def is_function_use(node, name):
    """Rules 1-3 for a mapping with a single entry."""
    (function, value), = node.items()
    if function == "Ref":
        return value == name
    if function == "Fn::GetAtt":
        if isinstance(value, list):
            return bool(value) and value[0] == name
        return isinstance(value, str) and value.startswith(name + ".")
    if function == "Fn::Sub":
        text, local = value, None
        if isinstance(value, list):
            text = value[0] if value else None
            local = value[1] if len(value) > 1 else None
        if not isinstance(text, str) or isinstance(local, dict) and name in local:
            return False
        return "${%s}" % name in text or "${%s." % name in text
    return False


def uses(node, name, path=()):
    """(path, mapping to show) for every use, in template order, outer before inner."""
    if len(path) == 3 and path[0] == "Resources" and path[2] == "DependsOn":
        if node == name or isinstance(node, list) and name in node:
            yield path, {"DependsOn": node}
    if isinstance(node, dict):
        if len(node) == 1 and is_function_use(node, name):
            yield path, node
        for key, child in node.items():
            yield from uses(child, name, path + (key,))
    elif isinstance(node, list):
        for index, child in enumerate(node):
            yield from uses(child, name, path + (index,))


def show(path, mapping):
    key = ".".join(str(part).replace("\\", "\\\\").replace(".", "\\.") for part in path)
    text = cfn_flip.flip(json.dumps(mapping), in_format="json", out_format="yaml")
    return key + "\n" + "".join("    " + line + "\n" for line in text[:-1].split("\n"))


def main(args):
    name = args[0]
    try:
        data = load(sys.stdin.buffer.read().decode("utf-8"))
        top = locate(data, args[1]) if data is not None and len(args) > 1 else ()
    except (KeyError, IndexError, ValueError, TypeError):
        return 2
    if data is None:
        return 2
    out = "".join(show(path, mapping) for path, mapping in uses(data, name)
                  if path[:len(top)] == top)
    sys.stdout.buffer.write(out.encode("utf-8"))
    return 0 if out else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
