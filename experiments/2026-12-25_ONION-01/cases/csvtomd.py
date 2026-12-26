"""ONION-01, раздел 3: случаи для программы csvtomd (0.2.1, коммит 1a23a5b37a97).

Ветки исходника, которые достижимы по справке и README:
- вход: stdin (без аргументов, или `-`), один и несколько файлов;
- `-n` / `--no-filenames`: без имён файлов при нескольких таблицах;
- `-p` / `--padding`: 0, 1, 5; отрицательное и нечисло — ошибка argparse;
- `-d` / `--delimiter`: `,` `;` табуляция `|`; пустой и многосимвольный — ошибка;
- рваные строки (короче и длиннее шапки), пустые строки, CRLF, без последнего перевода;
- кавычки, перевод строки внутри ячейки, юникод, пустые ячейки;
- `-` вместе с файлом или дважды — ошибка; несуществующий файл — ошибка;
- пустой ввод — ошибка (max() от пустого списка); не-UTF-8 файл — ошибка.

Ветки, которые не трогаются: `pad_to` при отрицательном остатке (недостижимо: ширина
берётся как максимум по столбцу); путь `if __name__ == '__main__'` (кейсы запускают
модуль как команду, не импортируя его).

Случайность — только random.Random(20261225). Каждый вызов cases() даёт тот же список.
"""

import base64
import csv
import io
import json
import random

SEED = 20261225
MAX_IN = 4000

S_BASIC = "Name,Age\nAnn,31\nBob,27\n"
S_THRONES = (
    "First Name,Last Name,Location,Allegiance\n"
    "Mance,Rayder,North of the Wall,Wildlings\n"
    "Margaery,Tyrell,The Reach,House Tyrell\n"
    "Danerys,Targaryen,Meereen,House Targaryen\n"
    "Tyrion,Lannister,King's Landing,House Lannister\n"
)


def _c(kind, args=(), stdin=None, files=None):
    return {"kind": kind, "args": list(args), "stdin": stdin, "files": dict(files or {})}


def _b64(data):
    return {"b64": base64.b64encode(data).decode("ascii")}


def _hand():
    h = []
    add = h.append
    # --- вход со стандартного ввода ---
    add(_c("stdin", [], S_BASIC))
    add(_c("stdin-dash", ["-"], S_BASIC))
    add(_c("stdin-thrones", [], S_THRONES))
    add(_c("stdin-no-final-newline", [], "a,b\n1,2"))
    add(_c("stdin-crlf", [], "a,b\r\n1,2\r\n3,4\r\n"))
    add(_c("stdin-header-only", [], "a,b,c\n"))
    add(_c("stdin-single-cell", [], "x\n1\n2\n"))
    add(_c("stdin-blank-middle", [], "a,b\n\n1,2\n"))
    add(_c("stdin-blank-trailing", [], "a,b\n1,2\n\n"))
    add(_c("stdin-bom", [], "\ufeffa,b\n1,2\n"))
    # --- рваные строки ---
    add(_c("ragged-short", [], "a,b,c\n1\n2,3\n"))
    add(_c("ragged-long", [], "a,b\n1,2,3,4\n"))
    add(_c("ragged-long-and-short", [], "a,b\n1,2,3\n9\n"))
    # --- кавычки и перевод строки внутри ячейки ---
    add(_c("quote-comma-and-dquote", [], 'name,quote\n"Smith, J","He said ""hi"""\n'))
    add(_c("quote-newline-in-cell", [], 'k,v\n1,"line one\nline two"\n'))
    add(_c("quote-newline-in-header", [], '"two\nlines",x\n1,2\n'))
    add(_c("quote-unclosed", [], 'a,b\n"x,1\n'))
    add(_c("quote-stray-middle", [], 'a,b\nx"y,1\n'))
    # --- юникод, пустые ячейки, пробелы ---
    add(_c("unicode-cjk", [], "名前,値\n太郎,はい\n花子,いいえ\n"))
    add(_c("unicode-emoji-accent", [], "a,b\ncafé,😀\nnaïve,ß\n"))
    add(_c("unicode-wide-header", [], "Ω,привет\n1,2\n"))
    add(_c("empty-cells", [], ",,\n,x,\ny,,z\n"))
    add(_c("empty-header", [], ",\n1,2\n"))
    add(_c("spaces-in-cells", [], " x ,y \n  ,  \n"))
    add(_c("long-cell", [], "h,k\n" + ("x" * 150) + ",1\n"))
    add(_c("pipe-in-cell", [], "a,b\nx|y,2\n"))
    add(_c("many-columns", [], ",".join("c%d" % i for i in range(10)) + "\n" + ",".join(str(i) for i in range(10)) + "\n"))
    # --- разделитель ---
    add(_c("delim-semicolon", ["-d", ";"], "a;b\n1,5;2\n"))
    add(_c("delim-semicolon-long", ["--delimiter", ";"], "name;qty;price\napple;3;1,20\npear;10;0,50\n"))
    add(_c("delim-tab", ["-d", "\t"], "a\tb\n1\t2\n"))
    add(_c("delim-pipe", ["-d", "|"], "a|b\n1|2\n"))
    add(_c("delim-pipe-quoted", ["-d", "|"], 'a|b\n"x|y"|2\n'))
    add(_c("delim-mismatch", ["-d", ";"], "a,b,c\n1,2,3\n"))
    add(_c("delim-with-pad", ["-d", ";", "-p", "4"], "k;v\nx;1\n"))
    # --- -p ---
    add(_c("pad-0", ["-p", "0"], S_BASIC))
    add(_c("pad-1", ["--padding", "1"], S_BASIC))
    add(_c("pad-5", ["-p", "5"], S_BASIC))
    add(_c("pad-attached", ["-p0"], S_THRONES))
    add(_c("pad-0-two-files", ["-p", "0", "a.csv", "b.csv"], None,
           {"a.csv": "x,y\n1,2\n", "b.csv": "x,y\n3,4\n"}))
    add(_c("err-pad-neg", ["-p", "-1"], S_BASIC))
    add(_c("err-pad-nonint", ["-p", "x"], S_BASIC))
    # --- -n и несколько файлов ---
    add(_c("multi-file", ["a.csv", "b.csv"], None,
           {"a.csv": "x,y\n1,2\n", "b.csv": "p,q,r\n7,8,9\n"}))
    add(_c("multi-file-n", ["-n", "a.csv", "b.csv"], None,
           {"a.csv": "x,y\n1,2\n", "b.csv": "p,q,r\n7,8,9\n"}))
    add(_c("multi-file-three", ["a.csv", "b.csv", "c.csv"], None,
           {"a.csv": "one\n1\n", "b.csv": "two,2\n", "c.csv": "t\n\n"}))
    add(_c("single-file", ["data.csv"], None, {"data.csv": S_THRONES}))
    add(_c("single-file-n", ["-n", "data.csv"], None, {"data.csv": S_BASIC}))
    add(_c("file-with-spaces-in-name", ["my data.csv", "other.csv"], None,
           {"my data.csv": "a,b\n1,2\n", "other.csv": "c\n3\n"}))
    add(_c("file-crlf", ["crlf.csv"], None, {"crlf.csv": "a,b\r\n1,2\r\n"}))
    add(_c("file-delim-semicolon", ["-d", ";", "a.csv", "b.csv"], None,
           {"a.csv": "a;b\n1;2\n", "b.csv": "c;d\n3;4\n"}))
    add(_c("file-n-with-pad", ["-n", "-p", "1", "a.csv", "b.csv"], None,
           {"a.csv": "x\n1\n", "b.csv": "y\n2\n"}))
    add(_c("file-quoted-newline", ["q.csv"], None, {"q.csv": 'k,v\n"a\nb",1\n'}))
    add(_c("file-empty-second-table", ["a.csv", "b.csv"], None,
           {"a.csv": "x,y\n1,2\n", "b.csv": "h\n"}))
    # --- ошибки ---
    add(_c("err-dash-with-file", ["-", "a.csv"], S_BASIC, {"a.csv": "x\n1\n"}))
    add(_c("err-dash-twice", ["-", "-"], S_BASIC))
    add(_c("err-missing-file", ["nope.csv"], None, {}))
    add(_c("err-empty-input", [], ""))
    add(_c("err-delim-empty", ["-d", ""], S_BASIC))
    add(_c("err-delim-two-chars", ["-d", "::"], "a::b\n1::2\n"))
    add(_c("err-not-utf8-file", ["x.csv"], None,
           {"x.csv": _b64(b"a,b\n\xff,1\n")}))
    add(_c("err-no-stdin-at-all", [], None))
    return h


_POOL_WORDS = ["alpha", "beta", "x", "yy", "Ann", "Bob", "gamma", "d", "42", "-7", "3.5", "2026-12-25"]
_POOL_UNI = ["名前", "値", "café", "naïve", "Ωmega", "привет", "ß", "🙂"]
_POOL_SPECIAL = ["a|b", "x;y", "p\tq", "say \"hi\"", "it's", "  pad  ", "", "", ""]


def _cell(rng, delim):
    r = rng.random()
    if r < 0.12:
        return ""
    if r < 0.42:
        return rng.choice(_POOL_WORDS)
    if r < 0.55:
        return rng.choice(_POOL_UNI) + str(rng.randint(0, 9))
    if r < 0.67:
        return rng.choice(_POOL_SPECIAL)
    if r < 0.75:
        return "w" * rng.randint(20, 60)
    if r < 0.82:
        return "line%d\nline%d" % (rng.randint(0, 9), rng.randint(0, 9))
    return str(rng.randint(-500, 99999))


def _csv_text(rng, delim, rows, cols, lineterm, final_nl):
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delim, lineterminator=lineterm)
    table = []
    for r in range(rows + 1):
        n = cols
        row = [_cell(rng, delim) for _ in range(n)]
        table.append(row)
    if rng.random() < 0.2 and len(table) > 1:
        idx = rng.randint(1, len(table) - 1)
        if rng.random() < 0.5:
            table[idx] = table[idx][: max(1, cols - 1)]
        else:
            table[idx] = table[idx] + [_cell(rng, delim)]
    for row in table:
        writer.writerow(row)
    text = buf.getvalue()
    if not final_nl:
        text = text.rstrip("\r\n")
    return text


def _gen(rng, out, seen, limit):
    """Случайные сборки из шаблонов: структура (вход, файлы, -d, -p, -n) и данные."""
    while len(out) < limit:
        delim = rng.choice([",", ",", ",", ";", "\t", "|"])
        rows = rng.randint(0, 5)
        cols = rng.randint(1, 5)
        lineterm = rng.choice(["\n", "\n", "\r\n"])
        final_nl = rng.random() < 0.8
        shape = rng.choice(["stdin", "stdin", "file", "two-files", "three-files"])
        args = []
        if delim != ",":
            args += ["-d", delim]
        pad = rng.choice([None, None, 0, 1, 3, 5])
        if pad is not None:
            args += ["-p", str(pad)]
        if shape in ("two-files", "three-files") and rng.random() < 0.5:
            args.append("-n")
        files = {}
        stdin = None
        nfiles = {"file": 1, "two-files": 2, "three-files": 3}.get(shape, 0)
        if shape == "stdin":
            stdin = _csv_text(rng, delim, rows, cols, lineterm, final_nl)
            if rng.random() < 0.3:
                args.append("-")
        else:
            names = ["a.csv", "b.csv", "c.csv"][:nfiles]
            for name in names:
                files[name] = _csv_text(rng, delim, rows, cols, lineterm, final_nl)
            args += names
        size = len(stdin or "") + sum(len(v) for v in files.values() if isinstance(v, str))
        if size > MAX_IN:
            continue
        dname = {",": "comma", ";": "semi", "\t": "tab", "|": "pipe"}[delim]
        kind = "gen-%s-%s-%s" % (shape, dname, "pad" + str(pad) if pad is not None else "padDef")
        case = _c(kind, args, stdin, files)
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
