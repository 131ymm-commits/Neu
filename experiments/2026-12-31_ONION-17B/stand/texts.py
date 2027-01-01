"""Все слова, которые получают модели. Две ветви отличаются только абзацем KIT: строить из готового просят обе, одними словами. Слова о продолжении и сдаче — по образцу авторов MirrorCode."""

LIMITS = '''Limits: {calls} tool calls and a fixed sum of money for the whole work. The money usually runs out first; you are told when 70 % and 90 % of it is spent. One reply holds {reply} tokens, thinking included: what is over is cut off, so write long files in pieces. Your context holds {context} tokens. When it is full, you write a summary and go on with the task text and that summary alone; the files in /work stay. A full context is not the end of the work.
'''

SHELL = '''You are a software engineer working in a Linux container that has no network access. Rust 1.101 with cargo is installed; nothing else can be installed.
Each bash command runs in a new shell; the current directory is kept between commands. A command is stopped after 180 seconds, and background processes do not survive it.
'''

SYSTEM = SHELL + '''The run_checks tool builds your program, runs all the example cases and reports the failures. Call it as often as you like.
The example cases are only a part: your work will be judged on other cases of the same program. Never hard-code the examples.
''' + LIMITS + '''Work until all the example cases pass, then stop with one short sentence. You may stop earlier only if a later run_checks, 30 % of the money after your best one, is still no better; if you stop before that, you are asked to go on. Do not write documents or features that were not asked for.'''

TASK = '''Rewrite the command-line program `{name}` in Rust. For any input your program must answer exactly as the original does: the same standard output, the same standard error and the same exit code. The flags --version, --license and --help need not match.

You work without the original. You have:
- /docs: its documentation;
- /cases: {count} example cases, each in its own folder: `sh /cases/<case>/cmd` runs your program on it; `stdin` and `files/` are the input; `stdout`, `stderr` and `code` are what the original answered. If the documentation disagrees with the cases, the cases are right;
- /work: an empty program that builds. The binary must be called `{name}`; `cargo build --release` puts it at /build/release/{name}.

{about}
Your program must do the work itself, without starting other programs. It gets 2 seconds for each case.

Rust packages are available offline. Add them to Cargo.toml in the usual way; their sources are in /opt/crates. The best known ones:
{packages}
/opt/PACKAGES.txt names the others. /opt/utils holds the sources of the uutils utilities, GNU coreutils rewritten in Rust.
{kit}
Build the program from ready parts as far as they go. As soon as you have read the documentation, and before you write code of your own, choose from everything listed above what this program needs, bring it in and read what it promises. Change or wrap the parts until they answer exactly as this program does, and write by hand only what no part does. Throw a part out only when the cases show that it does not fit.

You will be judged by the share of the hidden cases that your program answers exactly. Get as many kinds of cases right as you can.'''

KIT = '''
/kit holds ready pieces for programs of this sort, taken from many programs, rebuilt short and checked. A piece is one Rust module, /kit/src/<piece>.rs, and the card at the head of the file says exactly what it promises; its tests, /kit/tests/<piece>.rs, show it at work. To use a piece, copy it (`cp /kit/src/<piece>.rs /work/src/`), write `#[allow(dead_code)] mod <piece>;` in main.rs and add its packages from /kit/Cargo.toml; the copy is yours to change. The pieces:
{shelf}'''

DIGEST_SYSTEM = SHELL + '''The run_checks tool builds the kit, runs the judge of every piece and says which pieces are whole. Call it as often as you like.
''' + LIMITS + '''Keep working until everything asked for is done, then stop with one short sentence. Do not write documents or features that were not asked for.'''

DIGEST = '''Make a kit of ready pieces for programmers who will rewrite command-line programs in Rust.

Soon other programmers will rewrite existing command-line programs that you do not see here, about twenty of them. The programs span different areas of computing: Unix utilities, data serialization and query tools, bioinformatics, interpreters, static analysis, cryptography, and compression. A programmer gets the documentation of one program and example cases: arguments, input, and the exact standard output, standard error and exit code. Hidden cases judge the result, and everything must match exactly. The budget is tight: every line a programmer reads or writes costs, and so does every attempt that does not build. The same Rust packages are available to them as to you. The kit must save them work and mistakes.

You have:
- /opt/crates: sources of the Rust packages; /opt/PACKAGES.txt: what they are; /opt/utils: sources of more than a hundred Unix utilities, rewritten in Rust by the uutils project. This is the material to take apart;
- this Linux with its ordinary programs (GNU coreutils, grep, perl, python3 with its standard library and others): live judges of what is right;
- /opt/errors.txt: what programmers got wrong when they rewrote two other programs without a kit;
- /work: an empty library crate called `kit`, where you make the kit.

Take the material apart and rebuild, in your own short form, what programs of these areas will need again and again, and what is slow or easy to get wrong with the packages alone. Prefer pieces that many of the programs will use, and pieces that save much writing. The kit is:
- /work/src/<piece>.rs: one piece in one file, small enough to be read and changed. It may use the packages (add them to /work/Cargo.toml) and other pieces. src/ has no subfolders, and src/lib.rs holds only `pub mod <piece>;` lines.
- The head of the file is its card, in `//!` lines, with these headings, each at the start of a line:
  `Take it when:` which need of a program it serves, in one line;
  `Call:` its main functions with their types, in one or two lines;
  `Promises:` what it does, exactly;
  `Does not promise:` where it stops;
  `Example:` a few lines of use that compile;
  `From:` what it was made from;
  `Checked:` against what and on what inputs.
- /work/tests/<piece>.rs: the judge of the piece. Where a live program or another implementation can say what is right, it compares the piece with it on many inputs, odd ones among them; it does not repeat what you believe. It must finish within 5 seconds. The judges run side by side, so a judge that needs files makes its own folder, named after the piece.

Only src/, tests/ and the dependencies in Cargo.toml belong to the kit; run_checks and the programmers see nothing else of /work. A piece may not read other files while it is built.

At first a programmer sees only a list of the pieces: the name, `Take it when:` and `Call:` of each, taken from the cards by a machine. The rest is read only if the piece looks useful.

Work piece by piece, the most useful first, and keep the kit whole after each: the work may be stopped at any moment after 80 % of its money is spent, and a piece that does not build or fails its judge at that moment is thrown out.

Rules: no piece without a judge. What only one program needs is not a piece. A plain wrapper around one call of a package is not a piece. Ten to twenty pieces are enough; a short piece that is right is worth more than a long one that can do everything.

The kit is accepted by a machine: each piece must build without warnings, and it is spoiled in one place at a time; its judge must notice at least three spoils of every four. A piece whose judge does not notice them is thrown out, and so is every piece that uses it, in its code or in its judge.'''

REPAIR = '''

---
You have already made the kit in /work, and the machine has checked it. Its report:

{report}

Repair it. For each spoil that was not noticed, make the judge of the piece notice it, or simplify the piece so that the place is gone. Delete the pieces that are not worth it: the file, the judge and the line in src/lib.rs. There is money for about fifteen calls, so take the most useful repairs first and put several files into one call. You start without any memory of making it, so look at the files first.'''

SUMMARY = '''Your context is full. Write a summary of the work now, without calling any tool: from your next reply on you will see only the task text and this summary. Be exact, and stay under 1500 words:
- what is written in /work: the files, their main parts, what works and what does not yet;
- what you have learned and would otherwise have to look up again: exact texts, formats, rules, numbers, function signatures;
- what still fails and why, and what you tried in vain;
- what to do next, step by step.
Do not call any tools while writing this summary; respond with text only.'''

NOT_WHOLE = '''That was not a whole summary: it was cut off, or a tool was called with it. Nothing of it is kept, so write the whole summary again from the beginning, shorter. '''

AGAIN = '''

---
You have already worked on this task. Your context was full, so you go on from here with your own summary. The files in /work are as you left them. Left: {money} % of the money and {calls} tool calls.

{summary}'''

NONE = '''(There is no summary. Look at the files in /work and call run_checks to see what is still missing.)'''

MORE = '''{left} % of the money is left. If more pieces would save the programmers work or mistakes, go on with the most useful one. If nothing more is worth adding, stop again with one short sentence.'''

GO_ON = '''The work is not over: {seen}, and {left} % of the money is left. Go on to the next step using your best judgement. If your context gets full, you will go on with your own summary.'''
