r"""ONION-01, раздел 3: случаи для программы ydiff (1.5, коммит bbb183556496).

Все случаи — вход на стандартном вводе (unified diff). Для вывода с цветом — всегда
`-c always -p cat` (без `less`); без `-c always` вход печатается как есть.

Ветки ydiff.py, достижимые по справке и исходнику:
- DiffParser: `--- `/`+++ ` (новый файл, новый кусок), `@@` с счётчиками и без (`-1`),
  функциональный контекст после `@@`, новые и удалённые файлы (`/dev/null`),
  переименования без содержимого (только заголовки), бинарные файлы, `Only in`,
  `\ No newline at end of file` внутри и после куска, пустая строка внутри куска,
  svn-шапка `Index:`/`====`, неполный кусок, за которым идёт следующий файл;
- ошибки: неверный `@@` (RuntimeError), одна строка `--- ` (AssertionError);
- DiffMarker: unified и side-by-side; ширина `-w` (20, 40, 60, 80, 0, отрицательная),
  `--nowrap`, табуляции (`-t` 2, 4, 8 и 0 — деление на ноль при табе), широкие CJK,
  эмодзи, длинные строки, замены с подсветкой слов, несколько похожих строк подряд;
- темы `default`, `dark`, `light`; неизвестная тема — ошибка до разбора;
- `-p`: `cat`, `cat -n` через `--pager-options`; несуществующий `-p` — ошибка;
- passthrough: `-c never`, `-c auto` (stdout не tty), неизвестное значение `-c`,
  позиционный файл и неизвестный ключ при вводе из stdin (игнорируются).

Не трогаются: `-h`, `--version` (запрещены памяткой); `_revision_control_probe`,
`-l` без stdin, VCS-ветки `_VCS_INFO` и `_check_command_status` — достижимы только
при stdin, не являющемся файлом или каналом (в раннере это не получить); `_decode`
ветка latin1 — вход stdin текстовый, байты не передать; `_all_themes` с пользовательским
themes.ini — зависит от домашнего каталога; `_trap_interrupts` (сигналы).

Случайность — только random.Random(20261225).
"""

import json
import random

SEED = 20261225
COLOR = ["-c", "always", "-p", "cat"]
MAX_SBS = 300
MAX_SBS_NOWRAP = 500
MAX_UNI = 900
MAX_PASS = 1500


def _rng_hdr(start, n):
    return "%d" % start if n == 1 else "%d,%d" % (start, n)


def _H(old_start, new_start, lines):
    """Заголовок `@@` с правильными счётчиками (считаются по префиксам строк)."""
    old_n = sum(1 for x in lines if x[:1] in (" ", "-"))
    new_n = sum(1 for x in lines if x[:1] in (" ", "+"))
    head = "@@ -%s +%s @@" % (_rng_hdr(old_start, old_n), _rng_hdr(new_start, new_n))
    return [head] + list(lines)


def _join(parts):
    return "\n".join(parts) + "\n"


def _c(kind, args=(), stdin=None, files=None):
    return {"kind": kind, "args": list(args), "stdin": stdin, "files": dict(files or {})}


S_REPLACE = _join(["--- a/config.py", "+++ b/config.py"] + _H(1, 1, [
    " import os", "-DEBUG = False", "+DEBUG = True", " LEVEL = 3"]))

S_INSERT = _join(["--- a/list.txt", "+++ b/list.txt"] + _H(2, 2, [
    " one", " two", "+three", "+four", " five"]))

S_DELETE = _join(["--- a/list.txt", "+++ b/list.txt"] + _H(1, 1, [
    "-alpha", "-beta", " gamma"]))

S_SIMILAR = _join(["--- a/calc.py", "+++ b/calc.py"] + _H(1, 1, [
    "-    return a + b", "-    return a - b", "-    return a * b", "-    return a / b",
    "+    return float(a) + b", "+    return float(a) - b",
    "+    return float(a) * b", "+    return float(a) / b"]))

S_MULTIHUNK = _join(["--- a/app.py", "+++ b/app.py"]
                    + _H(1, 1, [" import sys", " ", "-def main():", "+def main(argv):", "     pass"])
                    + _H(20, 20, [" x = 1", "-y = 2", "+y = 3", " z = 4"]))

S_GIT_MULTI = "\n".join([
    "diff --git a/mod.txt b/mod.txt",
    "index 1111111..2222222 100644",
    "--- a/mod.txt",
    "+++ b/mod.txt",
    *_H(1, 1, [" keep", "-was", "+now", " tail"]),
    "diff --git a/new.txt b/new.txt",
    "new file mode 100644",
    "index 0000000..3333333",
    "--- /dev/null",
    "+++ b/new.txt",
    *_H(0, 1, ["+hello", "+world"]),
    "diff --git a/gone.txt b/gone.txt",
    "deleted file mode 100644",
    "index 4444444..0000000",
    "--- a/gone.txt",
    "+++ /dev/null",
    *_H(1, 0, ["-bye"]),
]) + "\n"

S_NEW = _join(["diff --git a/fresh.md b/fresh.md", "new file mode 100644",
               "--- /dev/null", "+++ b/fresh.md"] + _H(0, 1, ["+# Title", "+", "+text"]))

S_DEL = _join(["diff --git a/old.md b/old.md", "deleted file mode 100644",
               "--- a/old.md", "+++ /dev/null"] + _H(1, 0, ["-# Old", "-gone"]))

S_RENAME = _join(["diff --git a/old.txt b/new.txt", "similarity index 100%",
                  "rename from old.txt", "rename to new.txt"])

S_RENAME_CHG = _join(["diff --git a/a.txt b/b.txt", "similarity index 80%",
                      "rename from a.txt", "rename to b.txt", "index 1111111..2222222 100644",
                      "--- a/a.txt", "+++ b/b.txt"]
                     + _H(1, 1, [" keep", "-old line", "+new line", " end"]))

S_BIN = _join(["diff --git a/logo.png b/logo.png", "index 1111111..2222222 100644",
               "Binary files a/logo.png and b/logo.png differ"])

S_ONLYIN = _join(["Only in dir1: only_here.txt", "Only in dir2: other.txt"])

S_NOEOL = _join(["--- a/x.txt", "+++ b/x.txt"]
                + _H(1, 1, ["-last", "+last changed", "\\ No newline at end of file"]))

S_NOEOL_INSIDE = _join(["--- a/y.txt", "+++ b/y.txt"]
                       + _H(1, 1, [" x", "-a", "\\ No newline at end of file", "+a"]))

S_SVN = _join(["Index: f.txt",
               "===================================================================",
               "--- f.txt\t(revision 3)", "+++ f.txt\t(working copy)"]
              + _H(1, 1, ["-old", "+new"]))

S_DIFFU = _join(["--- a.txt\t2026-01-01 10:00:00.000000000 +0000",
                 "+++ b.txt\t2026-01-02 10:00:00.000000000 +0000"]
                + _H(1, 1, [" a", "-b", "+c", " d"]))

_func_hunk = _H(10, 10, [" def run():", "-    x = 1", "+    x = 2", " return x"])
_func_hunk[0] = _func_hunk[0] + " def run():"
S_FUNC = _join(["diff --git a/m.py b/m.py", "--- a/m.py", "+++ b/m.py"] + _func_hunk)

S_TABS = _join(["--- a/t.go", "+++ b/t.go"]
               + _H(1, 1, ["-\tif x {", "+\tif y {", " \t\treturn 1", " \t}"]))

S_CJK = _join(["--- a/n.txt", "+++ b/n.txt"]
              + _H(1, 1, ['-名前 = "太郎"', '+名前 = "花子"', " 年齢 = 20", '+住所 = "東京都世田谷区"']))

S_LONG = _join(["--- a/long.txt", "+++ b/long.txt"]
               + _H(1, 1, ["-" + "word " * 20 + "end", "+" + "word " * 20 + "END"]))

S_UNI = _join(["--- a/u.txt", "+++ b/u.txt"]
              + _H(1, 1, ["-Привет 🙂 mundo", "+Привет 🙂 mundo!", " Ωmega"]))

S_CRLF = "--- a/w.txt\r\n+++ b/w.txt\r\n@@ -1 +1 @@\r\n-old\r\n+new\r\n"

S_EMPTYCTX = _join(["--- a/b.txt", "+++ b/b.txt", "@@ -1,3 +1,3 @@", " a", "", "-c", "+d"])

S_BADMETA = _join(["--- a/x", "+++ b/x", "@@ -x,y +1 @@", "-a", "+b"])

S_TRUNC = _join(["--- a/only.txt"])

S_INCOMPLETE = _join(["--- a/one.txt", "+++ b/one.txt", "@@ -1,3 +1,3 @@",
                      "-a", "+b", " c",
                      "--- a/two.txt", "+++ b/two.txt", "@@ -1 +1 @@", "-x", "+y"])


def _hand():
    h = []
    add = h.append
    # --- passthrough: вход печатается как есть ---
    add(_c("pass-default", [], S_REPLACE))
    add(_c("pass-never", ["-c", "never"], S_REPLACE))
    add(_c("pass-auto", ["-c", "auto"], S_REPLACE))
    add(_c("pass-unknown-color", ["-c", "sometimes"], S_REPLACE))
    add(_c("pass-unified-flag", ["-u"], S_REPLACE))
    add(_c("pass-unknown-option", ["--frobnicate"], S_REPLACE))
    add(_c("pass-positional-ignored", ["missing.diff"], S_REPLACE))
    add(_c("pass-svn", [], S_SVN))
    add(_c("pass-binary", [], S_BIN))
    add(_c("pass-rename-only", [], S_RENAME))
    add(_c("pass-empty", [], ""))
    add(_c("pass-theme-only", ["--theme", "dark"], S_INSERT))
    # --- цвет, side-by-side по умолчанию ---
    add(_c("sbs-replace", COLOR, S_REPLACE))
    add(_c("sbs-explicit-s-flag", COLOR + ["-s"], S_REPLACE))
    add(_c("sbs-explicit-s-w20", COLOR + ["-s", "-w", "20"], S_SIMILAR))
    add(_c("sbs-insert", COLOR, S_INSERT))
    add(_c("sbs-delete", COLOR, S_DELETE))
    add(_c("sbs-similar-lines", COLOR, S_SIMILAR))
    add(_c("sbs-multihunk", COLOR, S_MULTIHUNK))
    add(_c("sbs-multifile-git", COLOR, S_GIT_MULTI))
    add(_c("sbs-new-file", COLOR, S_NEW))
    add(_c("sbs-deleted-file", COLOR, S_DEL))
    add(_c("sbs-rename-only", COLOR, S_RENAME))
    add(_c("sbs-rename-change", COLOR, S_RENAME_CHG))
    add(_c("sbs-binary", COLOR, S_BIN))
    add(_c("sbs-only-in", COLOR, S_ONLYIN))
    add(_c("sbs-no-eol-marker", COLOR, S_NOEOL))
    add(_c("sbs-no-eol-inside", COLOR, S_NOEOL_INSIDE))
    add(_c("sbs-svn", COLOR, S_SVN))
    add(_c("sbs-diff-u-timestamps", COLOR, S_DIFFU))
    add(_c("sbs-function-context", COLOR, S_FUNC))
    add(_c("sbs-tabs", COLOR, S_TABS))
    add(_c("sbs-tabs-t2", COLOR + ["-t", "2"], S_TABS))
    add(_c("sbs-tabs-t4", COLOR + ["-t", "4"], S_TABS))
    add(_c("sbs-cjk", COLOR, S_CJK))
    add(_c("sbs-cjk-w20", COLOR + ["-w", "20"], S_CJK))
    add(_c("sbs-unicode-mix", COLOR, S_UNI))
    add(_c("sbs-crlf", COLOR, S_CRLF))
    add(_c("sbs-blank-context-line", COLOR, S_EMPTYCTX))
    add(_c("sbs-incomplete-hunk-next-file", COLOR, S_INCOMPLETE))
    add(_c("sbs-empty-input", COLOR, ""))
    # --- ширина, перенос, табы ---
    add(_c("sbs-long-line", COLOR, S_LONG))
    add(_c("sbs-long-line-nowrap", COLOR + ["--nowrap"], S_LONG))
    add(_c("sbs-wrap-deprecated-flag", COLOR + ["--wrap"], S_LONG))
    add(_c("sbs-long-line-w20", COLOR + ["-w", "20"], S_LONG))
    add(_c("sbs-long-line-w40", COLOR + ["-w", "40"], S_LONG))
    add(_c("sbs-long-line-w60", COLOR + ["-w", "60"], S_LONG))
    add(_c("sbs-long-line-w80", COLOR + ["-w", "80"], S_LONG))
    add(_c("sbs-w20-replace", COLOR + ["-w", "20"], S_REPLACE))
    add(_c("sbs-w40-similar", COLOR + ["-w", "40"], S_SIMILAR))
    add(_c("sbs-w60-multihunk", COLOR + ["--width=60"], S_MULTIHUNK))
    add(_c("sbs-w80-git-multi", COLOR + ["-w", "80"], S_GIT_MULTI))
    add(_c("sbs-w0-auto", COLOR + ["-w", "0"], S_REPLACE))
    add(_c("sbs-w-negative-auto", COLOR + ["-w", "-5"], S_REPLACE))
    add(_c("sbs-nowrap-w40-cjk", COLOR + ["--nowrap", "-w", "40"], S_CJK))
    add(_c("sbs-nowrap-tabs", COLOR + ["--no-wrap"], S_TABS))
    add(_c("uni-tabs-not-expanded", COLOR + ["-u"], S_TABS))
    # --- unified ---
    add(_c("uni-replace", COLOR + ["-u"], S_REPLACE))
    add(_c("uni-insert", COLOR + ["-u"], S_INSERT))
    add(_c("uni-delete", COLOR + ["-u"], S_DELETE))
    add(_c("uni-similar-lines", COLOR + ["-u"], S_SIMILAR))
    add(_c("uni-binary", COLOR + ["-u"], S_BIN))
    add(_c("uni-multifile", COLOR + ["-u"], S_GIT_MULTI))
    add(_c("uni-rename-only", COLOR + ["-u"], S_RENAME))
    add(_c("uni-cjk", COLOR + ["-u"], S_CJK))
    add(_c("uni-function-context", COLOR + ["-u"], S_FUNC))
    add(_c("uni-no-eol", COLOR + ["-u"], S_NOEOL))
    add(_c("uni-svn", COLOR + ["-u"], S_SVN))
    add(_c("uni-theme-dark", COLOR + ["-u", "--theme", "dark"], S_SIMILAR))
    add(_c("uni-theme-light", COLOR + ["-u", "--theme", "light"], S_INSERT))
    # --- темы ---
    add(_c("sbs-theme-dark", COLOR + ["--theme", "dark"], S_REPLACE))
    add(_c("sbs-theme-light", COLOR + ["--theme", "light"], S_REPLACE))
    add(_c("sbs-theme-default", COLOR + ["--theme", "default"], S_REPLACE))
    add(_c("sbs-theme-dark-delete", COLOR + ["--theme", "dark"], S_DELETE))
    add(_c("sbs-theme-light-insert", COLOR + ["--theme", "light"], S_INSERT))
    # --- пейджер и прочие флаги ---
    add(_c("pager-cat-numbered", COLOR + ["--pager-options=-n"], S_REPLACE))
    add(_c("log-flag-with-stdin", COLOR + ["-l"], S_REPLACE))
    add(_c("positional-ignored-colored", COLOR + ["x.diff"], S_REPLACE))
    add(_c("unknown-option-ignored-colored", COLOR + ["--zzz"], S_REPLACE))
    add(_c("tab0-no-tabs", COLOR + ["-t", "0"], S_REPLACE))
    add(_c("unknown-color-passthrough-with-w", ["-c", "maybe", "-w", "40"], S_CJK))
    # --- ошибки ---
    add(_c("err-theme-unknown-plain", ["--theme", "solarized"], S_REPLACE))
    add(_c("err-theme-unknown-colored", COLOR + ["--theme", "DARK"], S_REPLACE))
    add(_c("err-width-not-int", COLOR + ["-w", "abc"], S_REPLACE))
    add(_c("err-width-equals-form", COLOR + ["-w=20"], S_REPLACE))
    add(_c("err-width-missing-value", COLOR + ["-w"], S_REPLACE))
    add(_c("err-tab-not-int", COLOR + ["-t", "x"], S_REPLACE))
    add(_c("err-tab-zero-with-tab", COLOR + ["-t", "0"], S_TABS))
    add(_c("err-bad-hunk-meta", COLOR, S_BADMETA))
    add(_c("err-truncated-old-path", COLOR, S_TRUNC))
    add(_c("err-pager-missing", COLOR + ["-p", "no-such-pager-xyz"], S_REPLACE))
    return h


_POOL = [
    "import os", "return a + b", "  pass", "\tindent tab", "x = 1", "y = 2",
    "word " * 18 + "end", "名前 = 太郎", "東京都世田谷区" * 3, "café ☕ ok", "Ωmega α β",
    "# header", "", "value: 3.5", "def f(x):", "    return x * 2", "- item", "+ plus",
]


def _line(rng):
    if rng.random() < 0.5:
        return rng.choice(_POOL)
    return "row %d %s" % (rng.randint(0, 99), rng.choice(["alpha", "beta", "γ", "δ-x"]))


def _mutate(rng, s):
    if not s:
        return s
    i = rng.randint(0, len(s))
    if rng.random() < 0.5:
        return s[:i] + rng.choice(["X", "é", "😀", "1"]) + s[i:]
    return s[:i] + s[i + 1:]


def _hunk_lines(rng):
    ops = []
    n = rng.randint(2, 6)
    for _ in range(n):
        ops.append(rng.choice([" ", " ", "-", "+"]))
    if "-" not in ops and "+" not in ops:
        ops[0] = "-"
    lines = []
    base = [_line(rng) for _ in ops]
    for op, text in zip(ops, base):
        if op == "-" and rng.random() < 0.4:
            lines.append("-" + text)
            lines.append("+" + _mutate(rng, text))
        else:
            lines.append(op + text)
    if rng.random() < 0.15:
        lines.append("\\ No newline at end of file")
    return lines


def _gen_diff(rng):
    parts = []
    nfiles = rng.randint(1, 2)
    for fi in range(nfiles):
        name = rng.choice(["src/a.py", "notes.txt", "config/x.yaml", "文件.txt", "doc.md"]) + str(fi)
        kind = rng.choice(["mod", "mod", "mod", "new", "del"])
        if kind == "new":
            parts += ["diff --git a/%s b/%s" % (name, name), "new file mode 100644",
                      "--- /dev/null", "+++ b/%s" % name]
            parts += _H(0, 1, ["+" + _line(rng), "+" + _line(rng)])
        elif kind == "del":
            parts += ["diff --git a/%s b/%s" % (name, name), "deleted file mode 100644",
                      "--- a/%s" % name, "+++ /dev/null"]
            parts += _H(1, 0, ["-" + _line(rng)])
        else:
            parts += ["diff --git a/%s b/%s" % (name, name), "index 1111111..2222222 100644",
                      "--- a/%s" % name, "+++ b/%s" % name]
            pos = rng.randint(1, 5)
            for _ in range(rng.randint(1, 2)):
                lines = _hunk_lines(rng)
                if not any(x[:1] in "+-" and not x.startswith("\\") for x in lines):
                    lines.append("+" + _line(rng))
                parts += _H(pos, pos, lines)
                pos += 10
    return "\n".join(parts) + "\n"


def _gen(rng, out, seen, limit):
    colour_opts = {"sbs": COLOR, "uni": COLOR + ["-u"], "pass": []}
    while len(out) < limit:
        mode = rng.choice(["sbs", "sbs", "uni", "pass"])
        args = list(colour_opts[mode])
        if mode == "pass" and rng.random() < 0.4:
            args = ["-c", "never"]
        if mode == "sbs":
            if rng.random() < 0.6:
                args += ["-w", str(rng.choice([20, 40, 60, 80, 0]))]
            if rng.random() < 0.2:
                args.append("--nowrap")
            if rng.random() < 0.3:
                args += ["-t", str(rng.choice([2, 4, 8]))]
        if mode == "uni" and rng.random() < 0.3:
            args += ["-t", str(rng.choice([2, 4]))]
        if mode != "pass" and rng.random() < 0.35:
            args += ["--theme", rng.choice(["dark", "light", "default"])]
        diff = _gen_diff(rng)
        cap = {"sbs": MAX_SBS_NOWRAP if "--nowrap" in args else MAX_SBS,
               "uni": MAX_UNI, "pass": MAX_PASS}[mode]
        if len(diff) > cap:
            continue
        kind = "gen-%s-%s" % (mode, "-".join(a.lstrip("-") for a in args if not a.isdigit())[:40] or "plain")
        case = _c(kind, args, diff)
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
