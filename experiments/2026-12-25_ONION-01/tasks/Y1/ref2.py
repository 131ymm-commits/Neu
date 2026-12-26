#!/usr/bin/env python3
"""cfn-uses NAME [KEY] < TEMPLATE — все места шаблона CloudFormation, где используется имя NAME.

Второй эталон ONION-01, написан только по spec.md. Коды выхода: 0 — есть, что
показать; 1 — ничего нет; 2 — не читается шаблон или KEY никуда не ведёт.
"""

import json
import sys

import shyaml
from cfn_flip import flip

INDENT = "    "


def read_template(text):
    """Структура, которую печатает `cfn-flip -j`; исключение, если он падает или это не объект."""
    # Именно через напечатанные байты: ключи становятся строками, даты — текстом,
    # ссылки YAML раскрываются, а одиночный суррогат не напечатать вовсе.
    printed = flip(text, out_format="json").encode("utf-8", "surrogateescape")
    template = json.loads(printed.decode("utf-8"))
    if not isinstance(template, dict):
        raise ValueError("cfn-flip -j prints no JSON object")
    return template


def place_of(template, key):
    """Место, куда ведёт KEY, — путь от корня; исключение там, где ошибку сообщает shyaml."""
    shyaml.traverse(template, key)
    path, node = (), template
    for part in shyaml.tokenize(key):  # у None частей нет: это сам корень
        if isinstance(node, list):
            part = range(len(node))[int(part)]  # -1 становится номером последнего
        path += (part,)
        node = node[part]
    return path


def walk(node, path=()):
    """Все места структуры в порядке шаблона, внешнее — раньше внутренних."""
    yield path, node
    if isinstance(node, dict):
        children = node.items()
    elif isinstance(node, list):
        children = enumerate(node)
    else:
        children = ()
    for part, child in children:
        yield from walk(child, (*path, part))


def refers(function, argument, name):
    """Правила 1–3: ссылается ли на NAME сам вызов функции (не его аргументы)."""
    if function == "Ref":
        return argument == name
    if function == "Fn::GetAtt":
        if isinstance(argument, list):
            return argument[:1] == [name]
        return isinstance(argument, str) and argument.startswith(name + ".")
    if function == "Fn::Sub":
        text, variables = argument, None
        if isinstance(argument, list):
            text, variables = (argument + [None, None])[:2]
        if isinstance(variables, dict) and name in variables:
            return False  # здесь NAME — местная переменная
        return isinstance(text, str) and ("${" + name + "}" in text or "${" + name + "." in text)
    return False


def use_at(path, node, name):
    """Отображение, которое надо напечатать, если на этом месте имя используется; иначе None."""
    if len(path) == 3 and path[0] == "Resources" and path[2] == "DependsOn":
        if node == name or (isinstance(node, list) and name in node):
            return {"DependsOn": node}
    if isinstance(node, dict) and len(node) == 1:
        [(function, argument)] = node.items()
        if refers(function, argument, name):
            return node
    return None


def describe(path, mapping):
    """Ключ shyaml этого места и под ним отображение, как его печатает `cfn-flip`."""
    key = ".".join(str(part).replace("\\", "\\\\").replace(".", "\\.") for part in path)
    printed = flip(json.dumps(mapping)).removesuffix("\n")
    # Отступ у каждой строки, у пустой тоже (textwrap.indent пустые пропускает).
    body = [INDENT + line for line in printed.split("\n")]
    return "\n".join([key, *body]) + "\n"


def main(args):
    if len(args) not in (1, 2):
        print("usage: cfn-uses NAME [KEY] < TEMPLATE", file=sys.stderr)
        return 2
    name = args[0]
    key = args[1] if len(args) == 2 else None

    try:
        template = read_template(sys.stdin.read())
        top = place_of(template, key)
    except Exception as error:  # как сам cfn-flip: любая ошибка чтения — отказ
        print(f"cfn-uses: {error}", file=sys.stderr)
        return 2

    output = ""
    for path, node in walk(template):
        if path[: len(top)] != top:
            continue
        mapping = use_at(path, node, name)
        if mapping is not None:
            output += describe(path, mapping)

    sys.stdout.buffer.write(output.encode("utf-8"))
    return 0 if output else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
