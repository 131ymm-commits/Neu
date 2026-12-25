"""Случаи для cfn-flip (ONION-01, раздел 3 памятки). Автор проверок.

Источник читан: gha_out/onion01_fetch/src/cfn-flip/cfn_flip/{__init__,main,yaml_dumper}.py,
cfn_clean/__init__.py, cfn_tools/{yaml_loader,yaml_dumper,json_encoder,odict}.py, README.md.
Не трогаю по документации: --help и --version (памятка запрещает); to_yaml/to_json и
cfn_literal_parser (в CLI не вызываются); конфигурация max_col_width через CFN_MAX_COL_WIDTH
(переменных окружения в случае нет); выходной файл OUTPUT (запись в файл запрещена).
Случаи с ошибкой разбора или опции — kind с "err".
"""

import json
import random

SEED = 20261225

TJ = {
    "AWSTemplateFormatVersion": "2010-09-09",
    "Description": "stack for tests",
    "Parameters": {"Env": {"Type": "String", "Default": "dev"}},
    "Conditions": {"IsProd": {"Fn::Equals": [{"Ref": "Env"}, "prod"]}},
    "Resources": {
        "Bucket": {
            "Type": "AWS::S3::Bucket",
            "Properties": {
                "BucketName": {"Fn::Sub": "${AWS::StackName}-bucket-${Env}"},
                "Tags": [{"Key": "env", "Value": {"Ref": "Env"}}],
            },
        },
        "Role": {
            "Type": "AWS::IAM::Role",
            "Properties": {
                "Arn": {"Fn::GetAtt": ["Bucket", "Arn"]},
                "Name": {"Fn::Join": ["-", [{"Ref": "Env"}, "role",
                                            {"Fn::Select": [0, {"Fn::Split": [",", "a,b"]}]}]]},
            },
        },
    },
    "Outputs": {"Name": {"Value": {"Fn::If": ["IsProd", {"Ref": "Bucket"},
                                              {"Ref": "AWS::NoValue"}]}}},
}
TJSON = json.dumps(TJ, indent=2)

TY = """AWSTemplateFormatVersion: "2010-09-09"
Description: stack for tests
Parameters:
  Env:
    Type: String
    Default: dev
Conditions:
  IsProd: !Equals [!Ref Env, prod]
Resources:
  Bucket:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: !Sub "${AWS::StackName}-bucket-${Env}"
      Tags:
        - Key: env
          Value: !Ref Env
  Role:
    Type: AWS::IAM::Role
    Properties:
      Arn: !GetAtt Bucket.Arn
      Name: !Join ["-", [!Ref Env, role, !Select [0, !Split [",", "a,b"]]]]
Outputs:
  Name:
    Value: !If [IsProd, !Ref Bucket, !Ref AWS::NoValue]
"""

JOIN_PLAIN = '{"Fn::Join": ["", ["a", "b", "c"]]}'
JOIN_REFS = '{"Fn::Join": ["/", [{"Ref": "AWS::Region"}, "x", {"Fn::GetAtt": ["Q", "Arn"]}]]}'
JOIN_PARAM = ('{"Fn::Join": ["", ["id-", {"Fn::Select": [1, ["a", "b"]]}, "-", '
              '{"Ref": "Env"}]]}')
JOIN_NOVALUE = ('{"Fn::Join": [",", [{"Ref": "A"}, {"Fn::If": ["C", "x", {"Ref": "AWS::NoValue"}]}]]}')
JOIN_NOT_LIST = '{"Fn::Join": ["-"]}'
JOIN_STR_PARTS = '{"Fn::Join": ["-", "just a string"]}'
JOIN_NUM = '{"Fn::Join": ["-", ["a", 5]]}'
JOIN_SAME = ('{"Fn::Join": ["", [{"Fn::Select": [0, ["p"]]}, "x", {"Fn::Select": [0, ["p"]]}]]}')
JOIN_DOLLAR = '{"Fn::Join": ["", ["cost ${Env} and ", {"Ref": "Env"}]]}'
JOIN_GETATT_LIST = '{"Fn::Join": ["", ["arn:", {"Fn::GetAtt": ["X", "Y", "Z"]}]]}'
JOIN_NESTED = ('{"Fn::Join": ["", [{"Fn::Join": ["", ["in", {"Ref": "A"}]]}, "-out"]]}')
JOIN_EMPTY = '{"Fn::Join": ["", []]}'

YAML_LONG = "lorem ipsum dolor sit amet " * 9


def _c(kind, args, stdin=None, files=None):
    return {"kind": kind, "args": list(args), "stdin": stdin, "files": dict(files or {})}


def _hand():
    h = []
    add = h.append
    # направления и выбор формата по умолчанию
    add(_c("flip/json-to-yaml", [], stdin=TJSON))
    add(_c("flip/yaml-to-json", [], stdin=TY))
    add(_c("flip/-y-json", ["-y"], stdin=TJSON))
    add(_c("flip/-j-yaml", ["-j"], stdin=TY))
    add(_c("flip/-y-on-yaml-err", ["-y"], stdin=TY))
    add(_c("flip/-j-on-json", ["-j"], stdin=TJSON))
    add(_c("flip/-i-json", ["-i", "json"], stdin=TJSON))
    add(_c("flip/-i-yaml", ["-i", "yaml"], stdin=TY))
    add(_c("flip/-i-json-on-yaml-err", ["-i", "json"], stdin=TY))
    add(_c("flip/-i-yaml-on-json", ["-i", "yaml"], stdin=TJSON))
    add(_c("flip/-o-json-on-yaml", ["-o", "json"], stdin=TY))
    add(_c("flip/-o-yaml-on-json", ["-o", "yaml"], stdin=TJSON))
    add(_c("flip/-o-yaml-on-yaml-err", ["-o", "yaml"], stdin=TY))
    add(_c("flip/-o-json-n", ["-o", "json", "-n"], stdin=TJSON))
    add(_c("flip/-o-json-n-on-yaml-err", ["-o", "json", "-n"], stdin=TY))
    add(_c("flip/-o-xml-err", ["-o", "xml"], stdin=TJSON))
    add(_c("flip/-i-xml-err", ["-i", "xml"], stdin=TJSON))
    add(_c("flip/-i-missing-value-err", ["--input"], stdin=TJSON))
    add(_c("flip/unknown-option-err", ["-x"], stdin=TJSON))
    add(_c("flip/n-json", ["-n"], stdin=TJSON))
    add(_c("flip/n-yaml", ["-n"], stdin=TY))
    add(_c("flip/n-j", ["-n", "-j"], stdin=TJSON))
    add(_c("flip/n-y-yaml", ["-n", "-y"], stdin=TY))
    add(_c("flip/n-y-json-as-yaml", ["-n", "-y"], stdin=TJSON))
    add(_c("flip/j-then-y-last-wins", ["-j", "-y"], stdin=TJSON))
    add(_c("flip/y-then-j-last-wins", ["-y", "-j"], stdin=TY))
    add(_c("flip/repeated-clean", ["-c", "-c"], stdin=TJSON))
    # функции: очистка, длинная форма
    add(_c("clean/json-to-yaml", ["-c"], stdin=TJSON))
    add(_c("clean/yaml-to-json", ["-c"], stdin=TY))
    add(_c("long/json-to-yaml", ["-l"], stdin=TJSON))
    add(_c("long/yaml-to-json", ["-l"], stdin=TY))
    add(_c("clean-long/json", ["-c", "-l"], stdin=TJSON))
    add(_c("clean-long/yaml-to-json", ["-l", "-c", "-j"], stdin=TY))
    add(_c("clean-no-flip/json", ["-c", "-n"], stdin=TJSON))
    add(_c("long-no-flip/json", ["-l", "-n"], stdin=TJSON))
    add(_c("clean-o-json/yaml", ["-c", "-o", "json"], stdin=TY))
    add(_c("clean/join-plain", ["-c"], stdin=JOIN_PLAIN))
    add(_c("clean/join-refs", ["-c"], stdin=JOIN_REFS))
    add(_c("clean/join-params", ["-c"], stdin=JOIN_PARAM))
    add(_c("clean/join-novalue-kept", ["-c"], stdin=JOIN_NOVALUE))
    add(_c("clean/join-not-list-kept", ["-c"], stdin=JOIN_NOT_LIST))
    add(_c("clean/join-string-parts", ["-c"], stdin=JOIN_STR_PARTS))
    add(_c("clean/join-number-kept", ["-c"], stdin=JOIN_NUM))
    add(_c("clean/join-same-param", ["-c"], stdin=JOIN_SAME))
    add(_c("clean/join-dollar", ["-c"], stdin=JOIN_DOLLAR))
    add(_c("clean/join-getatt-list", ["-c"], stdin=JOIN_GETATT_LIST))
    add(_c("clean/join-nested", ["-c"], stdin=JOIN_NESTED))
    add(_c("clean/join-empty", ["-c"], stdin=JOIN_EMPTY))
    add(_c("clean/join-yaml-json", ["-c", "-j"], stdin='a: !Join ["", [!Ref X, "y"]]\n'))
    # строки и скаляры
    add(_c("scalar/multiline-double-quote", [], stdin='{"a": "x\\ny"}'))
    add(_c("scalar/multiline-literal-10", [], stdin=json.dumps({"a": "\n".join("l%d" % i for i in range(11))})))
    add(_c("scalar/multiline-literal-clean", ["-c"], stdin=json.dumps({"a": "one\ntwo"})))
    add(_c("scalar/long-folded", [], stdin=json.dumps({"a": YAML_LONG * 3})))
    add(_c("scalar/long-line-json", [], stdin=json.dumps({"a": "w" * 210})))
    add(_c("scalar/leading-zero-quoted", [], stdin='{"a": "0123"}'))
    add(_c("scalar/account-quoted", [], stdin='{"AccountId": "012345678901"}'))
    add(_c("scalar/cr-newline", [], stdin='{"a": "a\\r\\nb"}'))
    add(_c("scalar/unicode-yaml", [], stdin=json.dumps({"ключ": "Привет, мир"}, ensure_ascii=True)))
    add(_c("scalar/unicode-escape-json", [], stdin='{"a": "\\u00e9t\\u00e9"}'))
    add(_c("scalar/nan-yaml", [], stdin='{"a": NaN}'))
    add(_c("scalar/bigint", [], stdin='{"a": 12345678901234567890123}'))
    add(_c("scalar/float-exp", [], stdin='{"a": 1e3, "b": -0.0}'))
    add(_c("scalar/yaml-date-json", ["-j"], stdin="d: 2026-12-25\n"))
    add(_c("scalar/yaml-timestamp-json", ["-j"], stdin="t: 2026-12-25 10:00:00\n"))
    add(_c("scalar/yaml-sexagesimal-json", ["-j"], stdin="t: 10:30:00\n"))
    add(_c("scalar/yaml-null-key-json", ["-j"], stdin="~: x\n"))
    add(_c("scalar/yaml-bool-key-json", ["-j"], stdin="true: x\n"))
    add(_c("scalar/yaml-int-key-json", ["-j"], stdin="1: x\n"))
    add(_c("scalar/yaml-date-key-err", ["-j"], stdin="2026-12-25: x\n"))
    add(_c("scalar/yaml-binary-json-err", ["-j"], stdin="b: !!binary aGVsbG8=\n"))
    add(_c("scalar/yaml-binary-keep", ["-n", "-y"], stdin="b: !!binary aGVsbG8=\n"))
    add(_c("scalar/yaml-set-keep", ["-n", "-y"], stdin="s: !!set\n  a: null\n"))
    add(_c("scalar/yaml-omap-json", ["-j"], stdin="o: !!omap\n  - a: 1\n  - b: 2\n"))
    add(_c("scalar/yaml-python-tag-err", [], stdin="p: !!python/tuple [1, 2]\n"))
    add(_c("scalar/yaml-multidoc-err", [], stdin="a: 1\n---\na: 2\n"))
    add(_c("scalar/empty-default", [], stdin=""))
    add(_c("scalar/empty-json", ["-j"], stdin=""))
    add(_c("scalar/empty-i-json-err", ["-i", "json"], stdin=""))
    add(_c("scalar/json-broken-err", [], stdin="{"))
    add(_c("scalar/yaml-broken-err", [], stdin="a: [1"))
    add(_c("scalar/json-empty-containers", [], stdin='{"a": {}, "b": [], "c": [[]]}'))
    add(_c("scalar/json-duplicate-keys", ["-j"], stdin='{"a": 1, "a": 2}'))
    add(_c("scalar/json-spaces-key", [], stdin='{"a b": {"c d": 1}}'))
    add(_c("scalar/json-string-ref-text", [], stdin='{"a": "!Ref X", "b": "Fn::Sub"}'))
    add(_c("scalar/json-ref-with-extra-key", [], stdin='{"Ref": "X", "Other": 1}'))
    add(_c("scalar/json-join-not-list", [], stdin='{"Fn::Join": 5}'))
    # теги
    add(_c("tag/unknown-scalar", [], stdin="x: !Foo bar\n"))
    add(_c("tag/unknown-mapping", [], stdin="x: !Foo {a: 1}\n"))
    add(_c("tag/getatt-no-dot", [], stdin="x: !GetAtt A\n"))
    add(_c("tag/getatt-list", [], stdin='x: !GetAtt ["A", "B"]\n'))
    add(_c("tag/condition", [], stdin="x: !Condition Foo\n"))
    add(_c("tag/base64-select", [], stdin="x: !Base64 abc\ny: !Select [0, a]\n"))
    add(_c("tag/sub-mapping", [], stdin="x: !Sub {a: b}\n"))
    add(_c("tag/anchor-merge", [], stdin="a: &x {k: 1}\nb: *x\nc:\n  <<: *x\n  z: 2\n"))
    add(_c("tag/anchor-merge-clean", ["-c"], stdin="a: &x {k: 1}\nb: *x\n"))
    # файлы и имена входа
    add(_c("file/json", ["t.json"], files={"t.json": TJSON}))
    add(_c("file/yaml", ["t.yaml"], files={"t.yaml": TY}))
    add(_c("file/yml", ["t.yml"], files={"t.yml": TY}))
    add(_c("file/template-guess", ["t.template"], files={"t.template": TY}))
    add(_c("file/txt-guess-json", ["t.txt"], files={"t.txt": TJSON}))
    add(_c("file/override-yaml-on-json-name", ["-i", "yaml", "t.json"], files={"t.json": TY}))
    add(_c("file/dash-output-stdout", ["t.json", "-"], files={"t.json": TJSON}))
    add(_c("file/dash-input-stdin", ["-"], stdin=TJSON, files={"t.json": TY}))
    add(_c("file/missing-err", ["missing.json"]))
    add(_c("file/broken-yaml-err", ["t.yaml"], files={"t.yaml": "a: [1"}))
    add(_c("file/-y-on-empty-list", ["-y", "t.json"], files={"t.json": "[]"}))
    add(_c("file/clean-long-yaml", ["-c", "-l", "t.yaml"], files={"t.yaml": TY}))
    return h


# --- случайные сборки ---------------------------------------------------

WORDS = ["alpha", "beta", "\u0433\u0430\u043c\u043c\u0430", "x y", "colon: here", "hash # no",
         'quote"d', "tab\tx", "\u00e9t\u00e9", "0042", "yes", "AWS::Region", "!bang"]
NAMES = ["Env", "Bucket", "Role", "AWS::Region", "AWS::NoValue", "Q"]
KEYS = ["Type", "Properties", "Name", "Value", "Tags", "Arn", "Key", "Default", "a b", "k-1", "\u043a"]


class Raw(str):
    """Текст, который в YAML выводится как есть (дата, время), в JSON не годится."""


def _scalar(r):
    k = r.randrange(11)
    if k == 0:
        return r.randrange(-100, 100000)
    if k == 1:
        return round(r.uniform(-5, 5), 2)
    if k == 2:
        return r.random() < 0.5
    if k == 3:
        return None
    if k == 4:
        return r.choice(WORDS)
    if k == 5:
        return "\n".join(r.choice(WORDS) for _ in range(r.randint(2, 4)))
    if k == 6:
        return "w" * r.randint(190, 230)
    if k == 7:
        return "0" + str(r.randrange(10 ** 6, 10 ** 8))
    if k == 8:
        return r.choice(["2026-12-25", "2027-01-02"])
    if k == 9:
        return "\u0442\u0435\u043a\u0441\u0442 " + r.choice(WORDS)
    return r.choice(WORDS)


def _intrinsic(r, depth):
    k = r.randrange(10)
    if k == 0:
        return {"Ref": r.choice(NAMES)}
    if k == 1:
        return {"Fn::Sub": "pre-${%s}-post" % r.choice(NAMES)}
    if k == 2:
        return {"Fn::GetAtt": r.choice(["Bucket.Arn", "Q.Arn", "A"])}
    if k == 3:
        return {"Fn::GetAtt": ["Bucket", "Arn"]}
    if k == 4:
        return {"Fn::Join": [r.choice(["-", "", "/"]), [
            {"Ref": r.choice(NAMES)}, r.choice(WORDS), {"Fn::GetAtt": ["Q", "Arn"]}][:r.randint(1, 3)]]}
    if k == 5:
        return {"Fn::If": ["IsProd", _value(r, depth + 1), {"Ref": "AWS::NoValue"}]}
    if k == 6:
        return {"Fn::Select": [0, ["a", "b"]]}
    if k == 7:
        return {"Fn::Split": [",", "a,b,c"]}
    if k == 8:
        return {"Fn::Equals": [{"Ref": "Env"}, r.choice(WORDS)]}
    return {"Condition": r.choice(NAMES)}


def _value(r, depth):
    if depth >= 3 or r.random() < 0.4:
        if r.random() < 0.15:
            return _intrinsic(r, depth)
        return _scalar(r)
    if r.random() < 0.5:
        keys = r.sample(KEYS, r.randint(1, 4))
        return {k: _value(r, depth + 1) for k in keys}
    return [_value(r, depth + 1) for _ in range(r.randint(1, 4))]


def _dump_json(obj, r):
    return json.dumps(obj, indent=r.choice([None, 2, 4]), ensure_ascii=r.random() < 0.5)


def _tag_name(key):
    if key in ("Ref", "Condition"):
        return key
    if key.startswith("Fn::"):
        return key[4:]
    return None


def _is_tag_dict(v):
    return isinstance(v, dict) and len(v) == 1 and _tag_name(next(iter(v))) is not None


def _flow(v):
    if isinstance(v, Raw):
        return str(v)
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return "%.2f" % v
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(_flow(x) for x in v) + "]"
    if _is_tag_dict(v):
        key = next(iter(v))
        return "!" + _tag_name(key) + " " + _flow(v[key])
    return "{" + ", ".join(json.dumps(k, ensure_ascii=False) + ": " + _flow(x)
                           for k, x in v.items()) + "}"


def _plain_block(v):
    return (isinstance(v, dict) and v and not _is_tag_dict(v)) or (isinstance(v, list) and v)


def _block(obj, ind):
    pad = " " * ind
    lines = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = json.dumps(k, ensure_ascii=False)
            if _plain_block(v):
                lines.append(pad + key + ":")
                lines.extend(_block(v, ind + 2))
            else:
                lines.append(pad + key + ": " + _flow(v))
    else:
        for item in obj:
            if _plain_block(item):
                lines.append(pad + "-")
                lines.extend(_block(item, ind + 2))
            else:
                lines.append(pad + "- " + _flow(item))
    return lines


def _to_yaml(obj):
    if _plain_block(obj):
        return "\n".join(_block(obj, 0)) + "\n"
    return _flow(obj) + "\n"


def _has_raw(v):
    if isinstance(v, Raw):
        return True
    if isinstance(v, dict):
        return any(_has_raw(x) for x in v.values())
    if isinstance(v, list):
        return any(_has_raw(x) for x in v)
    return False


def _random_case(r, n):
    obj = {"Description": "t%d" % n, "Resources": _value(r, 0)}
    if r.random() < 0.3:
        obj["Outputs"] = {"O": {"Value": _value(r, 1)}}
    with_raw = r.random() < 0.15
    if with_raw:
        obj["Stamp"] = Raw(r.choice(["2026-12-25", "2026-12-25 10:00:00", "10:30:00"]))
    json_text = _dump_json(obj, r) if not _has_raw(obj) else None
    yaml_text = _to_yaml(obj)
    mode = r.random()
    if mode < 0.22 and json_text is not None:
        return _c("rnd/json-default", [], stdin=json_text)
    if mode < 0.42:
        return _c("rnd/yaml-to-json", ["-j"], stdin=yaml_text)
    if mode < 0.50 and json_text is not None:
        return _c("rnd/json-y", ["-y"], stdin=json_text)
    if mode < 0.60 and json_text is not None:
        return _c("rnd/json-clean", ["-c"], stdin=json_text)
    if mode < 0.66 and json_text is not None:
        return _c("rnd/json-clean-long", ["-c", "-l"], stdin=json_text)
    if mode < 0.72:
        return _c("rnd/yaml-clean-json", ["-c", "-j"], stdin=yaml_text)
    if mode < 0.78 and json_text is not None:
        return _c("rnd/file-json", ["t.json"], files={"t.json": json_text})
    if mode < 0.83:
        return _c("rnd/file-template-guess", ["t.template"], files={"t.template": yaml_text})
    if mode < 0.88 and json_text is not None:
        return _c("rnd/json-no-flip", ["-n"], stdin=json_text)
    if mode < 0.93:
        return _c("rnd/yaml-no-flip-y", ["-n", "-y"], stdin=yaml_text)
    if mode < 0.97:
        return _c("rnd/long-yaml", ["-l"], stdin=yaml_text)
    cut = max(1, len(yaml_text) // 2)
    return _c("rnd/yaml-broken/err", ["-j"], stdin=yaml_text[:cut] + "\n  [")


def _random(r, target=120):
    out, seen, n = [], set(), 0
    while len(out) < target and n < 20000:
        n += 1
        c = _random_case(r, n)
        key = json.dumps(c, sort_keys=True, ensure_ascii=False)
        if key in seen or len(c["stdin"] or "") > 3500:
            continue
        seen.add(key)
        out.append(c)
    return out



# --- дополнения (круг доработки по покрытию) ------------------------------

def _extra():
    x = []
    add = x.append
    # очистка Fn::Join: все ветки convert_join
    add(_c("join/string-parts", ["-c"], stdin='{"a": {"Fn::Join": ["-", "abc"]}}'))
    add(_c("join/nonlist-ref", ["-c"], stdin='{"a": {"Fn::Join": ["", {"Ref": "X"}]}}'))
    add(_c("join/bad-shape", ["-c"], stdin='{"a": {"Fn::Join": ["", "a", "b"]}}'))
    add(_c("join/getatt", ["-c"], stdin='{"a": {"Fn::Join": ["", [{"Fn::GetAtt": ["Db", "Endpoint"]}, ":5432"]]}}'))
    add(_c("join/getatt-list", ["-c"], stdin='{"a": {"Fn::GetAtt": ["Db", "Endpoint.Address"]}}'))
    add(_c("join/nested-select", ["-c"], stdin='{"a": {"Fn::Join": ["/", [{"Ref": "Bucket"}, {"Fn::Select": [0, {"Fn::GetAZs": ""}]}, "x"]]}}'))
    add(_c("join/novalue-refuse", ["-c"], stdin='{"a": {"Fn::Join": ["", [{"Fn::If": ["c", "x", {"Ref": "AWS::NoValue"}]}, {"Fn::If": ["d", "y", {"Ref": "AWS::NoValue"}]}]]}}'))
    add(_c("join/novalue-single", ["-c"], stdin='{"a": {"Fn::Join": ["", [{"Fn::If": ["c", "x", {"Ref": "AWS::NoValue"}]}]]}}'))
    add(_c("join/number-part", ["-c"], stdin='{"a": {"Fn::Join": ["", [1, "x"]]}}'))
    add(_c("join/refs-only", ["-c"], stdin='{"a": {"Fn::Join": ["", [{"Ref": "A"}, {"Ref": "B"}]]}}'))
    add(_c("join/dollar-literal", ["-c"], stdin='{"a": {"Fn::Join": ["", ["${x}", {"Ref": "A"}]]}}'))
    add(_c("join/param-reuse", ["-c"], stdin='{"a": {"Fn::Join": ["", [{"Fn::Select": [0, {"Ref": "L"}]}, "-", {"Fn::Select": [0, {"Ref": "L"}]}]]}}'))
    add(_c("join/plain-two", ["-c"], stdin='{"a": {"Fn::Join": ["", ["a", "b"]]}}'))
    add(_c("join/one-elem", ["-c"], stdin='{"a": {"Fn::Join": ["", ["q"]]}}'))
    add(_c("join/in-list", ["-c"], stdin='{"a": [{"Fn::Join": ["-", ["a", {"Ref": "B"}]]}, {"Fn::Join": ["x"]}]}'))
    add(_c("join/userdata-base64", ["-c"], stdin='{"Resources": {"I": {"Type": "AWS::EC2::Instance", "Properties": {"UserData": {"Fn::Base64": {"Fn::Join": ["", ["#!/bin/bash\\n", "echo ", {"Ref": "Name"}, "\\n"]]}}}}}}'))
    add(_c("join/userdata-long-lines", ["-c"], stdin='{"Resources": {"I": {"Type": "AWS::EC2::Instance", "Properties": {"UserData": "' + "#!/bin/bash\\n" * 12 + '"}}}}'))
    add(_c("join/long-json-no-clean", [], stdin='{"Resources": {"I": {"Properties": {"UserData": {"Fn::Join": ["", ["' + "x" * 200 + '", {"Ref": "A"}]]}}}}}'))
    # строки: стиль |, >, '
    add(_c("str/ten-newlines-pipe", [], stdin='{"a": "' + "\\n".join("line %d" % i for i in range(11)) + '"}'))
    add(_c("str/nine-newlines-plain", [], stdin='{"a": "' + "\\n".join("line %d" % i for i in range(10)) + '"}'))
    add(_c("str/long-folded", [], stdin='{"a": "' + ("word " * 60).strip() + '"}'))
    add(_c("str/leading-zero-quoted", [], stdin='{"a": "0123", "b": "012345678901"}'))
    add(_c("str/newline-short", [], stdin='{"a": "a\\nb"}'))
    # Sub, Transform, условия, все виды тегов
    add(_c("sub/dict-form-clean", ["-c"], stdin='{"a": {"Fn::Sub": ["${A}-${B}", {"A": {"Ref": "X"}, "B": "y"}]}}'))
    add(_c("sub/string-form", [], stdin='{"a": {"Fn::Sub": "x${Y}"}}'))
    add(_c("transform/dict-value", [], stdin='{"a": {"Fn::Transform": {"Name": "AWS::Include", "Parameters": {"Location": "s3://b/k"}}}}'))
    add(_c("transform/dict-value-long", ["-l"], stdin='{"a": {"Fn::Transform": {"Name": "AWS::Include", "Parameters": {"Location": "s3://b/k"}}}}'))
    conds = ('{"Conditions": {"IsProd": {"Fn::Equals": [{"Ref": "Env"}, "prod"]}, '
             '"Both": {"Fn::And": [{"Condition": "IsProd"}, {"Fn::Not": [{"Condition": "IsProd"}]}]}, '
             '"Either": {"Fn::Or": [{"Condition": "IsProd"}, {"Fn::Equals": ["a", "b"]}]}}, '
             '"Resources": {"R": {"Type": "AWS::S3::Bucket", "Condition": "IsProd", "Properties": '
             '{"BucketName": {"Fn::Join": ["-", [{"Ref": "AWS::StackName"}, "bucket"]]}, '
             '"Tags": {"Fn::If": ["Both", {"Ref": "AWS::NoValue"}, "x"]}}}}}')
    add(_c("cond/clean-yaml", ["-c"], stdin=conds))
    add(_c("cond/long-clean-yaml", ["-c", "-l"], stdin=conds))
    add(_c("cond/plain-yaml", [], stdin=conds))
    tags = ('{"A": {"Ref": "X"}, "B": {"Condition": "C"}, "C": {"Fn::Split": [",", "a,b"]}, '
            '"D": {"Fn::FindInMap": ["M", "k", "v"]}, "E": {"Fn::Cidr": ["10.0.0.0/16", 4, 8]}, '
            '"F": {"Fn::ImportValue": "exp"}, "G": {"Fn::GetAZs": ""}, "H": {"Fn::Base64": "x"}, '
            '"I": {"Fn::GetAtt": ["a", "b"]}, "J": {"Fn::ToJsonString": {"a": 1}}, '
            '"K": {"Fn::Select": [0, {"Fn::Split": [",", "a,b"]}]}}')
    add(_c("tags/all-plain", [], stdin=tags))
    add(_c("tags/all-long", ["-l"], stdin=tags))
    add(_c("tags/all-noflip-clean", ["-n", "-c"], stdin=tags))
    # YAML на входе: помеченные отображения и последовательности
    add(_c("yaml/tag-mapping-json", ["-j"], stdin="Value: !Sub\n  a: b\nRef: !Ref X\n"))
    add(_c("yaml/tag-mapping-auto", [], stdin="Value: !Sub {a: 1}\n"))
    add(_c("yaml/join-noflip-clean", ["-n", "-c"], stdin="a: !Join ['', [!Ref X, 'y']]\nb: !Join ['-', 'z']\n"))
    add(_c("yaml/join-input-json", ["-j", "-c"], stdin="a: !Join ['', [!Ref X, 'y']]\n"))
    # режимы: явный формат, без переворота
    add(_c("mode/no-flip-json", ["-n", "-j"], stdin='{"a": {"Ref": "X"}}'))
    add(_c("mode/input-json-output-yaml", ["-i", "json", "-o", "yaml"], stdin='{"a": 1}'))
    add(_c("mode/input-yaml-output-json", ["-i", "yaml", "-o", "json", "-c"], stdin="a: !Ref X\n"))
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
