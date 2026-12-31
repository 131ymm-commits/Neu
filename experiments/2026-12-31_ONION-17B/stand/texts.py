"""Все слова, которые получают модели. Ветви отличаются только абзацем ARM; остальное у них одинаково."""

LIMITS = '''Limits: {calls} tool calls for the whole work, and {reply} tokens for one reply, thinking included, so write long files in pieces. Your context holds {context} tokens. When it is full, you start again from the task text with an empty memory, and only the files in /work stay: view only what you need and save your work early. You are told when a limit is near.
Keep working until everything asked for is done, then stop with one short sentence. Do not write documents or features that were not asked for.'''

SHELL = '''You are a software engineer working in a Linux container that has no network access. Rust 1.101 with cargo is installed; nothing else can be installed.
Each bash command runs in a new shell; the current directory is kept between commands. A command is stopped after 180 seconds, and background processes do not survive it.
'''

SYSTEM = SHELL + '''The run_checks tool builds your program, runs the example cases and reports the failures. Call it as often as you like.
The examples are only a sample. Your work will be judged on other cases: standard output and exit code must match exactly; the text of error messages is compared too, but separately. Never hard-code the examples.
''' + LIMITS

TASK = '''Write the command-line utility `{prog}` in Rust. It must behave exactly like `{prog}` of GNU coreutils 9.7 in the C locale (LC_ALL=C); other locales are not tested.

In /work you have:
- manual.txt: the chapter of the GNU manual about `{prog}`, the sections it refers to, and the parts common to all utilities;
- examples.txt: {count} example cases with the command line, the input files, the expected output and the exit code;
- Cargo.toml and src/main.rs: an empty program that builds. The binary must be called `{prog}`.

`{prog}` itself is not installed here{twins}. The other GNU utilities of the same version are installed. Run them to learn the habits of the family: how options are read, what is an error and how it is worded, which numbers are accepted, how input is opened.

{arm}

The program is built with `cargo build --release`. It must do the work itself, without starting other programs.'''

ARM = {
    "scratch": "Use only the Rust standard library: no other packages are available.",
    "crates": "Rust packages are available offline: any crate in /opt/crates can be added to Cargo.toml in the usual way. Among them are clap, memchr, bstr, regex and `uucore`, the library that "
              "the uutils project wrote for this very family of utilities. /opt/utils holds the sources of other uutils utilities that are built on it. Use what helps; you do not have to use any of it.",
    "kit": "Use only the Rust standard library: no other packages are available. In /kit there is a kit of ready pieces: small Rust files written for this family of utilities and checked against the "
           "GNU ones. Read /kit/README.md first: it lists the pieces and what each of them promises. Copy the pieces that help into src/ and change them as you need; you do not have to use any of it.",
    "notes": "Use only the Rust standard library: no other packages are available. In /notes there are notes about the habits of this family of utilities, checked against the GNU ones. Read "
             "/notes/README.md first: it lists the notes and what each of them is about. Use what helps; you do not have to use any of it.",
}

DIGEST_SYSTEM = SHELL + '''The run_checks tool builds the kit, runs all its tests and reports what is missing. Call it as often as you like.
''' + LIMITS

DIGEST = '''Make a kit of ready pieces for programmers who will write more utilities of one family.

The family is GNU coreutils 9.7 in the C locale: small command-line programs. Soon other programmers will write utilities of this family that you do not see here. They write in Rust, with the standard library only, from the chapter of the manual about the utility and ten example cases, and they are judged by the utility's own GNU tests: standard output and exit code must match exactly. Their budget is tight: every line they read costs them, and so does every habit of the family they do not know about. The kit must save them both.

You have:
- /opt/utils: sources of utilities of this family, rewritten in Rust by the uutils project, and /opt/crates/uucore: the library they share. This is the material to take apart;
- these GNU utilities, installed and live: {live}. They are the judge of what is right; the sources may be wrong. Some other programs here, such as head, tail, sort or wc, are BusyBox: they serve your shell and prove nothing about GNU;
- /opt/manual/<utility>.txt: the manual of each of them;
- /opt/errors.txt: what programmers got wrong when they wrote these utilities without a kit. This shows what is really needed;
- /work: an empty library crate called `kit`, where you make the kit.

Take the sources apart and rebuild, in your own short form, what a new utility of the family will need again. The kit is:
- /work/src/<piece>.rs: one piece in one file, standard library only, made to be copied into another program and changed there. If it needs another piece, its card says so. Declare the pieces in src/lib.rs.
- The head of the file is its card, in `//!` lines, with these headings: `Promises:` what it does, exactly; `Does not promise:` where it stops; `Example:` a few lines of use; `From:` the files it was made from; `Checked:` against which live utility and on what inputs. The card is also given out alone, without the code, so it must be useful by itself.
- /work/tests/<piece>.rs: the judge of the piece. It compares the piece with the live GNU utilities on many inputs, odd ones among them; it does not repeat what you believe.
- /work/README.md: read first by everyone, so no longer than 80 lines. One line for each piece: its name and when to take it. Then the habits of the family that need no code but are easily missed, each one seen by you on the live utilities.

Rules: no piece without a judge. What only one utility needs is not a piece. Do not write whole utilities. Six to twelve pieces are enough; a short piece that is right is worth more than a long one that can do everything.

The kit is accepted by a machine: each piece is spoiled in one place at a time, and its judge must notice at least three spoils of every four; a piece whose judge does not notice them is thrown out.'''

REPAIR = '''

---
You have already made the kit in /work, and the machine has checked it. Its report:

{report}

Repair it. For each spoil that was not noticed, make the judge of the piece notice it, or simplify the piece so that the place is gone. Throw out the pieces that are not worth it, and their lines in README.md. Look at the files first: you remember nothing.'''
