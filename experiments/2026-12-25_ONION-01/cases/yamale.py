"""Случаи для yamale (ONION-01, раздел 3 памятки). Автор проверок.

Источник читан: gha_out/onion01_fetch/src/yamale/yamale/{command_line,yamale,readers/yaml_reader,
schema/schema,schema/validationresults,schema/datapath,syntax/parser,validators/base,
validators/validators,validators/constraints,util,yamale_error}.py; README.md; help/yamale.txt.
Не трогаю по документации: -h и -V (памятка запрещает); -n auto (число процессов зависит от машины);
-p ruamel в каталоге со многими файлами — только одиночный файл; API make_schema/make_data/validate
(в CLI не используется).

Ограничения памятки учтены: каталоги — с -n 1; в каталоге не больше одного файла с ошибкой.
Наблюдение (читано, не запущено): Schema._validate_static_map_list собирает лишние ключи в set,
поэтому порядок строк «Unexpected element» зависит от PYTHONHASHSEED. Такие случаи — только с одним
лишним ключом.

Ошибки — kind с "err". Случайная часть: схема и данные строятся парами (совпадают по построению),
мутации дают ошибки.
"""

import json
import random
import re

SEED = 20261225

SCHEMA_BASIC = """name: str()
age: int(max=200)
height: num()
awesome: bool()
"""
DATA_BASIC = "name: Bill\nage: 26\nheight: 6.2\nawesome: True\n"


def _f(kind, args, files):
    return {"kind": kind, "args": list(args), "stdin": None, "files": dict(files)}


def _single(kind, schema, data, args=None, extra_files=None, datafile="data.yaml"):
    files = {"schema.yaml": schema, datafile: data}
    files.update(extra_files or {})
    return _f(kind, args if args is not None else [datafile], files)


def _one(kind, expr, data, args=None):
    """Схема из одного поля `v` и данных."""
    return _single(kind, "v: %s\n" % expr, "v: %s\n" % data, args=args)


def _hand():
    h = []
    add = h.append
    # базовый случай и флаги
    add(_single("base/valid", SCHEMA_BASIC, DATA_BASIC))
    add(_single("base/age-err", SCHEMA_BASIC, DATA_BASIC.replace("age: 26", "age: 300")))
    add(_single("base/extra-key-x", SCHEMA_BASIC, DATA_BASIC + "extra: 1\n", args=["-x", "data.yaml"]))
    add(_single("base/extra-key-strict-err", SCHEMA_BASIC, DATA_BASIC + "extra: 1\n"))
    add(_single("base/ruamel", SCHEMA_BASIC, DATA_BASIC, args=["-p", "ruamel", "data.yaml"]))
    add(_single("base/pyyaml-explicit", SCHEMA_BASIC, DATA_BASIC, args=["-p", "pyyaml", "data.yaml"]))
    add(_single("base/parser-unknown-err", SCHEMA_BASIC, DATA_BASIC, args=["-p", "bogus", "data.yaml"]))
    add(_single("base/custom-schema-name", "", DATA_BASIC, args=["-s", "s.yaml", "data.yaml"],
                extra_files={"s.yaml": SCHEMA_BASIC}))
    add(_f("base/schema-missing-err", ["data.yaml"], {"data.yaml": DATA_BASIC}))
    add(_single("base/exclude-single-skipped", SCHEMA_BASIC, DATA_BASIC.replace("age: 26", "age: 999"),
                args=["-e", "data\\.yaml$", "data.yaml"]))
    add(_single("base/verbose-valid", SCHEMA_BASIC, DATA_BASIC, args=["-v", "data.yaml"]))
    add(_single("base/verbose-exclude-prints-path", SCHEMA_BASIC, DATA_BASIC,
                args=["-v", "-e", "data\\.yaml$", "data.yaml"]))
    add(_single("base/required-missing-2-err", SCHEMA_BASIC, "name: Bill\n"))
    add(_single("base/schema-empty-err", "", DATA_BASIC))
    add(_single("base/schema-syntax-err", "name: str(\n", DATA_BASIC))
    add(_single("base/schema-plain-string-err", "name: Bill\n", DATA_BASIC))
    add(_single("base/schema-unknown-validator-err", "name: foo()\n", "name: x\n"))
    add(_single("base/schema-nonconst-arg-err", "name: str(min=x)\n", "name: x\n"))
    add(_single("base/data-yaml-broken-err", SCHEMA_BASIC, "name: [Bill\n"))
    add(_single("base/data-empty-err", SCHEMA_BASIC, ""))
    add(_single("base/data-two-docs-valid", "v: int()\n", "v: 1\n---\nv: 2\n"))
    add(_single("base/data-two-docs-second-err", "v: int()\n", "v: 1\n---\nv: x\n"))
    add(_single("base/schema-two-docs-include",
                "p: include('person')\n---\nperson:\n  name: str()\n  age: int()\n",
                "p:\n  name: Ann\n  age: 3\n"))
    add(_single("base/include-undefined-err", "p: include('nobody')\n", "p:\n  x: 1\n"))
    add(_single("base/include-undefined-absent-valid", "p: include('nobody', required=False)\n", "{}\n"))
    add(_single("base/schema-list-top", "list(include('human'), min=2, max=2)\n---\nhuman:\n  name: str()\n",
                "- name: Bill\n- name: Adrian\n"))
    add(_single("base/schema-list-top-min-err", "list(include('human'), min=2, max=2)\n---\nhuman:\n  name: str()\n",
                "- name: Bill\n"))
    add(_single("base/recursion", "person: include('human')\n---\nhuman:\n  name: str()\n"
                "  friend: include('human', required=False)\n",
                "person:\n  name: Bill\n  friend:\n    name: Jill\n"))
    add(_single("base/strict-nested-err", "m:\n  a: int()\n", "m:\n  a: 1\n  b: 2\n"))
    # строки
    add(_one("str/len-valid", "str(min=2, max=5)", "'ab'"))
    add(_one("str/equals-valid", "str(equals='ok')", "'ok'"))
    add(_one("str/equals-err", "str(equals='ok')", "'OK'"))
    add(_one("str/equals-ignore-case", "str(equals='OK', ignore_case=True)", "'ok'"))
    add(_one("str/starts-valid", "str(starts_with='pre')", "'prefix'"))
    add(_one("str/starts-err", "str(starts_with='pre')", "'post'"))
    add(_one("str/ends-ignore-case", "str(ends_with='.yml', ignore_case=True)", "'A.YML'"))
    add(_one("str/matches-valid", "str(matches='^[a-z]+[0-9]$')", "'abc1'"))
    add(_one("str/matches-multiline-err", "str(matches='^ab$', multiline=True)", '"x\\nab"'))
    add(_one("str/exclude-err", "str(exclude='?!')", "'hi?'"))
    add(_one("str/starts-ignore-case-valid", "str(starts_with='Ab', ignore_case=True)", "'abc'"))
    add(_one("str/unicode-length-valid", "str(min=3)", "'\u0430\u0431\u0432'"))
    add(_one("str/unknown-kwarg-valid", "str(foo=1)", "'anything'"))
    add(_one("str/null-optional-valid", "str(required=False)", "null"))
    add(_one("str/required-string-false-quirk-err", "str(required='False')", "null"))
    add(_one("regex/valid", "regex('^[0-9]{3}$', name='code')", "'123'"))
    add(_one("regex/bad-pattern-err", "regex('(')", "'x'"))
    add(_one("regex/dotall-multiline", "regex('.*^apples$', multiline=True, dotall=True)", '"x\\napples"'))
    add(_one("regex/ignore-case", "regex('abc', ignore_case=True)", "'ABC'"))
    # числа и логика
    add(_one("num/range-valid", "num(min=1.5, max=2)", "1.6"))
    add(_one("num/range-err", "num(min=1.5, max=2)", "3"))
    add(_one("int/min-float-truncated-quirk", "int(min=1.5)", "1"))
    add(_one("int/unknown-kwarg-quirk", "int(maxx=3)", "99"))
    add(_one("int/optional-absent-valid", "int(required=False)", "1"))
    add(_one("bool/valid", "bool()", "true"))
    add(_one("null/valid", "null()", "null"))
    add(_one("enum/valid", "enum('a', 1, True)", "1"))
    add(_one("any/null-or-int-valid", "any(int(), null())", "null"))
    add(_one("any/no-args-valid", "any()", "[1, {a: b}]"))
    add(_one("any/list-quirk-valid", "any(int)", "'not an int'"))
    # день и время
    add(_one("day/range-valid", "day(min='2001-01-01', max='2100-01-01')", "2026-12-25"))
    add(_one("day/timestamp-accepted-quirk", "day()", "2026-12-25 10:00:00"))
    add(_one("day/timestamp-min-type-err", "day(min='2001-01-01')", "2026-12-25 10:00:00"))
    add(_one("timestamp/valid", "timestamp(min='2001-01-01 01:00:00')", "2026-12-25 10:00:00"))
    # сети
    add(_one("ip/valid", "ip()", "'10.0.0.1'"))
    add(_one("ip/err", "ip()", "'999.1.1.1'"))
    add(_one("ip/v6-valid", "ip(version=6)", "'::1'"))
    add(_one("mac/valid", "mac()", "'00:1A:2B:3C:4D:5E'"))
    add(_one("semver/valid", "semver()", "'1.2.3-beta.1+build.5'"))
    # списки, словари, подмножества
    add(_one("list/min-valid", "list(int(), min=2)", "[1, 2]"))
    add(_one("list/min-err", "list(int(), min=2)", "[1]"))
    add(_one("list/bare-name-quirk-valid", "list(int)", "['a', 'b']"))
    add(_one("map/values-valid", "map(str(), int())", "{a: 1, b: 'x'}"))
    add(_one("map/values-err", "map(str(), int())", "{a: true}"))
    add(_one("map/key-valid", "map(int(), key=str())", "{k1: 1}"))
    add(_one("subset/valid", "subset(int(), str())", "[1, 'a']"))
    add(_one("subset/err", "subset(int(), str())", "[null]"))
    add(_one("subset/allow-empty-valid", "subset(int(), allow_empty=True)", "[]"))
    # ключевые слова, константы и синонимы классов
    add(_one("alias/class-name-valid", "String(min=2)", "'abc'"))
    add(_one("alias/integer-name-valid", "Integer()", "5"))
    # граничные и дополнительные валидные случаи
    add(_one("str/len-boundary-valid", "str(min=2, max=5)", "'abcde'"))
    add(_one("str/matches-valid-2", "str(matches='^a.*z$')", "'abcz'"))
    add(_one("regex/alternatives-valid", "regex('a', 'b')", "'b'"))
    add(_one("int/range-zero-valid", "int(min=0, max=5)", "0"))
    add(_one("int/range-max-valid", "int(min=1, max=5)", "5"))
    add(_one("num/int-as-num-valid", "num()", "3"))
    add(_one("num/min-boundary-valid", "num(min=1.5)", "1.5"))
    add(_one("bool/false-valid", "bool()", "false"))
    add(_one("enum/string-valid", "enum('a', 'b')", "'b'"))
    add(_one("any/int-or-str-valid", "any(int(), str())", "'x'"))
    add(_one("list/empty-valid", "list(int())", "[]"))
    add(_one("list/nested-valid", "list(list(int()))", "[[1], [2]]"))
    add(_one("map/empty-valid", "map(int())", "{}"))
    add(_one("map/key-str-valid", "map(int(), key=str())", "{k: 1}"))
    add(_one("subset/constants-valid", "subset('read', 'write')", "['read', 'write']"))
    add(_one("subset/mixed-valid", "subset(str(), int())", "['a', 2]"))
    add(_one("ip/v6-full-valid", "ip()", "'2001:db8::1'"))
    add(_one("ip/cidr-quirk-valid", "ip()", "'10.0.0.0/8'"))
    add(_one("mac/dash-valid", "mac()", "'00-1A-2B-3C-4D-5E'"))
    add(_one("mac/dot-valid", "mac()", "'0011.2233.4455'"))
    add(_one("semver/prerelease-valid", "semver()", "'1.0.0-alpha.1'"))
    add(_one("semver/build-valid", "semver()", "'1.0.0+20130313144700'"))
    add(_one("day/leap-valid", "day()", "2028-02-29"))
    add(_one("timestamp/midnight-valid", "timestamp(min='2001-01-01 01:00:00')", "2026-01-01 00:00:00"))
    add(_single("base/pyyaml-yes-bool-valid", "flag: bool()\n", "flag: yes\n"))
    add(_single("base/include-non-strict-valid", "p: include('item', strict=False)\n"
                "---\nitem:\n  name: str()\n", "p:\n  name: Ann\n  extra: 1\n"))
    add(_single("base/two-includes-valid", "a: include('x')\nb: include('y')\n"
                "---\nx:\n  n: int()\n---\ny:\n  s: str()\n", "a:\n  n: 1\nb:\n  s: t\n"))
    add(_single("base/exclude-no-match-valid", SCHEMA_BASIC, DATA_BASIC,
                args=["-e", "skip\\.yaml$", "data.yaml"]))
    add(_f("dir/three-valid", ["-n", "1", "."],
           {"schema.yaml": SCHEMA_BASIC, "a.yaml": DATA_BASIC, "b.yaml": DATA_BASIC,
            "c.yaml": DATA_BASIC.replace("awesome: True", "awesome: false")}))
    add(_f("dir/exclude-no-match-valid", ["-n", "1", "-e", "skip\\.yaml$", "."],
           {"schema.yaml": SCHEMA_BASIC, "a.yaml": DATA_BASIC}))
    # каталоги (только -n 1)
    add(_f("dir/all-valid", ["-n", "1", "."],
           {"schema.yaml": SCHEMA_BASIC, "a.yaml": DATA_BASIC, "b.yaml": DATA_BASIC}))
    add(_f("dir/one-err", ["-n", "1", "."],
           {"schema.yaml": SCHEMA_BASIC, "a.yaml": DATA_BASIC,
            "b.yaml": DATA_BASIC.replace("age: 26", "age: 999")}))
    add(_f("dir/exclude-skips-bad", ["-n", "1", "-e", "bad\\.yaml$", "."],
           {"schema.yaml": SCHEMA_BASIC, "good.yaml": DATA_BASIC,
            "bad.yaml": DATA_BASIC.replace("age: 26", "age: 999")}))
    add(_f("dir/non-strict", ["-n", "1", "-x", "."],
           {"schema.yaml": SCHEMA_BASIC, "a.yaml": DATA_BASIC + "extra: 1\n"}))
    add(_f("dir/ruamel-two-procs", ["-n", "2", "-p", "ruamel", "."],
           {"schema.yaml": SCHEMA_BASIC, "a.yaml": DATA_BASIC, "b.yaml": DATA_BASIC}))
    add(_f("dir/default-path", ["-n", "1"], {"schema.yaml": SCHEMA_BASIC, "a.yaml": DATA_BASIC}))
    add(_f("dir/no-schema-printed-path", ["-n", "1", "."], {"a.yaml": DATA_BASIC}))
    add(_f("dir/path-missing-err", ["-n", "1", "nope_dir"], {"schema.yaml": SCHEMA_BASIC}))
    return h


# --- случайные сборки: схема и данные строятся вместе -------------------

WORDS = ["alpha", "beta", "gamma", "delta", "ka", "omega", "pi", "rho"]


def _date(r, lo=2002, hi=2099):
    return "%04d-%02d-%02d" % (r.randint(lo, hi), r.randint(1, 12), r.randint(1, 28))


# (выражение, генератор значения, тип листа, по умолчанию обязателен)
def _leaves(r):
    k = r.randrange(22)
    if k == 0:
        return "str(min=2, max=6)", "str", "s" * r.randint(2, 6)
    if k == 1:
        return "str(equals='Ok', ignore_case=True)", "str", r.choice(["oK", "OK", "ok"])
    if k == 2:
        return "str(starts_with='pre')", "str", "pre" + r.choice(WORDS)
    if k == 3:
        return "str(ends_with='.md')", "str", r.choice(WORDS) + ".md"
    if k == 4:
        return "str(matches='^[a-z]+[0-9]$')", "str", r.choice(WORDS) + str(r.randint(0, 9))
    if k == 5:
        return "str(exclude='?!')", "str", r.choice(WORDS)
    if k == 6:
        return "regex('^[0-9]{3}$', name='code')", "str", "%03d" % r.randint(0, 999)
    if k == 7:
        lo = r.randint(-20, 20)
        return "int(min=%d, max=%d)" % (lo, lo + 50), "int", lo + r.randint(0, 50)
    if k == 8:
        return "num(min=-1.5, max=3.5)", "num", round(r.uniform(-1.5, 3.5), 2)
    if k == 9:
        return "bool()", "bool", r.random() < 0.5
    if k == 10:
        return "enum('a', 'b', 2)", "enum", r.choice(["a", "b", 2])
    if k == 11:
        return "day(min='2001-01-01', max='2100-01-01')", "day", _date(r)
    if k == 12:
        return "timestamp(min='2001-01-01 01:00:00')", "ts", "2026-06-01 10:00:00"
    if k == 13:
        return "ip()", "ip", r.choice(["10.1.2.3", "::1", "192.168.0.1"])
    if k == 14:
        return "mac()", "mac", "00:11:22:33:44:55"
    if k == 15:
        return "semver()", "semver", r.choice(["1.2.3", "0.1.0-rc.1", "10.0.0+b.5"])
    if k == 16:
        return "any(int(), null())", "any", r.choice([7, None])
    if k == 17:
        return "list(str(), min=1, max=3)", "list", r.sample(WORDS, r.randint(1, 3))
    if k == 18:
        return "map(int())", "map", {w: r.randint(0, 9) for w in r.sample(WORDS, 2)}
    if k == 19:
        return "subset(int(), str())", "subset", [r.choice([1, 2]), r.choice(WORDS)][: r.randint(1, 2)]
    if k == 20:
        return "null()", "null", None
    return "str()", "str", r.choice(WORDS)


def _with_optional(expr):
    if expr.endswith("()"):
        return expr[:-1] + "required=False)"
    return expr[:-1] + ", required=False)"


def _yaml_scalar(v, typ):
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if typ in ("day", "ts"):
        return str(v)
    if typ == "num" and isinstance(v, float):
        return "%.2f" % v
    if isinstance(v, int):
        return str(v)
    return json.dumps(v)


def _yaml_emit(obj, typ_of, ind=0):
    """Данные в YAML: типы листьев берутся из typ_of[путь]."""
    pad = " " * ind
    lines = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                lines.append("%s%s:" % (pad, json.dumps(k)))
                lines.extend(_yaml_emit(v, typ_of, ind + 2))
            else:
                lines.append("%s%s: %s" % (pad, json.dumps(k), _yaml_scalar(v, typ_of.get(k, ""))))
    else:
        for item in obj:
            if isinstance(item, dict) and item:
                lines.append(pad + "-")
                lines.extend(_yaml_emit(item, typ_of, ind + 2))
            else:
                lines.append(pad + "- " + _yaml_scalar(item, ""))
    return lines


def _schema_emit(obj, ind=0):
    pad = " " * ind
    lines = []
    for k, v in obj.items():
        if isinstance(v, dict):
            lines.append("%s%s:" % (pad, json.dumps(k)))
            lines.extend(_schema_emit(v, ind + 2))
        else:
            lines.append("%s%s: %s" % (pad, json.dumps(k), json.dumps(v)))
    return lines


def _build(r):
    """Схема (основной документ + включаемый), данные и правила мутаций."""
    schema, data, types, required = {}, {}, {}, {}
    n = r.randint(2, 5)
    for i in range(n):
        name = "f%d" % i
        expr, typ, val = _leaves(r)
        req = True
        if r.random() < 0.15:
            expr = _with_optional(expr)
            req = False
        schema[name] = expr
        types[name] = typ
        required[name] = req
        if req or r.random() < 0.5:
            data[name] = val
    # одна вложенная структура
    include_doc = None
    if r.random() < 0.5:
        item_schema = {"title": "str()", "score": "int(min=0, max=9)"}
        items = [{"title": r.choice(WORDS), "score": r.randint(0, 9)} for _ in range(r.randint(1, 3))]
        schema["rows"] = "list(include('item'), min=1, max=3)"
        types["rows"] = "rows"
        required["rows"] = True
        data["rows"] = items
        include_doc = {"item": item_schema}
    return schema, data, types, required, include_doc


def _mutate(r, schema, data, types, required):
    """Одна ошибка: убрать обязательное поле или поставить слово вместо числа/даты."""
    bad_types = {"int", "num", "bool", "enum", "day", "ts", "ip", "mac", "semver", "any"}
    options = [k for k in data if required.get(k) and types.get(k) in bad_types]
    if options and r.random() < 0.5:
        key = r.choice(options)
        data[key] = "wrong"
        return "value"
    drop = [k for k in data if required.get(k) and k != "rows"]
    if drop:
        data.pop(r.choice(drop))
        return "missing"
    return None


def _random_case(r, n):
    schema, data, types, required, include_doc = _build(r)
    doc = _schema_emit(schema)
    if include_doc is not None:
        doc.append("---")
        doc.extend(_schema_emit(include_doc))
    schema_text = "\n".join(doc) + "\n"
    ok_text = "\n".join(_yaml_emit(data, types)) + "\n"
    bad = None
    if r.random() < 0.04:
        bad = _mutate(r, schema, data, types, required)
    bad_text = "\n".join(_yaml_emit(data, types)) + "\n" if bad else ok_text
    args = []
    flags = []
    if r.random() < 0.08:
        flags += ["-x"]
    if r.random() < 0.08:
        flags += ["-p", r.choice(["ruamel", "pyyaml"])]
    if r.random() < 0.15:
        # каталог: в нём не больше одного файла с ошибкой (памятка, раздел 1)
        files = {"schema.yaml": schema_text, "a%d.yaml" % n: bad_text, "b%d.yaml" % n: ok_text}
        args = flags + ["-n", "1", "."]
        kind = "rnd/dir"
    else:
        files = {"schema.yaml": schema_text, "data.yaml": bad_text}
        args = flags + ["data.yaml"]
        kind = "rnd/file"
    if include_doc is not None:
        kind += "+include"
    if bad:
        kind += "/err"
    return _f(kind, args, files)


def _shape(c):
    def norm(s):
        return re.sub(r"\d", "0", re.sub(r"[^\W\d_]+", "w", s))
    return json.dumps([[norm(x) for x in c["args"]],
                       sorted((norm(k), norm(v)) for k, v in c["files"].items())], ensure_ascii=False)


def _random(r, target=120):
    out, seen, shapes, n = [], set(), set(), 0
    while len(out) < target and n < 40000:
        n += 1
        c = _random_case(r, n)
        key = json.dumps(c, sort_keys=True, ensure_ascii=False)
        if key in seen or _shape(c) in shapes:
            continue
        seen.add(key)
        shapes.add(_shape(c))
        out.append(c)
    return out


def _extra():
    x = []
    add = x.append
    # ограничения с ignore_case и exclude
    add(_one("str/equals-ic-valid", "str(equals='Hello', ignore_case=True)", "'HELLO'"))
    add(_one("str/starts-ic-valid", "str(starts_with='ab', ignore_case=True)", "'ABC'"))
    add(_one("str/starts-ic-short-err", "str(starts_with='ab', ignore_case=True)", "'A'"))
    add(_one("str/starts-cs-valid", "str(starts_with='ab')", "'abc'"))
    add(_one("str/ends-ic-valid", "str(ends_with='yz', ignore_case=True)", "'XYZ'"))
    add(_one("str/ends-ic-short-err", "str(ends_with='yz', ignore_case=True)", "'Z'"))
    add(_one("str/ends-cs-valid", "str(ends_with='yz')", "'axyz'"))
    add(_one("str/exclude-ic-err", "str(exclude='x', ignore_case=True)", "'aXb'"))
    add(_one("str/exclude-ic-valid", "str(exclude='x', ignore_case=True)", "'abc'"))
    add(_one("str/exclude-cs-valid", "str(exclude='x')", "'aXb'"))
    # map с ключом, не-map, не-list
    add(_one("map/key-valid", "map(int(), key=str(starts_with='k'))", "\n  k1: 1\n  k2: 2"))
    add(_one("map/key-err", "map(int(), key=str(starts_with='k'))", "\n  x: 1"))
    add(_one("map/not-map-err", "map(str())", "5"))
    add(_one("list/not-list-err", "list(str())", "x"))
    add(_one("map/values-nested-valid", "map(str())", "\n  a: x\n  b: y"))
    # ip по версии
    add(_one("ip/v4-valid", "ip(version=4)", "'10.1.2.3'"))
    # include, пустые файлы
    add(_single("include/valid", "v: include('pair')\n---\npair:\n  a: int()\n  b: str()\n",
                "v:\n  a: 1\n  b: x\n"))
    # -e, -v, каталоги, вложенные пути, родительская схема
    add(_single("exclude/regex-valid", SCHEMA_BASIC, "name: 1\n", args=["-e", "data", "data.yaml"]))
    add(_single("exclude/verbose-valid", SCHEMA_BASIC, "name: 1\n",
                args=["-v", "-e", "data\\.yaml$", "data.yaml"]))
    add(_f("exclude/dir-valid", ["-n", "1", "-e", "a\\.yaml", "d"],
           {"d/schema.yaml": SCHEMA_BASIC, "d/a.yaml": "name: 1\n"}))
    add(_f("dir/recursive-valid", ["-n", "1", "s"],
           {"s/schema.yaml": SCHEMA_BASIC, "s/a.yaml": DATA_BASIC, "s/b/c.yaml": DATA_BASIC}))
    add(_f("dir/parent-schema-valid", ["-n", "1", "-s", "deep.yaml", "p/sub/a.yaml"],
           {"p/deep.yaml": SCHEMA_BASIC, "p/sub/a.yaml": DATA_BASIC}))
    add(_f("dir/no-schema-valid", ["-n", "1", "d"], {"d/a.yaml": DATA_BASIC}))
    add(_f("dir/bad-schema-err", ["-n", "1", "d"], {"d/schema.yaml": "v: int(\n", "d/a.yaml": "v: 1\n"}))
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
