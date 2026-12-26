"""ONION-01, раздел 3: случаи для программы rst-lint (restructuredtext-lint, коммит 8af5fc2396a8).

Ветки restructuredtext_lint/cli.py и lint.py, достижимые по справке:
- `--format text` (по умолчанию) и `json` (вывод `[]`, если ошибок нет, без перевода строки);
- `--level` debug, info, warning, error, severe (фильтр `err.level >= level`);
- `--rst-prolog` (смещение строк, отрицательные номера для ошибок в prolog);
- один файл, несколько файлов (порядок аргументов), каталог (рекурсия, только `.rst`),
  каталог без `.rst`, путь с завершающим `/`, путь не найден (код 1, сообщение в stdout),
  путь не найден после валидного файла (проверка идёт раньше линтинга);
- нарушения reStructuredText: короткое подчёркивание заголовка, неизвестная директива,
  неизвестная роль, битая ссылка на цель, неизвестная подстановка, дубли явных целей,
  неизвестная сноска, неожиданный отступ, незакрытая *эмфаза* и **сильная разметка**,
  испорченная сетка таблицы, простая таблица с лишним столбцом, список без пустой строки,
  явная разметка без пустой строки, `::` без литерального блока, отступ маркера списка,
  неполный include;
- аргументы: неверный `--level`, неверный `--format`, без путей, `--level` без значения
  (код 2 argparse — ошибка); файл не в UTF-8 (исключение, код 1 — ошибка).

Код выхода 2 при найденных нарушениях — ожидаемый результат программы, не ошибка.
Ошибочными здесь считаются только: argparse-ошибки, путь не найден (код 1) и сбой
декодирования файла. Каталоги: в каждом каталоге один `.rst`, чтобы порядок был однозначен.

Не трогаются: `--version` и `-h` (запрещены памяткой); ветка `except Exception` с печатью
имени файла, если линтер упал внутри (по коду — только сбой самого docutils, в кейсах не
достижимо без него); `if __name__ == '__main__'`.

Случайность — только random.Random(20261225).
"""

import base64
import json
import random

SEED = 20261225

PROLOG = ".. |name| replace:: World\n"
PROLOG_BAD = ".. nosuchdirective::\n"

SN = {
    # чистые фрагменты
    "title_ok": "Heading\n=======\n\nBody text.\n",
    "subsection": "Part\n----\n\nMore body.\n",
    "known_role": "Use :emphasis:`x` and :code:`y` here.\n",
    "good_link": "See `Example <http://example.com/>`_ here.\n",
    "anon_link": "`site`__ ok.\n\n__ http://example.com/\n",
    "footnote_ok": "See [1]_ here.\n\n.. [1] Note.\n",
    "code_block": ".. code:: python\n\n   x = 1\n",
    "unicode_title_ok": "Заголовок\n==========\n\nТекст ``код``.\n",
    "simple_table_ok": "=====  =====\nA      B\n=====  =====\n1      2\n=====  =====\n",
    "list_ok": "* one\n* two\n\nafter list.\n",
    "block_quote": "para\n\n   quoted block\n",
    "raw_html": ".. raw:: html\n\n   <b>x</b>\n",
    "comment": ".. just a comment\n",
    "toc": ".. contents::\n",
    "title_exact": "Exact\n=====\n\nUnderline equals title.\n",
    "long_underline": "Short\n==========\n\nUnderline longer than title is fine.\n",
    "trailing_ws": "line with trailing   \n",
    "subst_use": "Hello |name| there.\n",
    "enum_ok": "1. one\n2. two\n",
    "bold_italic": "**bold** and *it*\n",
    # нарушения
    "title_short": "Short\n==\n\nBody.\n",
    "unicode_title_short": "Заголовок\n====\n\nТекст.\n",
    "unknown_directive": ".. nosuchdirective::\n\n   body\n",
    "unknown_role": "Use :nosuchrole:`x` here.\n",
    "broken_link": "See `missing target`_ here.\n",
    "subst_undefined": "Hello |name| there.\n",
    "dup_explicit": ".. _same:\n\nfirst\n\n.. _same:\n\nsecond\n",
    "unexpected_indent": "para\n\n    indented without marker\n",
    "unclosed_emph": "This is *unclosed emphasis.\n",
    "unclosed_strong": "This is **unclosed strong.\n",
    "grid_malformed": "+---+---+\n| a | b |\n+---+---+\n| c | d |\n",
    "simple_table_bad": "=====  =====\nA      B\n=====  =====\n1      2 3\n=====  =====\n",
    "list_break": "* one\n* two\nafter list without blank\n",
    "explicit_no_blank": ".. note:: x\nafter\n",
    "literal_expected": "Example::\n\nNo literal block here.\n",
    "dup_implicit": "Same\n====\n\nSame\n====\n",
    "include_missing": ".. include:: nosuch.rst\n",
    "footnote_missing": "See [1]_ here.\n",
    "bad_bullet_indent": "* one\n\n continuation with one space\n",
    "dangling_ref": "Target_ missing.\n",
}

CLEAN = ["title_ok", "subsection", "known_role", "good_link", "anon_link", "footnote_ok",
         "code_block", "unicode_title_ok", "simple_table_ok", "list_ok", "block_quote",
         "raw_html", "comment", "toc", "title_exact", "long_underline", "trailing_ws",
         "enum_ok", "bold_italic"]
VIOL = ["title_short", "unicode_title_short", "unknown_directive", "unknown_role", "broken_link",
        "subst_undefined", "dup_explicit", "unexpected_indent", "unclosed_emph", "unclosed_strong",
        "grid_malformed", "simple_table_bad", "list_break", "explicit_no_blank", "literal_expected",
        "dup_implicit", "include_missing", "footnote_missing", "bad_bullet_indent", "dangling_ref"]


def _c(kind, args=(), stdin=None, files=None):
    return {"kind": kind, "args": list(args), "stdin": stdin, "files": dict(files or {})}


def _b64(data):
    return {"b64": base64.b64encode(data).decode("ascii")}


def _hand():
    h = []
    add = h.append
    # --- чистые файлы, код 0 ---
    add(_c("clean-title", ["doc.rst"], None, {"doc.rst": SN["title_ok"]}))
    add(_c("clean-empty-file", ["empty.rst"], None, {"empty.rst": ""}))
    add(_c("clean-only-newlines", ["nl.rst"], None, {"nl.rst": "\n\n"}))
    add(_c("clean-unicode-title", ["u.rst"], None, {"u.rst": SN["unicode_title_ok"]}))
    add(_c("clean-code-block", ["c.rst"], None, {"c.rst": SN["code_block"]}))
    add(_c("clean-links", ["l.rst"], None, {"l.rst": SN["good_link"] + SN["anon_link"]}))
    add(_c("clean-known-roles", ["r.rst"], None, {"r.rst": SN["known_role"]}))
    add(_c("clean-footnote", ["f.rst"], None, {"f.rst": SN["footnote_ok"]}))
    add(_c("clean-table", ["t.rst"], None, {"t.rst": SN["simple_table_ok"]}))
    add(_c("clean-block-quote", ["q.rst"], None, {"q.rst": SN["block_quote"]}))
    add(_c("clean-title-exact", ["e.rst"], None, {"e.rst": SN["title_exact"]}))
    add(_c("clean-trailing-ws", ["w.rst"], None, {"w.rst": SN["trailing_ws"]}))
    add(_c("clean-list-enum", ["le.rst"], None, {"le.rst": SN["list_ok"] + SN["enum_ok"]}))
    add(_c("clean-subst-with-prolog", ["--rst-prolog", PROLOG, "p.rst"], None, {"p.rst": SN["subst_use"]}))
    # --- нарушения (ожидаемый код 2) ---
    add(_c("viol-title-short", ["doc.rst"], None, {"doc.rst": SN["title_short"]}))
    add(_c("viol-title-short-json", ["--format", "json", "doc.rst"], None, {"doc.rst": SN["title_short"]}))
    add(_c("viol-title-short-unicode", ["u.rst"], None, {"u.rst": SN["unicode_title_short"]}))
    add(_c("viol-unknown-directive", ["doc.rst"], None, {"doc.rst": SN["unknown_directive"]}))
    add(_c("viol-unknown-role", ["doc.rst"], None, {"doc.rst": SN["unknown_role"]}))
    add(_c("viol-broken-link", ["doc.rst"], None, {"doc.rst": SN["broken_link"]}))
    add(_c("viol-broken-link-json", ["--format", "json", "doc.rst"], None, {"doc.rst": SN["broken_link"]}))
    add(_c("viol-undefined-subst", ["doc.rst"], None, {"doc.rst": SN["subst_undefined"]}))
    add(_c("viol-dup-explicit-target", ["doc.rst"], None, {"doc.rst": SN["dup_explicit"]}))
    add(_c("viol-unexpected-indent", ["doc.rst"], None, {"doc.rst": SN["unexpected_indent"]}))
    add(_c("viol-unclosed-emph", ["doc.rst"], None, {"doc.rst": SN["unclosed_emph"]}))
    add(_c("viol-unclosed-strong", ["doc.rst"], None, {"doc.rst": SN["unclosed_strong"]}))
    add(_c("viol-grid-table-malformed", ["doc.rst"], None, {"doc.rst": SN["grid_malformed"]}))
    add(_c("viol-simple-table-extra-col", ["doc.rst"], None, {"doc.rst": SN["simple_table_bad"]}))
    add(_c("viol-list-no-blank", ["doc.rst"], None, {"doc.rst": SN["list_break"]}))
    add(_c("viol-explicit-no-blank", ["doc.rst"], None, {"doc.rst": SN["explicit_no_blank"]}))
    add(_c("viol-literal-expected", ["doc.rst"], None, {"doc.rst": SN["literal_expected"]}))
    add(_c("viol-include-missing", ["doc.rst"], None, {"doc.rst": SN["include_missing"]}))
    add(_c("viol-footnote-missing", ["doc.rst"], None, {"doc.rst": SN["footnote_missing"]}))
    add(_c("viol-bullet-indent", ["doc.rst"], None, {"doc.rst": SN["bad_bullet_indent"]}))
    add(_c("viol-dangling-ref", ["doc.rst"], None, {"doc.rst": SN["dangling_ref"]}))
    # --- уровни ---
    add(_c("level-info-dup-hidden", ["doc.rst"], None, {"doc.rst": SN["dup_implicit"]}))
    add(_c("level-info-dup-shown", ["--level", "info", "doc.rst"], None, {"doc.rst": SN["dup_implicit"]}))
    add(_c("level-debug-dup-json", ["--level", "debug", "--format", "json", "doc.rst"], None,
           {"doc.rst": SN["dup_implicit"]}))
    add(_c("level-warning-explicit", ["--level", "warning", "doc.rst"], None,
           {"doc.rst": SN["title_short"] + SN["unknown_role"]}))
    add(_c("level-error-hides-warn", ["--level", "error", "doc.rst"], None,
           {"doc.rst": SN["title_short"] + SN["unknown_role"]}))
    add(_c("level-severe-clean-error-doc", ["--level", "severe", "doc.rst"], None,
           {"doc.rst": SN["unknown_role"]}))
    add(_c("level-error-json-mixed", ["--level", "error", "--format", "json", "doc.rst"], None,
           {"doc.rst": SN["title_short"] + SN["broken_link"] + SN["unclosed_emph"]}))
    add(_c("level-debug-mixed", ["--level", "debug", "doc.rst"], None,
           {"doc.rst": SN["dup_implicit"] + SN["unexpected_indent"]}))
    # --- формат json ---
    add(_c("json-clean-empty-list", ["--format", "json", "doc.rst"], None, {"doc.rst": SN["title_ok"]}))
    add(_c("json-mixed-errors", ["--format", "json", "doc.rst"], None,
           {"doc.rst": SN["unknown_directive"] + SN["subst_undefined"]}))
    add(_c("json-text-explicit", ["--format", "text", "doc.rst"], None, {"doc.rst": SN["unknown_role"]}))
    # --- --rst-prolog ---
    add(_c("prolog-defines-subst", ["--rst-prolog", PROLOG, "doc.rst"], None, {"doc.rst": SN["subst_use"]}))
    add(_c("prolog-missing-subst", ["doc.rst"], None, {"doc.rst": SN["subst_use"]}))
    add(_c("prolog-bad-directive", ["--rst-prolog", PROLOG_BAD, "doc.rst"], None, {"doc.rst": SN["title_ok"]}))
    add(_c("prolog-json-errors", ["--rst-prolog", PROLOG_BAD, "--format", "json", "doc.rst"], None,
           {"doc.rst": SN["unknown_role"]}))
    add(_c("prolog-with-level-info", ["--rst-prolog", PROLOG, "--level", "info", "doc.rst"], None,
           {"doc.rst": SN["subst_use"] + SN["dup_implicit"]}))
    # --- несколько файлов и каталоги ---
    add(_c("multi-two-files", ["a.rst", "b.rst"], None,
           {"a.rst": SN["title_ok"], "b.rst": SN["unknown_role"]}))
    add(_c("multi-reverse-order", ["b.rst", "a.rst"], None,
           {"a.rst": SN["title_ok"], "b.rst": SN["unknown_role"]}))
    add(_c("multi-both-clean", ["a.rst", "b.rst"], None,
           {"a.rst": SN["title_ok"], "b.rst": SN["code_block"]}))
    add(_c("dir-one-rst-with-txt", ["docs"], None,
           {"docs/a.rst": SN["unknown_directive"], "docs/notes.txt": SN["unknown_role"]}))
    add(_c("dir-nested-one-rst", ["docs"], None, {"docs/sub/x.rst": SN["title_short"]}))
    add(_c("dir-no-rst-files", ["docs"], None, {"docs/readme.txt": SN["unknown_role"]}))
    add(_c("dir-trailing-slash", ["docs/"], None, {"docs/a.rst": SN["broken_link"]}))
    add(_c("dir-json-clean", ["--format", "json", "docs"], None, {"docs/a.rst": SN["title_ok"]}))
    add(_c("dir-and-file-mixed", ["a.rst", "docs"], None,
           {"a.rst": SN["unknown_role"], "docs/b.rst": SN["title_short"]}))
    # --- ошибки аргументов и файлов ---
    add(_c("err-path-not-found", ["nope.rst"], None, {}))
    add(_c("err-path-after-valid", ["a.rst", "nope.rst"], None, {"a.rst": SN["unknown_role"]}))
    add(_c("err-level-invalid", ["--level", "fatal", "doc.rst"], None, {"doc.rst": SN["title_ok"]}))
    add(_c("err-format-invalid", ["--format", "xml", "doc.rst"], None, {"doc.rst": SN["title_ok"]}))
    add(_c("err-no-paths", [], None, {}))
    add(_c("err-level-no-value", ["doc.rst", "--level"], None, {"doc.rst": SN["title_ok"]}))
    add(_c("err-binary-not-utf8", ["bin.rst"], None, {"bin.rst": _b64(b"\xff\xfe\x00bad\n")}))
    return h


def _pick_options(rng, out_opts):
    if rng.random() < 0.3:
        out_opts += ["--format", rng.choice(["text", "json"])]
    if rng.random() < 0.5:
        out_opts += ["--level", rng.choice(["debug", "info", "warning", "error", "severe"])]
    prolog = None
    if rng.random() < 0.15:
        prolog = PROLOG
        out_opts[:0] = ["--rst-prolog", PROLOG]
    return prolog


def _gen(rng, out, seen, limit):
    while len(out) < limit:
        n = rng.randint(1, 3)
        names = []
        for _ in range(n):
            pool = VIOL if rng.random() < 0.6 else CLEAN
            names.append(rng.choice(pool))
        text = "\n".join(SN[x] for x in names)
        if len(text) > 1500:
            continue
        opts = []
        _pick_options(rng, opts)
        shape = rng.choice(["one", "one", "one", "two", "dir"])
        if shape == "one":
            files = {"doc.rst": text}
            args = opts + ["doc.rst"]
        elif shape == "two":
            other = SN[rng.choice(VIOL + CLEAN)]
            files = {"a.rst": text, "b.rst": other}
            args = opts + ["a.rst", "b.rst"]
        else:
            files = {"docs/a.rst": text}
            if rng.random() < 0.4:
                files["docs/other.txt"] = SN[rng.choice(VIOL)]
            args = opts + ["docs"]
        kind = "gen-%s-%s" % (shape, "+".join(sorted(set(names)))[:60])
        case = _c(kind, args, None, files)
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
