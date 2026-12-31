# cprepro notes (reference = GNU cpp -E output, GCC diagnostics)
Cases: /cases/<name>/{cmd,stdin,stdout,stderr,code}; run `sh cmd`. Files in cmd's files/ dir. Exit 1 on error.
Stdout format = GCC -E: first lines `# 0 "<main>"`, `# 0 "<built-in>"`, `# 0 "<command-line>"`, then `# 1 "<main>"`.
Include: `# 1 "f.h" 1` enter, `# N "parent" 2` leave; sysp adds ` 3 4`. stdc-predef.h auto-included if found in include dirs (then `# 0 "<command-line>" 2` after it).
Output = port of libcpp: contexts+padding tokens (macro.c), c-ppoutput.c scan_translation_unit/cb_line_change/maybe_print_line (<8 lines -> newlines else marker).
Stderr = GCC style `file:line:col: error: msg [-Wflag]` + source line `%4d | src` + caret line `     | ` + spaces + `^~~`.
Files written: src/tok.rs (Tok, flags PREV_WHITE/NO_EXPAND/PASTE_LEFT/BOL/STRINGIFY/DIGRAPH, canon()), src/lexer.rs (Buffer: splice/trigraph-aware lex()).
TODO: lexer lex() needs stop_nl param (don't consume newline in directives); pp.rs, macro.rs, directive.rs, expr.rs, printer, main.rs.
