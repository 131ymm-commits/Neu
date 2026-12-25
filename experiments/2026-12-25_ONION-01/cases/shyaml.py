"""Случаи для shyaml (ONION-01, раздел 3 памятки). Автор проверок.

Источник читан: gha_out/onion01_fetch/src/shyaml/shyaml.py, README.rst.
Ветки, которых не трогаю по документации: -h/--help и -V/--version (памятка
запрещает), вывод версий libyaml. Ошибка любого вида у случая — в виде kind,
оканчивающегося на "/err"; доля таких случаев считается по kind.
"""

import json
import random

SEED = 20261225

DOC_LINES = [
    'name: "MyName !! h\u00e9h\u00e9"  ## comment, и юникод',
    "subvalue:",
    "    how-much: 1.1",
    "    how-many: 2",
    "    things:",
    "        - first",
    "        - second",
    "        - third",
    '    maintainer: "Valentin Lab"',
    "    description: |",
    "        Multiline description:",
    "        Line 1",
    "        Line 2",
    "subvalue.how-much: 1.2",
    "subvalue.how-much\\more: 1.3",
    "subvalue.how-much\\.more: 1.4",
]
DOC = "\n".join(DOC_LINES) + "\n"
MULTI = "a: 1\n---\na: 2\nitems: [1, 2]\n---\na: 3\n"
MULTI_LIST = "items: [1, 2]\n---\nitems: [1, 2, 3]\n---\nitems: []\n"


def _c(kind, args, stdin=DOC, files=None):
    return {"kind": kind, "args": list(args), "stdin": stdin, "files": dict(files or {})}


def _hand():
    h = []
    add = h.append
    # get-type: все типы, ключ нет, экранирование
    add(_c("get-type/leaf", ["get-type", "name"]))
    add(_c("get-type/leaf", ["get-type", "subvalue.how-many"]))
    add(_c("get-type/leaf", ["get-type", "subvalue.how-much"]))
    add(_c("get-type/struct", ["get-type", "subvalue"]))
    add(_c("get-type/seq", ["get-type", "subvalue.things"]))
    add(_c("get-type/root", ["get-type"]))
    add(_c("get-type/missing-err", ["get-type", "nothere"]))
    add(_c("get-type/escaped", ["get-type", r"subvalue\.how-much\\\.more"]))
    # get-value: индексы, экранирование, значение в YAML
    add(_c("get-value/scalar", ["get-value", "name"]))
    add(_c("get-value/block", ["get-value", "subvalue.description"]))
    add(_c("get-value/seq-neg", ["get-value", "subvalue.things.-1"]))
    add(_c("get-value/seq-first", ["get-value", "subvalue.things.0"]))
    add(_c("get-value/seq-neg-far", ["get-value", "subvalue.things.-3"]))
    add(_c("get-value/seq-oob-err", ["get-value", "subvalue.things.5"]))
    add(_c("get-value/seq-nonint-err", ["get-value", "subvalue.things.x"]))
    add(_c("get-value/leaf-err", ["get-value", "subvalue.maintainer.x"]))
    add(_c("get-value/struct", ["get-value", "subvalue"]))
    add(_c("get-value/y-struct", ["-y", "get-value", "subvalue"]))
    add(_c("get-value/y-unicode", ["-y", "get-value", "name"]))
    add(_c("get-value/root", ["get-value"]))
    add(_c("get-value/escape-mixed", ["get-value", r"subvalue\.how-much\more"]))
    add(_c("get-value/escape-backslash", ["get-value", r"subvalue\.how-much\\\.more"]))
    add(_c("get-value/plus-index", ["get-value", "subvalue.things.+1"]))
    add(_c("get-value/space-index", ["get-value", "subvalue.things. 2"]))
    add(_c("get-value/leading-zero", ["get-value", "subvalue.things.01"]))
    add(_c("get-value/default-missing", ["get-value", "nothere.x", "fallback"]))
    add(_c("get-value/default-empty", ["get-value", "nothere", ""]))
    add(_c("get-value/default-leaf-err", ["get-value", "name.x", "d"]))
    add(_c("get-value/default-oob", ["get-value", "subvalue.things.9", "-"]))
    add(_c("get-value/extra-args", ["get-value", "name", "d", "extra"]))
    add(_c("get-value/opts-after-key", ["get-value", "name", "-y"]))
    add(_c("get-value/missing-err", ["get-value", "nothere"]))
    add(_c("get-value/quiet-missing-err", ["-q", "get-value", "nothere"]))
    add(_c("get-value/quiet-ok", ["-q", "get-value", "name"]))
    add(_c("keys/quiet-type-err", ["-q", "-y", "keys", "name"]))
    add(_c("usage/invalid-action-err", ["frobnicate", "name"]))
    add(_c("usage/no-args-err", []))
    add(_c("usage/only-option-err", ["-y"]))
    add(_c("get-value/line-buffer", ["-L", "get-value", "subvalue.things.-1"]))
    add(_c("get-value/line-buffer-y", ["-y", "-L", "get-value", "subvalue"]))
    # ключи и значения структуры
    add(_c("keys/struct", ["keys", "subvalue"]))
    add(_c("keys-0/struct", ["keys-0", "subvalue"]))
    add(_c("values/struct", ["values", "subvalue"]))
    add(_c("values-0/struct", ["values-0", "subvalue"]))
    add(_c("key-values/struct", ["key-values", "subvalue"]))
    add(_c("key-values-0/struct", ["key-values-0", "subvalue"]))
    add(_c("keys/root", ["keys"]))
    add(_c("keys/seq-err", ["keys", "subvalue.things"]))
    add(_c("key-values/scalar-err", ["key-values", "name"]))
    add(_c("values-0/scalar-err", ["values-0", "name"]))
    add(_c("values/y-complex", ["-y", "values", "subvalue"]))
    # последовательности
    add(_c("get-values/seq", ["get-values", "subvalue.things"]))
    add(_c("get-values-0/seq", ["get-values-0", "subvalue.things"]))
    add(_c("get-values/struct", ["get-values", "subvalue"]))
    add(_c("get-values/scalar-err", ["get-values", "name"]))
    add(_c("get-length/struct", ["get-length", "subvalue"]))
    add(_c("get-length/seq", ["get-length", "subvalue.things"]))
    add(_c("get-length/scalar-err", ["get-length", "name"]))
    add(_c("get-length/root", ["get-length"]))
    # поток документов
    add(_c("multi/get-value", ["get-value", "a"], stdin=MULTI))
    add(_c("multi/y-get-value", ["-y", "get-value", "a"], stdin=MULTI))
    add(_c("multi/line-buffer", ["-L", "get-value", "a"], stdin=MULTI))
    add(_c("multi/get-type", ["get-type", "a"], stdin=MULTI))
    add(_c("multi/y-get-length", ["-y", "get-length", "items"], stdin=MULTI_LIST))
    add(_c("multi/keys-err", ["keys", "a"], stdin=MULTI))
    add(_c("multi/quiet-keys-err", ["-q", "keys", "a"], stdin=MULTI))
    add(_c("multi/y-keys-err", ["-y", "values", "items"], stdin=MULTI_LIST))
    # пустой поток
    add(_c("empty/get-value", ["get-value"], stdin=""))
    add(_c("empty/y-get-value", ["-y", "get-value"], stdin=""))
    add(_c("empty/default", ["get-value", "a", "dflt"], stdin=""))
    add(_c("empty/keys-err", ["keys"], stdin=""))
    add(_c("empty/missing-err", ["get-value", "a"], stdin=""))
    # скалярные типы и теги
    add(_c("type/null", ["get-value", "n"], stdin="n: null\n"))
    add(_c("type/null-type", ["get-type", "n"], stdin="n: null\n"))
    add(_c("type/bool", ["get-value", "b"], stdin="b: yes\nc: off\n"))
    add(_c("type/bool-y", ["-y", "get-value", "b"], stdin="b: yes\nc: off\n"))
    add(_c("type/date", ["get-type", "d"], stdin="d: 2026-12-25\n"))
    add(_c("type/datetime", ["get-value", "t"], stdin="t: 2026-12-25 10:30:00\n"))
    add(_c("type/binary-y", ["-y", "get-value", "b"], stdin="b: !!binary aGVsbG8=\n"))
    add(_c("type/binary-type", ["get-type", "b"], stdin="b: !!binary aGVsbG8=\n"))
    add(_c("type/set", ["get-type", "s"], stdin="s: !!set\n  a: null\n  b: null\n"))
    add(_c("type/custom-tag", ["get-type", "x"], stdin="x: !secret pw\n"))
    add(_c("type/custom-tag-y", ["-y", "get-value", "x"], stdin="x: !secret pw\n"))
    add(_c("type/custom-map-keys", ["keys", "m"], stdin="m: !custom\n  k: 1\n"))
    add(_c("type/custom-seq-len", ["get-length", "l"], stdin="l: !list [1, 2, 3]\n"))
    add(_c("type/str-tag", ["get-type", "q"], stdin="q: !!str 123\n"))
    add(_c("type/omap", ["get-type", "o"], stdin="o: !!omap\n  - a: 1\n  - b: 2\n"))
    add(_c("type/anchor-alias", ["get-value", "b.k"], stdin="a: &x\n  k: v\nb: *x\n"))
    add(_c("type/merge-keys", ["keys", "d"], stdin="base: &b\n  p: 1\nd:\n  <<: *b\n  q: 2\n"))
    add(_c("type/flow", ["get-value", "a.x.2.y"], stdin="a: {x: [1, 2, {y: z}]}\n"))
    add(_c("type/empty-key", ["get-value", ""], stdin='"": empty\n'))
    add(_c("type/int-key-err", ["get-value", "m.1"], stdin="m:\n  1: one\n"))
    add(_c("type/numeric-str-key", ["get-value", "n.1"], stdin="n:\n  '1': one\n"))
    add(_c("type/y-multiline", ["-y", "get-value", "d"], stdin="d: |\n  a\n  b\n"))
    add(_c("type/long-line", ["get-value", "d"], stdin="d: " + "x" * 300 + "\n"))
    add(_c("type/quoted-escapes", ["get-value", "q"], stdin='q: "tab\\there \\u00e9"\n'))
    add(_c("type/float-exp", ["get-value", "f"], stdin="f: 1.5e3\n"))
    add(_c("type/deep", ["get-value", "a.b.c.d.e"],
           stdin="a:\n  b:\n    c:\n      d:\n        e: deep\n"))
    return h


# --- случайные сборки ---------------------------------------------------

WORDS = ["alpha", "beta", "\u03b3\u03ac\u03bc\u03bc\u03b1", "\u0434\u0435\u043b\u044c\u0442\u0430",
         "x y", "colon: here", "hash # no", 'quote"d', "tab\tx", "\u00e9t\u00e9", "0042",
         "yes-ish", "[bracket]", "{brace}", "back\\slash", "dot.in.value"]
KEYS = ["alpha", "beta", "gamma", "delta", "name", "x.y", "back\\slash", "sp ace",
        "\u043a\u043b\u044e\u0447", "k-1", "k_2", "0x", "\u00e9", "a\\.b", "tail."]


def _scalar(r):
    k = r.randrange(9)
    if k == 0:
        return r.randrange(-500, 5000)
    if k == 1:
        return round(r.uniform(-10, 10), 3)
    if k == 2:
        return r.random() < 0.5
    if k == 3:
        return None
    if k == 4:
        return r.choice(WORDS)
    if k == 5:
        return r.choice(WORDS) + " " + r.choice(WORDS)
    if k == 6:
        return "first line\nsecond line"
    return r.choice(WORDS)


def _node(r, depth):
    if depth >= 3 or r.random() < 0.35:
        return _scalar(r)
    if r.random() < 0.55:
        n = r.randint(1, 4)
        keys = r.sample(KEYS, n)
        return {k: _node(r, depth + 1) for k in keys}
    return [_node(r, depth + 1) for _ in range(r.randint(1, 4))]


def _inline(v):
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
    if isinstance(v, dict):
        return "{}"
    return "[]"


def _emit(obj, ind, step):
    pad = " " * ind
    lines = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = json.dumps(k, ensure_ascii=False)
            if isinstance(v, (dict, list)) and v:
                lines.append(pad + key + ":")
                lines.extend(_emit(v, ind + step, step))
            else:
                lines.append(pad + key + ": " + _inline(v))
    else:
        for item in obj:
            if isinstance(item, (dict, list)) and item:
                lines.append(pad + "-")
                lines.extend(_emit(item, ind + step, step))
            else:
                lines.append(pad + "- " + _inline(item))
    return lines


def _to_yaml(obj, step):
    if isinstance(obj, (dict, list)) and obj:
        return "\n".join(_emit(obj, 0, step)) + "\n"
    return _inline(obj) + "\n"


def _esc(seg):
    return seg.replace("\\", "\\\\").replace(".", "\\.")


def _walk(r, doc):
    segs, cur = [], doc
    for _ in range(r.randint(0, 4)):
        if isinstance(cur, dict) and cur:
            k = r.choice(list(cur.keys()))
            segs.append(_esc(k))
            cur = cur[k]
        elif isinstance(cur, list) and cur:
            i = r.randrange(len(cur))
            segs.append(str(i if r.random() < 0.6 else i - len(cur)))
            cur = cur[i]
        else:
            break
    return segs, cur


DICT_ACTS = ["get-type", "get-value", "get-values", "get-values-0", "get-length",
             "keys", "keys-0", "values", "values-0", "key-values", "key-values-0"]
SEQ_ACTS = ["get-type", "get-value", "get-values", "get-values-0", "get-length"]
SCALAR_ACTS = ["get-type", "get-value"]
SEQ_BAD = ["keys", "values", "key-values-0"]
SCALAR_BAD = ["keys", "values-0", "key-values", "get-length", "get-values-0"]
STREAM_ACTS = ["get-type", "get-value", "get-length"]


def _random_case(r, n):
    multi = r.random() < 0.08
    doc = _node(r, 0) if r.random() < 0.2 else {k: _node(r, 1) for k in r.sample(KEYS, r.randint(1, 4))}
    if r.random() < 0.1 and not isinstance(doc, dict):
        doc = [doc]
    step = r.choice([2, 4])
    stdin = _to_yaml(doc, step)
    if multi:
        stdin = stdin + "---\n" + stdin
    segs, cur = _walk(r, doc)
    if multi:
        pool = STREAM_ACTS if isinstance(cur, (dict, list)) else ["get-type", "get-value"]
        action = r.choice(pool)
        bad = False
    elif isinstance(cur, dict):
        action, bad = r.choice(DICT_ACTS), False
    elif isinstance(cur, list):
        bad = r.random() < 0.06
        action = r.choice(SEQ_BAD) if bad else r.choice(SEQ_ACTS)
    else:
        bad = r.random() < 0.06
        action = r.choice(SCALAR_BAD) if bad else r.choice(SCALAR_ACTS)
    flags = []
    if r.random() < 0.3:
        flags.append("-y")
    if r.random() < 0.04:
        flags.append("-q")
    if r.random() < 0.04:
        flags.append("-L")
    args = flags + [action]
    if segs:
        args.append(".".join(segs))
    if segs and r.random() < 0.05 and action in ("get-value", "get-type"):
        args = flags + [action, "nope%d.x" % n, "dflt%d" % n]
        bad = False
    elif segs and r.random() < 0.1:
        args.append("default%d" % n)
    kind = "rnd/" + action + ("/err" if bad else "") + ("/multi" if multi else "")
    return _c(kind, args, stdin=stdin)


def _random(r, target=260):
    out, seen = [], set()
    n = 0
    while len(out) < target and n < 20000:
        n += 1
        c = _random_case(r, n)
        key = json.dumps(c, sort_keys=True, ensure_ascii=False)
        if key in seen or len(c["stdin"]) > 3000:
            continue
        seen.add(key)
        out.append(c)
    return out


def cases():
    out, seen = [], set()
    for c in _hand() + _random(random.Random(SEED)):
        key = json.dumps(c, sort_keys=True, ensure_ascii=False)
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out
