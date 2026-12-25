"""Случаи для remarshal (ONION-01, раздел 3 памятки). Автор проверок.

Источник читан: gha_out/onion01_fetch/src/remarshal/src/remarshal/{main,options,codec,document,
starlark_transform}.py и codecs/{yaml,json,toml,cbor,msgpack,python}.py; README.md; help/remarshal.txt.
Не трогаю по документации: -h/--help и -v/--version (памятка запрещает); вывод в файл через
OUTPUT или -o (запись в файл запрещена); выбор по имени argv[0] (yaml2json и т.п.) — программа
вызывается под именем remarshal.

Бинарный вход — файл с полем {"b64": ...}; CBOR и MessagePack собраны здесь вручную по
RFC 8949 (CBOR) и спецификации MessagePack, без библиотек.
Ошибки — kind с "err".
"""

import base64
import json
import random
import re
import struct

SEED = 20261225


# --- ручные кодеры CBOR и MessagePack --------------------------------------

def _cbor_head(major, n):
    if n < 24:
        return bytes([major << 5 | n])
    if n < 0x100:
        return bytes([major << 5 | 24, n])
    if n < 0x10000:
        return bytes([major << 5 | 25]) + n.to_bytes(2, "big")
    if n < 0x100000000:
        return bytes([major << 5 | 26]) + n.to_bytes(4, "big")
    return bytes([major << 5 | 27]) + n.to_bytes(8, "big")


def cbor(v):
    if v is None:
        return b"\xf6"
    if v is True:
        return b"\xf5"
    if v is False:
        return b"\xf4"
    if isinstance(v, int):
        return _cbor_head(0, v) if v >= 0 else _cbor_head(1, -1 - v)
    if isinstance(v, float):
        return b"\xfb" + struct.pack(">d", v)
    if isinstance(v, str):
        d = v.encode("utf-8")
        return _cbor_head(3, len(d)) + d
    if isinstance(v, bytes):
        return _cbor_head(2, len(v)) + v
    if isinstance(v, list):
        return _cbor_head(4, len(v)) + b"".join(cbor(x) for x in v)
    if isinstance(v, dict):
        return _cbor_head(5, len(v)) + b"".join(cbor(k) + cbor(x) for k, x in v.items())
    raise TypeError(type(v))


def cbor_tag(tag, inner):
    return _cbor_head(6, tag) + inner


def mp(v):
    if v is None:
        return b"\xc0"
    if v is True:
        return b"\xc3"
    if v is False:
        return b"\xc2"
    if isinstance(v, int):
        if 0 <= v < 128:
            return bytes([v])
        if -32 <= v < 0:
            return struct.pack(">b", v)
        if 0 <= v < 256:
            return b"\xcc" + bytes([v])
        if 0 <= v < 65536:
            return b"\xcd" + struct.pack(">H", v)
        if 0 <= v < 2 ** 32:
            return b"\xce" + struct.pack(">I", v)
        if 0 <= v < 2 ** 64:
            return b"\xcf" + struct.pack(">Q", v)
        if -128 <= v < 0:
            return b"\xd0" + struct.pack(">b", v)
        if -32768 <= v < 0:
            return b"\xd1" + struct.pack(">h", v)
        if -2 ** 31 <= v < 0:
            return b"\xd2" + struct.pack(">i", v)
        return b"\xd3" + struct.pack(">q", v)
    if isinstance(v, float):
        return b"\xcb" + struct.pack(">d", v)
    if isinstance(v, str):
        d = v.encode("utf-8")
        if len(d) < 32:
            return bytes([0xA0 | len(d)]) + d
        if len(d) < 256:
            return b"\xd9" + bytes([len(d)]) + d
        return b"\xda" + struct.pack(">H", len(d)) + d
    if isinstance(v, bytes):
        return b"\xc4" + bytes([len(v)]) + v
    if isinstance(v, list):
        if len(v) < 16:
            return bytes([0x90 | len(v)]) + b"".join(mp(x) for x in v)
        return b"\xdc" + struct.pack(">H", len(v)) + b"".join(mp(x) for x in v)
    if isinstance(v, dict):
        body = b"".join(mp(k) + mp(x) for k, x in v.items())
        if len(v) < 16:
            return bytes([0x80 | len(v)]) + body
        return b"\xde" + struct.pack(">H", len(v)) + body
    raise TypeError(type(v))


def _b64file(data):
    return {"b64": base64.b64encode(data).decode("ascii")}


OBJ_JS = {"a": 1, "b": [True, None, "x"], "c": {"d": 2.5}}
CBOR_JS = cbor(OBJ_JS)
MP_JS = mp(OBJ_JS)
CBOR_DT = cbor_tag(0, cbor("2026-12-25T10:00:00+00:00"))
CBOR_EPOCH = cbor_tag(1, cbor(1798200000))
CBOR_BIGNUM = cbor_tag(2, b"\x01\x00")
CBOR_INDEF_ARR = b"\x9f\x01\x02\xff"
CBOR_INDEF_MAP = b"\xbf\x61a\x01\xff"
CBOR_HALF = b"\xf9\x3c\x00"
CBOR_TRUNC = b"\x82\x01"
CBOR_BREAK = b"\xff"
CBOR_SIMPLE = b"\xf8\x20"
CBOR_SET = cbor_tag(258, cbor([1, 2]))
MP_BIN = b"\xc4\x03abc"
MP_EXT = b"\xd4\x01\x00"
MP_TS = b"\xd6\xff" + struct.pack(">I", 1798200000)
MP_BAD = b"\xc1"
MP_TRUNC = b"\x92\x01"
MP_STR8 = b"\xd9\x03abc"

# --- текстовые образцы -----------------------------------------------------

JS = '{"a": 1, "b": [true, null, "x"], "c": {"d": 2.5}}'
JSL = '[{"a":"b"},{"c":[1,2,3]}]'
TOMLX = 'title = "x"\n[owner]\nname = "Ann"\n[[items]]\nid = 1\n[[items]]\nid = 2\n'
YAMLX = "name: Bob\nlist:\n  - 1\n  - two\nnested:\n  k: [a, b]\n"
YAML_ANCHOR = "base: &b\n  p: 1\nref: *b\nmerge:\n  <<: *b\n  q: 2\n"
YAML_TAG = "password: !secret db_password\nport: 8123\n"
YAML_DATE = "when: 2026-12-25\nat: 2026-12-25 10:00:00\n"
YAML_BOOL = "yes_key: yes\nno_key: off\noctal: 0o17\nold_octal: 017\n"
USERS = ('{"users":[{"name":"Alice","active":true},{"name":"Bob","active":false}]}')


def _c(kind, args, stdin=None, files=None):
    return {"kind": kind, "args": list(args), "stdin": stdin, "files": dict(files or {})}


def _hand():
    h = []
    add = h.append
    # форматы
    add(_c("fmt/json-json", ["-f", "json", "-t", "json"], stdin=JS))
    add(_c("fmt/json-yaml", ["-f", "json", "-t", "yaml"], stdin=JS))
    add(_c("fmt/yaml-json", ["-f", "yaml", "-t", "json"], stdin=YAMLX))
    add(_c("fmt/json-toml-wrap", ["-f", "json", "-t", "toml", "--wrap", "main"], stdin=JSL))
    add(_c("fmt/json-toml-list-err", ["-f", "json", "-t", "toml"], stdin=JSL))
    add(_c("fmt/toml-json-file", ["t.toml", "-t", "json"], files={"t.toml": TOMLX}))
    add(_c("fmt/toml-yaml-file", ["-f", "toml", "-t", "yaml"], stdin=TOMLX))
    add(_c("fmt/toml-unwrap", ["t.toml", "-t", "json", "--unwrap", "owner"], files={"t.toml": TOMLX}))
    add(_c("unwrap/missing-key-err", ["t.toml", "-t", "json", "--unwrap", "nope"], files={"t.toml": TOMLX}))
    add(_c("unwrap/list-top-err", ["-f", "json", "-t", "json", "--unwrap", "x"], stdin=JSL))
    add(_c("fmt/json-python", ["-f", "json", "-t", "python"], stdin=JS))
    add(_c("fmt/json-python-width", ["-f", "json", "-t", "python", "--width", "20"], stdin=JS))
    add(_c("fmt/json-cbor", ["-f", "json", "-t", "cbor"], stdin=JS))
    add(_c("fmt/json-msgpack", ["-f", "json", "-t", "msgpack"], stdin=JS))
    add(_c("bin/cbor-file-json", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_JS)}))
    add(_c("bin/msgpack-file-yaml", ["in.msgpack", "-t", "yaml"], files={"in.msgpack": _b64file(MP_JS)}))
    add(_c("bin/cbor-datetime-k-json", ["-k", "in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_DT)}))
    add(_c("bin/cbor-epoch-json", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_EPOCH)}))
    add(_c("bin/cbor-bignum-json", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_BIGNUM)}))
    add(_c("bin/cbor-indef-array", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_INDEF_ARR)}))
    add(_c("bin/cbor-indef-map", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_INDEF_MAP)}))
    add(_c("bin/cbor-half-float", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_HALF)}))
    add(_c("bin/cbor-truncated-err", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_TRUNC)}))
    add(_c("bin/cbor-break-err", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_BREAK)}))
    add(_c("bin/cbor-simple-err", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_SIMPLE)}))
    add(_c("bin/cbor-set-tag", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_SET)}))
    add(_c("bin/msgpack-truncated-err", ["in.msgpack", "-t", "json"], files={"in.msgpack": _b64file(MP_TRUNC)}))
    add(_c("bin/msgpack-invalid-err", ["in.msgpack", "-t", "json"], files={"in.msgpack": _b64file(MP_BAD)}))
    add(_c("bin/msgpack-bin-json-err", ["in.msgpack", "-t", "json"], files={"in.msgpack": _b64file(MP_BIN)}))
    add(_c("bin/msgpack-bin-cbor", ["in.msgpack", "-t", "cbor"], files={"in.msgpack": _b64file(MP_BIN)}))
    add(_c("bin/msgpack-ext-unknown", ["in.msgpack", "-t", "json"], files={"in.msgpack": _b64file(MP_EXT)}))
    add(_c("bin/msgpack-timestamp", ["in.msgpack", "-t", "json"], files={"in.msgpack": _b64file(MP_TS)}))
    add(_c("bin/msgpack-str8", ["in.msgpack", "-t", "json"], files={"in.msgpack": _b64file(MP_STR8)}))
    add(_c("bin/cbor-to-msgpack", ["in.cbor", "-t", "msgpack"], files={"in.cbor": _b64file(CBOR_JS)}))
    add(_c("yaml11/bool-json", ["-f", "yaml-1.1", "-t", "json"], stdin=YAML_BOOL))
    add(_c("yaml12/bool-json", ["-f", "yaml-1.2", "-t", "json"], stdin=YAML_BOOL))
    add(_c("yaml11/out-from-json", ["-f", "json", "-t", "yaml-1.1"], stdin=JS))
    add(_c("yaml12/out-from-json", ["-f", "json", "-t", "yaml-1.2"], stdin=JS))
    # стили и ширина YAML
    add(_c("style/single", ["-f", "json", "-t", "yaml", "--yaml-style", "'"], stdin=JS))
    add(_c("style/double", ["-f", "json", "-t", "yaml", "--yaml-style", '"'], stdin=JS))
    add(_c("style/literal", ["-f", "json", "-t", "yaml", "--yaml-style", "|"],
           stdin='{"s": "one\\ntwo"}'))
    add(_c("style/folded", ["-f", "json", "-t", "yaml", "--yaml-style", ">"], stdin=JS))
    add(_c("style/newline-literal", ["-f", "json", "-t", "yaml", "--yaml-style-newline", "|"],
           stdin='{"s": "one\\ntwo", "t": "plain"}'))
    add(_c("style/indent-4", ["-f", "json", "-t", "yaml", "--indent", "4"], stdin=JS))
    add(_c("style/width-inf", ["-f", "json", "-t", "yaml", "--width", "inf"], stdin='{"s": "' + "w " * 60 + '"}'))
    add(_c("style/width-10", ["-f", "yaml", "-t", "yaml", "--width", "10"], stdin="s: " + "word " * 20 + "\n"))
    # отступы и порядок ключей
    add(_c("indent/json-0", ["-f", "json", "-t", "json", "--indent", "0"], stdin=JS))
    add(_c("indent/json-2", ["-f", "json", "-t", "json", "--indent", "2"], stdin=JS))
    add(_c("sort/json", ["-f", "json", "-t", "json", "-s"], stdin='{"z": 1, "a": {"y": 2, "b": 3}}'))
    add(_c("sort/python", ["-f", "json", "-t", "python", "-s"], stdin='{"z": 1, "a": 2}'))
    add(_c("sort/toml", ["-f", "json", "-t", "toml", "-s"], stdin='{"z": 1, "a": {"y": 2}}'))
    add(_c("preserve/json-p", ["-p", "-f", "json", "-t", "json"], stdin='{"z": 1, "a": 2}'))
    # k: строки вместо значений
    add(_c("stringify/yaml-date-json", ["-f", "yaml", "-t", "json", "-k"], stdin=YAML_DATE))
    add(_c("stringify/yaml-date-json-err", ["-f", "yaml", "-t", "json"], stdin=YAML_DATE))
    add(_c("stringify/yaml-null-toml-err", ["-f", "yaml", "-t", "toml"], stdin="a: null\n"))
    add(_c("stringify/yaml-null-toml-k", ["-f", "yaml", "-t", "toml", "-k"], stdin="a: null\n"))
    add(_c("toml/multiline-2", ["-f", "json", "-t", "toml", "--multiline", "2"],
           stdin='{"v": [1, 2, 3], "w": {"x": [4, 5]}}'))
    add(_c("toml/multiline-1000", ["-f", "json", "-t", "toml", "--multiline", "1000"],
           stdin='{"v": [1, 2, 3, 4, 5, 6, 7]}'))
    add(_c("toml/date-from-yaml", ["-f", "yaml", "-t", "toml"], stdin=YAML_DATE))
    add(_c("toml/invalid-err", ["-f", "toml", "-t", "json"], stdin="a = \n"))
    add(_c("toml/empty-json", ["-f", "toml", "-t", "json"], stdin=""))
    # лимит значений
    add(_c("limit/max-2-err", ["-f", "json", "-t", "json", "--max-values", "2"], stdin=JS))
    add(_c("limit/max-unlimited", ["-f", "json", "-t", "json", "--max-values", "-1"], stdin=JS))
    add(_c("limit/max-0-err", ["-f", "json", "-t", "json", "--max-values", "0"], stdin=JS))
    add(_c("limit/max-100", ["-f", "json", "-t", "json", "--max-values", "100"], stdin=JS))
    # YAML: псевдонимы и теги
    add(_c("yaml/alias-keep", ["-f", "yaml", "-t", "yaml"], stdin=YAML_ANCHOR))
    add(_c("yaml/alias-expand", ["-f", "yaml", "-t", "yaml", "--yaml-expand-aliases"], stdin=YAML_ANCHOR))
    add(_c("yaml/tags-json", ["-f", "yaml", "-t", "json", "--yaml-tags"], stdin=YAML_TAG))
    add(_c("yaml/tags-json-err", ["-f", "yaml", "-t", "json"], stdin=YAML_TAG))
    add(_c("yaml/tags-from-json", ["-f", "json", "-t", "yaml", "--yaml-tags"],
           stdin='{"!my-tag": {"foo": "bar", "baz": 123}}'))
    add(_c("yaml/tags-envelope-yaml", ["-f", "json", "-t", "yaml", "--yaml-tags"],
           stdin='{"password": {"!secret": "db_password"}}'))
    add(_c("yaml/tags-yaml-keep", ["-f", "yaml", "-t", "yaml"], stdin=YAML_TAG))
    add(_c("yaml/tags-roundtrip", ["-f", "yaml", "-t", "json", "--yaml-tags"],
           stdin="name: !secret pw\nport: 8123\n"))
    add(_c("yaml/date-python", ["-f", "yaml", "-t", "python"], stdin=YAML_DATE))
    add(_c("yaml/date-msgpack-err", ["-f", "yaml", "-t", "msgpack"], stdin="d: 2026-12-25\n"))
    add(_c("yaml/naive-datetime-msgpack-err", ["-f", "yaml", "-t", "msgpack"], stdin="t: 2026-12-25 10:00:00\n"))
    add(_c("yaml/date-cbor", ["-f", "yaml", "-t", "cbor"], stdin="d: 2026-12-25\n"))
    # Starlark
    add(_c("starlark/expr", ["-f", "json", "-t", "json", "--starlark",
                             '[u["name"] for u in data["users"] if u["active"]]'], stdin=USERS))
    add(_c("starlark/program", ["-f", "json", "-t", "json", "--starlark",
                                "x = sum(data.values())\nresult = {'sum': x, 'values': data}"],
           stdin='{"a":1,"b":2}'))
    add(_c("starlark/file", ["-f", "json", "-t", "json", "--starlark-file", "p.star"],
           stdin='{"a": 1}', files={"p.star": "result = {'n': len(data)}\n"}))
    add(_c("starlark/file-missing-err", ["-f", "json", "-t", "json", "--starlark-file", "nope.star"], stdin=JS))
    add(_c("starlark/syntax-err", ["-f", "json", "-t", "json", "--starlark", "data["], stdin=JS))
    add(_c("starlark/no-result-err", ["-f", "json", "-t", "json", "--starlark", "x = 1"], stdin=JS))
    add(_c("starlark/runtime-err", ["-f", "json", "-t", "json", "--starlark", "data['missing']"], stdin=JS))
    add(_c("starlark/steps-err", ["-f", "json", "-t", "json", "--starlark-max-steps", "5",
                                  "--starlark", "result = [i for i in range(1000)]"], stdin=JS))
    add(_c("starlark/steps-unlimited", ["-f", "json", "-t", "json", "--starlark-max-steps", "-1",
                                        "--starlark", "result = len(data)"], stdin=JS))
    add(_c("starlark/json-module", ["-f", "json", "-t", "json", "--starlark", "json.encode(data)"], stdin=JS))
    add(_c("starlark/bytes-to-cbor", ["-f", "json", "-t", "cbor", "--starlark",
                                      "remarshal.str_to_bytes('hi')"], stdin=JS))
    add(_c("starlark/base64-helper", ["-f", "json", "-t", "json", "--starlark",
                                      "remarshal.bytes_to_base64(remarshal.str_to_bytes('hi'))"], stdin=JS))
    add(_c("starlark/date-helper", ["-f", "yaml", "-t", "yaml", "--starlark",
                                    "remarshal.datetime_to_iso(data['when'])"], stdin=YAML_DATE))
    add(_c("starlark/both-err", ["-f", "json", "-t", "json", "--starlark", "data",
                                 "--starlark-file", "p.star"], stdin=JS, files={"p.star": "result = 1\n"}))
    # командная строка: скрытые синонимы, входные имена, ошибки разбора
    add(_c("cli/hidden-if-of", ["-if", "json", "-of", "yaml"], stdin=JS))
    add(_c("cli/hidden-indent-json", ["-f", "json", "-t", "json", "--indent-json", "2"], stdin=JS))
    add(_c("cli/hidden-json-indent", ["-f", "json", "-t", "json", "--json-indent", "3"], stdin=JS))
    add(_c("cli/hidden-yaml-indent", ["-f", "json", "-t", "yaml", "--yaml-indent", "4"], stdin=JS))
    add(_c("cli/hidden-expand-aliases", ["-f", "yaml", "-t", "yaml", "--expand-aliases"], stdin=YAML_ANCHOR))
    add(_c("cli/hidden-yaml-width", ["-f", "json", "-t", "yaml", "--yaml-width", "30"], stdin=JS))
    add(_c("cli/ext-yml-input", ["data.yml", "-t", "json"], files={"data.yml": YAMLX}))
    add(_c("cli/ext-json-input-yaml-out", ["t.json", "-t", "yaml"], files={"t.json": JS}))
    add(_c("cli/missing-output-format-err", ["-f", "json"], stdin=JS))
    add(_c("cli/missing-input-format-err", ["-t", "json"], stdin=JS))
    add(_c("cli/bad-input-format-err", ["-f", "xml", "-t", "json"], stdin=JS))
    add(_c("cli/bad-output-format-err", ["-f", "json", "-t", "xml"], stdin=JS))
    add(_c("cli/missing-file-err", ["-f", "json", "-t", "json", "nofile.json"]))
    add(_c("cli/empty-json-err", ["-f", "json", "-t", "json"], stdin=""))
    add(_c("cli/empty-yaml-null", ["-f", "yaml", "-t", "json"], stdin=""))
    add(_c("cli/empty-yaml-toml-err", ["-f", "yaml", "-t", "toml"], stdin=""))
    add(_c("cli/yaml-broken-err", ["-f", "yaml", "-t", "json"], stdin="a: [1"))
    add(_c("cli/python-bytes", ["in.cbor", "-t", "python"], files={"in.cbor": _b64file(CBOR_JS)}))
    return h


# --- случайные сборки ---------------------------------------------------

KEYS = ["alpha", "beta", "gamma", "name", "yes", "k-1", "k_2", "\u043a\u043b\u044e\u0447",
        "sp ace", "dot.key", "\u00e9", "tail"]
WORDS = ["plain", "multi\nline", "tab\tx", "\u0442\u0435\u043a\u0441\u0442", "a: b", "# hash",
         "quote\"d", "\u00e9t\u00e9", "0042", "yes", "", "x" * 40]


class Raw(str):
    """Текст, который в YAML выводится как есть (дата), в JSON не годится."""


def _scalar(r, allow_none):
    k = r.randrange(8 if allow_none else 7)
    if k == 0:
        return r.randrange(-1000, 100000)
    if k == 1:
        return round(r.uniform(-9, 9), 3)
    if k == 2:
        return r.random() < 0.5
    if k == 3:
        return r.choice(WORDS)
    if k == 4:
        return r.choice(WORDS) + " " + r.choice(WORDS)
    if k == 5:
        return "s" * r.randint(0, 150)
    if k == 6:
        return r.choice(WORDS)
    return None


def _obj(r, depth=0, allow_none=True):
    if depth >= 2 or r.random() < 0.3:
        return _scalar(r, allow_none)
    k = r.random()
    if k < 0.5:
        return {key: _obj(r, depth + 1, allow_none) for key in r.sample(KEYS, r.randint(1, 4))}
    if k < 0.8:
        return [_scalar(r, allow_none) for _ in range(r.randint(0, 4))]
    return [{key: _scalar(r, allow_none) for key in r.sample(KEYS, r.randint(1, 3))}
            for _ in range(r.randint(1, 3))]


def _no_none(v):
    if v is None:
        return "nil"
    if isinstance(v, dict):
        return {k: _no_none(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_no_none(x) for x in v]
    return v


def _ystr(v):
    if isinstance(v, Raw):
        return str(v)
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return "%.3f" % v
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_ystr(x) for x in v) + "]"
    return "{}"


def _yaml_block(obj, ind):
    pad = " " * ind
    lines = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = json.dumps(k, ensure_ascii=False)
            if isinstance(v, dict) and v or (isinstance(v, list) and v and any(isinstance(x, dict) for x in v)):
                lines.append(pad + key + ":")
                lines.extend(_yaml_block(v, ind + 2))
            elif isinstance(v, list) and v:
                lines.append(pad + key + ": " + _ystr(v))
            elif isinstance(v, dict):
                lines.append(pad + key + ": {}")
            else:
                lines.append(pad + key + ": " + _ystr(v))
    else:
        for item in obj:
            if isinstance(item, dict) and item:
                lines.append(pad + "-")
                lines.extend(_yaml_block(item, ind + 2))
            else:
                lines.append(pad + "- " + _ystr(item))
    return lines


def _to_yaml(obj):
    if isinstance(obj, dict) and obj:
        return "\n".join(_yaml_block(obj, 0)) + "\n"
    return _ystr(obj) + "\n"


_BARE = re.compile(r"[A-Za-z0-9_-]+")


def _tkey(k):
    return k if _BARE.fullmatch(k) else json.dumps(k, ensure_ascii=False)


def _tval(v):
    if isinstance(v, Raw):
        return str(v)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return "%.3f" % v
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_tval(x) for x in v) + "]"
    raise TypeError(type(v))


def _is_table_list(v):
    return isinstance(v, list) and v and all(isinstance(x, dict) for x in v)


def _to_toml(obj):
    lines = []

    def table(d, path):
        for k, v in d.items():
            if not isinstance(v, dict) and not _is_table_list(v):
                lines.append("%s = %s" % (_tkey(k), _tval(v)))
        for k, v in d.items():
            if isinstance(v, dict):
                lines.append("")
                lines.append("[" + ".".join(_tkey(x) for x in path + [k]) + "]")
                table(v, path + [k])
        for k, v in d.items():
            if _is_table_list(v):
                for item in v:
                    lines.append("")
                    lines.append("[[" + ".".join(_tkey(x) for x in path + [k]) + "]]")
                    table(item, path + [k])

    table(obj, [])
    return "\n".join(lines) + "\n"


STARLARK = ["len(data)", "sorted(data.keys())", "json.encode(data)",
            "{k.upper(): v for k, v in data.items()}"]


def _random_case(r, n):
    fmt = r.choice(["json", "yaml", "toml", "cbor", "msgpack", "yaml-1.1"])
    target = r.choice(["json", "yaml", "yaml-1.1", "yaml-1.2", "toml", "python", "cbor", "msgpack"])
    obj = _obj(r)
    if not isinstance(obj, dict):
        obj = {"v": obj}
    dated = fmt in ("yaml", "yaml-1.1") and r.random() < 0.15
    if dated:
        obj["when"] = Raw(r.choice(["2026-12-25", "2027-01-02"]))
        if target in ("cbor", "msgpack", "json"):
            target = "yaml"
    if target == "toml" or fmt == "toml":
        obj = _no_none(obj)
    if fmt == "json":
        text = json.dumps(obj, indent=r.choice([None, 2]), ensure_ascii=r.random() < 0.5)
    elif fmt in ("yaml", "yaml-1.1"):
        text = _to_yaml(obj)
    elif fmt == "toml":
        text = _to_toml(obj)
    else:
        text = None
    ext_input = r.random() < 0.3 and fmt in ("json", "yaml", "toml")
    binary = fmt in ("cbor", "msgpack")
    if binary:
        data = cbor(obj) if fmt == "cbor" else mp(obj)
    files = {}
    args = []
    kind_in = fmt
    if binary:
        name = "in.%s" % fmt
        files[name] = _b64file(data)
        args = ["-f", fmt, name] if r.random() < 0.5 else [name]
        stdin = None
    elif ext_input:
        name = "in.%s" % ("yml" if fmt == "yaml" and r.random() < 0.5 else fmt)
        files[name] = text
        args = [name]
        stdin = None
    else:
        args = ["-f", fmt]
        stdin = text
    if target in ("yaml", "yaml-1.1", "yaml-1.2"):
        target_name = target
    else:
        target_name = target
    args += ["-t", target_name]
    flags = []
    if target in ("json", "python", "toml", "yaml", "yaml-1.1", "yaml-1.2") and r.random() < 0.2:
        flags += ["--indent", str(r.choice([0, 2, 4]))]
    if r.random() < 0.1:
        flags += ["-s"]
    if r.random() < 0.08 and target == "json" and dated:
        flags += ["-k"]
    if target == "toml" and r.random() < 0.2:
        flags += ["--multiline", str(r.choice([2, 4, 1000]))]
    if target in ("yaml", "yaml-1.1", "yaml-1.2") and r.random() < 0.2:
        flags += ["--yaml-style", r.choice(["'", '"', "|", ">", ""])]
    if target in ("yaml", "yaml-1.1", "yaml-1.2") and r.random() < 0.1:
        flags += ["--width", r.choice(["20", "inf", "200"])]
    if r.random() < 0.05:
        flags += ["--max-values", "-1"]
    if r.random() < 0.05 and isinstance(obj, dict):
        flags += ["--wrap", "outer"]
    if target in ("json", "yaml", "python") and r.random() < 0.1:
        flags_star = ["--starlark", r.choice(STARLARK)]
        flags += flags_star
        kind_in += "+starlark"
    bad = False
    if r.random() < 0.05 and stdin is not None and fmt == "json":
        stdin = stdin[: max(1, len(stdin) // 2)]
        bad = True
    if r.random() < 0.02 and fmt in ("json", "yaml"):
        flags += ["--max-values", "1"]
        bad = True
    kind = "rnd/%s-to-%s" % (kind_in, target_name)
    if bad:
        kind += "/err"
    return _c(kind, flags + args, stdin=stdin, files=files)


def _shape(c):
    """Форма случая: буквы -> w, цифры -> 0. Случаи одной формы не плодим (памятка, раздел 3)."""
    def norm(s):
        return re.sub(r"\d", "0", re.sub(r"[^\W\d_]+", "w", s))
    return json.dumps([[norm(x) for x in c["args"]],
                       norm(c["stdin"]) if isinstance(c["stdin"], str) else None,
                       sorted((norm(k), norm(v) if isinstance(v, str) else "bin")
                              for k, v in c["files"].items())], ensure_ascii=False)


def _random(r, target=120):
    out, seen, shapes, n = [], set(), set(), 0
    while len(out) < target and n < 60000:
        n += 1
        c = _random_case(r, n)
        key = json.dumps(c, sort_keys=True, ensure_ascii=False)
        if key in seen or len(c["stdin"] or "") > 3000:
            continue
        if _shape(c) in shapes:
            continue
        seen.add(key)
        shapes.add(_shape(c))
        out.append(c)
    return out



# --- дополнения (круг доработки по покрытию) ------------------------------

def _extra():
    x = []
    add = x.append
    # разбор: ошибки формата и граничные значения
    add(_c("parse/json-trailing-err", ["-f", "json", "-t", "json"], stdin='{"a":1} x'))
    add(_c("parse/msgpack-str8-json", ["in.msgpack", "-t", "json"], files={"in.msgpack": _b64file(MP_STR8)}))
    add(_c("parse/cbor-half-json", ["in.cbor", "-t", "json"], files={"in.cbor": _b64file(CBOR_HALF)}))
    # --stringify: ключи bool, null, даты
    add(_c("str/yaml-bool-key-json-k", ["-f", "yaml", "-t", "json", "-k"], stdin="true: 1\nfalse: 2\n"))
    add(_c("str/yaml-null-key-json-k", ["-f", "yaml", "-t", "json", "-k"], stdin="null: 1\n"))
    add(_c("str/yaml-date-key-json-k", ["-f", "yaml", "-t", "json", "-k"], stdin="2026-12-25: x\n"))
    add(_c("str/yaml-datetime-key-json-k", ["-f", "yaml", "-t", "json", "-k"], stdin="2026-12-25 10:00:00: x\n"))
    add(_c("str/yaml-bool-key-json-err", ["-f", "yaml", "-t", "json"], stdin="true: 1\n"))
    add(_c("str/yaml-date-key-json-err", ["-f", "yaml", "-t", "json"], stdin="2026-12-25: x\n"))
    add(_c("str/yaml-bool-key-toml-k", ["-f", "yaml", "-t", "toml", "-k"], stdin="true: 1\n"))
    add(_c("str/toml-null-value-k", ["-f", "json", "-t", "toml", "-k"], stdin='{"a": null, "b": 1}'))
    # даты: MessagePack без часового пояса, TOML- и YAML-даты
    add(_c("date/yaml-aware-msgpack", ["-f", "yaml", "-t", "msgpack"], stdin="t: 2026-12-25T10:00:00+03:00\n"))
    add(_c("date/yaml-date-json-k", ["-f", "yaml", "-t", "json", "-k"], stdin=YAML_DATE))
    add(_c("date/toml-datetime-yaml", ["t.toml", "-t", "yaml"], files={"t.toml": "d = 2026-12-25T10:00:00Z\n"}))
    # YAML-теги и псевдонимы
    add(_c("tag/yaml-tag-json-yamltags", ["-f", "yaml", "-t", "json", "--yaml-tags"], stdin=YAML_TAG))
    add(_c("tag/yaml-seq-tag-json", ["-f", "yaml", "-t", "json", "--yaml-tags"], stdin="v: !custom [1, 2]\n"))
    add(_c("tag/yaml-map-tag-json", ["-f", "yaml", "-t", "json", "--yaml-tags"], stdin="v: !custom {a: 1}\n"))
    add(_c("tag/yaml-scalar-tag-yaml", ["-f", "yaml", "-t", "yaml"], stdin="v: !x 5\n"))
    add(_c("tag/json-envelope-yaml", ["-f", "json", "-t", "yaml", "--yaml-tags"], stdin='{"a": [{"!x": {"k": 1}}]}'))
    add(_c("tag/json-envelope-plain-yaml", ["-f", "json", "-t", "yaml"], stdin='{"!x": 1}'))
    add(_c("alias/yaml-expand", ["-f", "yaml", "-t", "yaml", "--expand-aliases"], stdin=YAML_ANCHOR))
    add(_c("alias/yaml-expand-long", ["-f", "yaml", "-t", "yaml", "--yaml-expand-aliases"], stdin=YAML_ANCHOR))
    add(_c("alias/yaml-keep", ["-f", "yaml", "-t", "yaml"], stdin=YAML_ANCHOR))
    add(_c("yaml/style-newline", ["-f", "json", "-t", "yaml", "--yaml-style-newline", "|"], stdin='{"a": "x\\ny"}'))
    add(_c("yaml/style-double", ["-f", "json", "-t", "yaml", "--yaml-style", '"'], stdin=JS))
    add(_c("yaml/starlark-bytes-err", ["-f", "json", "-t", "yaml", "--starlark", "result = remarshal.str_to_bytes('x')"], stdin=JS))
    # TOML: массивы с переносом, пустые значения
    add(_c("toml/multiline-arrays", ["-f", "json", "-t", "toml", "--multiline", "2"], stdin='{"a": [1, 2, 3], "b": {"c": ["x", "y"]}}'))
    add(_c("toml/sort-keys", ["-f", "json", "-t", "toml", "-s"], stdin='{"z": 1, "a": {"y": 2, "b": 3}}'))
    # Starlark: вспомогательные функции remarshal
    add(_c("sl/bytes-b64", ["-f", "json", "-t", "json", "--starlark", "result = remarshal.bytes_to_base64(remarshal.str_to_bytes('hi'))"], stdin=JS))
    add(_c("sl/bytes-roundtrip", ["-f", "json", "-t", "json", "--starlark", "result = remarshal.bytes_to_str(remarshal.str_to_bytes('h\u00e9llo', 'utf-8'), 'utf-8')"], stdin=JS))
    add(_c("sl/bytes-len", ["-f", "json", "-t", "json", "--starlark", "result = {'n': remarshal.bytes_len(remarshal.str_to_bytes('abc'))}"], stdin=JS))
    add(_c("sl/b64-to-bytes-msgpack", ["-f", "json", "-t", "msgpack", "--starlark", "result = remarshal.base64_to_bytes('aGk=')"], stdin=JS))
    add(_c("sl/datetime-iso-json", ["-f", "json", "-t", "json", "--starlark", "result = remarshal.datetime_to_iso(remarshal.iso_to_datetime('2026-12-25T10:00:00+00:00'))"], stdin=JS))
    add(_c("sl/iso-date-yaml", ["-f", "json", "-t", "yaml", "--starlark", "result = remarshal.iso_to_date('2026-12-25')"], stdin=JS))
    add(_c("sl/iso-time-yaml", ["-f", "json", "-t", "yaml", "--starlark", "result = remarshal.iso_to_time('10:30:00')"], stdin=JS))
    add(_c("sl/iso-date-k-json", ["-f", "json", "-t", "json", "-k", "--starlark", "result = remarshal.iso_to_date('2026-12-25')"], stdin=JS))
    add(_c("sl/b64-bad-err", ["-f", "json", "-t", "json", "--starlark", "result = remarshal.base64_to_bytes('!!!')"], stdin=JS))
    add(_c("sl/bytes-to-str-type-err", ["-f", "json", "-t", "json", "--starlark", "result = remarshal.bytes_to_str('x')"], stdin=JS))
    add(_c("sl/iso-date-bad-err", ["-f", "json", "-t", "json", "--starlark", "result = remarshal.iso_to_date('2026-13-40')"], stdin=JS))
    add(_c("sl/iso-time-bad-err", ["-f", "json", "-t", "json", "--starlark", "result = remarshal.iso_to_time('25:00')"], stdin=JS))
    add(_c("sl/time-cbor-err", ["-f", "json", "-t", "cbor", "--starlark", "result = remarshal.iso_to_time('10:00:00')"], stdin=JS))
    add(_c("sl/expression-valid", ["-f", "json", "-t", "json", "--starlark", "data['b']"], stdin=JS))
    add(_c("sl/file-valid", ["-f", "json", "-t", "json", "--starlark-file", "t.star"], stdin=JS, files={"t.star": "result = data['a']\n"}))
    # аргументы: форматы, входы, пределы
    add(_c("arg/input-flag-valid", ["-i", "in.json", "-t", "yaml"], files={"in.json": JS}))
    add(_c("arg/wrap-valid", ["-f", "json", "-t", "json", "--wrap", "k"], stdin=JS))
    return x


def cases():
    out, seen = [], set()
    for c in _hand() + _extra() + _random(random.Random(SEED)):
        key = json.dumps(c, sort_keys=True, ensure_ascii=False)
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out
