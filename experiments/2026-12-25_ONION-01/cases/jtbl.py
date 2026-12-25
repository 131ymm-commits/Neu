"""ONION-01, раздел 3: случаи для программы jtbl (1.6.0, коммит 0018aaddf5a7).

Ветки исходника (jtbl/cli.py), достижимые по справке:
- вход: JSON-объект, массив объектов, JSON Lines (с пустыми строками и CRLF);
- пустой ввод, пробелы, битый JSON (ошибка), не-таблица: массив чисел / массивов,
  строка, число, true, null (ошибка), массив, где первый элемент — объект, а дальше
  число (падение при wrap: AttributeError — ошибка);
- `[]` и `{}` (пустая таблица, код 0);
- `-c` / `--csv`, `-d` / `--dokuwiki`, `-f` / `--fancy`, `-H` / `--html`, `-m` / `--markdown`,
  `-n` / `--no-wrap`, `-q` / `--quiet` (ошибка без текста), `-r` / `--rotate`,
  `-t` / `--truncate`, и сочетания (csv и rotate перекрывают прочее: порядок в main());
- `--cols=N` (N = 0, 10, 20, 30, 40, 60, 120; `--cols` без значения; `--cols=abc` — ошибка);
- длинные значения, которые переносятся (wrap, fancy_grid) и обрезаются (truncate);
- вложенные значения (dict, list), null, числа, логические, юникод (CJK), перенос строки
  и табуляция внутри строки, разные наборы ключей, дубли ключей в объекте.

Не трогаются: `-h`/`--help` и `-v`/`--version` (запрещены памяткой); ветка `ctrlc`
(SIGINT); `SIGPIPE`; `AttributeError` вне try (wrap) — кейс даёт падение, это ветка ошибок.

Случайность — только random.Random(20261225).
"""

import json
import random

SEED = 20261225
MAX_IN = 4000

O1 = '{"name": "Ann", "age": 31, "city": "Oslo"}'
A1 = '[{"id": 1, "name": "alpha"}, {"id": 2, "name": "beta"}, {"id": 3, "name": "gamma"}]'
JL1 = '{"id": 1, "v": "x"}\n{"id": 2, "v": "y"}\n'
LONG = '[{"id": 1, "text": "%s"}, {"id": 2, "text": "short"}]' % ("lorem ipsum dolor sit amet " * 4)
LONG_CJK = '[{"t": "%s", "n": 1}]' % ("東京都世田谷区" * 6)
MIXED = '[{"a": 1}, {"b": 2}, {"a": 3, "c": 4}]'
NESTED = '[{"k": {"x": 1, "y": [1, 2]}, "l": [1, {"z": null}]}]'
SCALARS = '[{"b": true, "f": false, "n": null, "fl": 3.5, "neg": -0.25, "big": 12345678901234567890}]'
UNI = '[{"名前": "太郎", "city": "東京"}, {"名前": "Zoë", "city": "Zürich"}]'
NEWLINE = '[{"text": "line one\\nline two", "n": 1}]'
TAB = '[{"t": "a\\tb"}]'
EMPTY_STR = '[{"a": "", "b": "x"}]'
SIX = ('[' + ', '.join('{"i": %d, "sq": %d, "w": "row%d"}' % (i, i * i, i) for i in range(6)) + ']')
NOTYPES = '[{"o": {}, "l": []}]'
DUPKEY = '{"a": 1, "a": 2}'
WIDE = '[{"%s": 1, "b": "x"}]' % ("long_key_name_" * 4)
TWELVE = '[{' + ', '.join('"k%02d": %d' % (i, i) for i in range(12)) + '}]'


def _c(kind, args=(), stdin=None, files=None):
    return {"kind": kind, "args": list(args), "stdin": stdin, "files": dict(files or {})}


def _hand():
    h = []
    add = h.append
    # --- вход без опций ---
    add(_c("json-object", [], O1))
    add(_c("json-array", [], A1))
    add(_c("jsonl", [], JL1))
    add(_c("jsonl-blank-lines", [], '\n{"a":1}\n\n{"a":2}\n\n'))
    add(_c("jsonl-crlf", [], '{"a":1}\r\n{"a":2}\r\n'))
    add(_c("jsonl-one-line", [], '{"a": 1}'))
    add(_c("json-array-no-final-newline", [], A1))
    add(_c("json-empty-array", [], "[]"))
    add(_c("json-empty-object", [], "{}"))
    add(_c("json-array-empty-objects", [], "[{}, {}]"))
    add(_c("json-nested", [], NESTED))
    add(_c("json-scalars", [], SCALARS))
    add(_c("json-mixed-keys", [], MIXED))
    add(_c("json-missing-key-first", [], '[{"a":1,"b":2},{"a":3}]'))
    add(_c("json-unicode", [], UNI))
    add(_c("json-newline-in-value", [], NEWLINE))
    add(_c("json-tab-in-value", [], TAB))
    add(_c("json-empty-string", [], EMPTY_STR))
    add(_c("json-six-rows", [], SIX))
    add(_c("json-nested-empty", [], NOTYPES))
    add(_c("json-duplicate-key", [], DUPKEY))
    add(_c("json-wide-key", [], WIDE))
    # --- форматы вывода ---
    add(_c("out-csv", ["-c"], A1))
    add(_c("out-csv-long", ["--csv"], MIXED))
    add(_c("out-csv-jsonl", ["-c"], JL1))
    add(_c("out-csv-nested", ["-c"], NESTED))
    add(_c("out-dokuwiki", ["-d"], A1))
    add(_c("out-dokuwiki-long", ["--dokuwiki"], LONG))
    add(_c("out-fancy", ["-f"], A1))
    add(_c("out-fancy-wrap", ["-f", "--cols=40"], LONG))
    add(_c("out-html", ["-H"], A1))
    add(_c("out-html-unicode", ["-H"], UNI))
    add(_c("out-markdown", ["-m"], A1))
    add(_c("out-markdown-newline", ["-m"], NEWLINE))
    add(_c("out-markdown-nested", ["-m"], NESTED))
    add(_c("out-fancy-cjk-wrap", ["-f", "--cols=40"], LONG_CJK))
    add(_c("out-fancy-long-key", ["-f", "--cols=50"], WIDE))
    add(_c("out-fancy-twelve-cols", ["-f", "--cols=50"], TWELVE))
    # --- перенос, обрезка, ширина ---
    add(_c("wrap-no-wrap", ["-n"], LONG))
    add(_c("wrap-no-wrap-fancy", ["-n", "-f"], A1))
    add(_c("wrap-truncate", ["-t"], LONG))
    add(_c("wrap-truncate-fancy", ["-t", "-f"], LONG))
    add(_c("wrap-truncate-cols-60", ["--cols=60", "-t"], LONG))
    add(_c("wrap-cols-20", ["--cols=20"], LONG))
    add(_c("wrap-cols-zero", ["--cols=0"], LONG))
    add(_c("wrap-cols-10", ["--cols=10"], A1))
    add(_c("wrap-cols-bare", ["--cols"], LONG))
    add(_c("wrap-markdown-truncate", ["-m", "-t"], LONG))
    add(_c("wrap-truncate-unicode", ["--cols=30", "-t"], UNI))
    add(_c("wrap-truncate-nested", ["--cols=15", "-t"], NESTED))
    # --- rotate ---
    add(_c("rotate-object", ["-r"], O1))
    add(_c("rotate-array", ["-r"], A1))
    add(_c("rotate-jsonl", ["-r"], JL1))
    add(_c("rotate-scalars", ["-r"], SCALARS))
    add(_c("rotate-cols-30-long", ["-r", "--cols=30"], LONG))
    add(_c("rotate-empty-array", ["-r"], "[]"))
    add(_c("rotate-nested", ["-r", "-n"], NESTED))
    add(_c("rotate-no-wrap-markdown", ["-r", "-m"], A1))
    # --- сочетания ---
    add(_c("combo-csv-over-fancy", ["-c", "-f"], A1))
    add(_c("combo-rotate-over-csv", ["-r", "-c"], A1))
    add(_c("combo-html-no-wrap", ["-H", "-n"], LONG))
    add(_c("combo-dokuwiki-truncate", ["-d", "-t"], LONG))
    add(_c("combo-fancy-no-wrap-nested", ["-f", "-n"], NESTED))
    add(_c("combo-cols-truncate-unicode", ["--cols=20", "-t", "-f"], UNI))
    add(_c("combo-quiet-nothing", ["-q", "-c"], A1))
    # --- ошибки ---
    add(_c("err-quiet-empty", ["-q"], ""))
    add(_c("err-empty-stdin", [], ""))
    add(_c("err-spaces-only", [], "   \n"))
    add(_c("err-bad-json", [], '{"a":'))
    add(_c("err-bad-jsonl-line", [], '{"a":1}\nnot json\n'))
    add(_c("err-bad-jsonl-quiet", ["-q"], '{"a":1}\nnot json\n'))
    add(_c("err-cols-not-int", ["--cols=abc"], A1))
    add(_c("err-array-of-numbers", [], "[1, 2, 3]"))
    add(_c("err-array-of-arrays", [], "[[1, 2], [3, 4]]"))
    add(_c("err-top-string", [], '"hello"'))
    add(_c("err-top-number", [], "42"))
    add(_c("err-top-bool", [], "true"))
    add(_c("err-top-null", [], "null"))
    add(_c("err-dict-then-number", [], '[{"a": 1}, 2]'))
    return h


_KEYS = ["id", "name", "city", "score", "tags", "ok", "note", "long_key_name_here", "ünï"]
_WORDS = ["alpha", "beta", "gamma", "x", "東京", "Zoë", "row", "42", "a b c", "p\tq"]


def _val(rng, depth=0):
    r = rng.random()
    if r < 0.15:
        return rng.randint(-50, 99999)
    if r < 0.22:
        return round(rng.uniform(-10, 10), rng.randint(0, 3))
    if r < 0.45:
        return rng.choice(_WORDS)
    if r < 0.55:
        return " ".join(rng.choice(_WORDS) for _ in range(rng.randint(5, 14)))
    if r < 0.65:
        return rng.random() < 0.5
    if r < 0.72:
        return None
    if r < 0.8:
        return ""
    if depth < 2 and r < 0.9:
        return [_val(rng, depth + 1) for _ in range(rng.randint(0, 3))]
    if depth < 2:
        return {rng.choice(_KEYS[:4]): _val(rng, depth + 1)}
    return rng.choice(_WORDS)


def _row(rng, schema, mixed):
    keys = schema if not mixed else [k for k in schema if rng.random() < 0.7] or schema[:1]
    return {k: _val(rng) for k in keys}


def _gen(rng, out, seen, limit):
    opt_pool = ["-c", "-d", "-f", "-H", "-m", "-n", "-q", "-r", "-t"]
    while len(out) < limit:
        shape = rng.choice(["obj", "array", "array", "jsonl"])
        schema = rng.sample(_KEYS, rng.randint(1, 5))
        mixed = rng.random() < 0.3
        nrows = rng.randint(1, 6) if shape != "obj" else 1
        rows = [_row(rng, schema, mixed) for _ in range(nrows)]
        if shape == "obj":
            stdin = json.dumps(rows[0], ensure_ascii=rng.random() < 0.3)
        elif shape == "array":
            stdin = json.dumps(rows, ensure_ascii=rng.random() < 0.3)
        else:
            stdin = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
        if len(stdin.encode("utf-8")) > MAX_IN:
            continue
        opts = rng.sample(opt_pool, rng.randint(0, 2))
        if "-r" in opts and nrows > 4:
            continue
        args = list(opts)
        if rng.random() < 0.4:
            args.append("--cols=%d" % rng.choice([0, 10, 20, 30, 40, 60, 120]))
        kind = "gen-%s-%s" % (shape, "".join(o.lstrip("-") for o in opts) or "plain")
        if any(a.startswith("--cols") for a in args):
            kind += "-cols"
        case = _c(kind, args, stdin)
        key = json.dumps(case, sort_keys=True, ensure_ascii=False)
        if key in seen:
            continue
        seen.add(key)
        out.append(case)


def cases():
    out = _hand()
    seen = {json.dumps(c, sort_keys=True, ensure_ascii=False) for c in out}
    rng = random.Random(SEED)
    _gen(rng, out, seen, 260)
    return out
