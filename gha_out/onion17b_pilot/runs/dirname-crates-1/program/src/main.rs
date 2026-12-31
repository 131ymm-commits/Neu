use std::ffi::OsString;
use std::io::{self, Write};
use std::os::unix::ffi::OsStringExt;
use std::process::exit;

const PROG: &str = "dirname";

const HELP: &str = "Usage: dirname [OPTION] NAME...
Output each NAME with its last non-slash component and trailing slashes
removed; if NAME contains no /'s, output '.' (meaning the current directory).

  -z, --zero     end each output line with NUL, not newline
      --help     display this help and exit
      --version  output version information and exit

Examples:
  dirname /usr/bin/          -> \"/usr\"
  dirname dir1/str dir2/str  -> \"dir1\" followed by \"dir2\"
  dirname stdin              -> \".\"

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Report any translation bugs to <https://translationproject.org/team/>
Full documentation <https://www.gnu.org/software/coreutils/dirname>
or available locally via: info '(coreutils) dirname invocation'
";

const VERSION: &str = "dirname (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David MacKenzie.
";

fn fail_usage() -> ! {
    eprintln!("Try '{} --help' for more information.", PROG);
    exit(1);
}

/// Length of the directory part of `path` (GNU dir_len semantics on POSIX).
fn dir_len(path: &[u8]) -> usize {
    let is_slash = |b: u8| b == b'/';
    // Prefix: keep a single leading slash as a root that is never stripped.
    let prefix = if !path.is_empty() && is_slash(path[0]) { 1 } else { 0 };
    // Start of the last component (leading slashes skipped).
    let mut base = 0;
    while base < path.len() && is_slash(path[base]) {
        base += 1;
    }
    let mut p = base;
    let mut last_was_slash = false;
    while p < path.len() {
        if is_slash(path[p]) {
            last_was_slash = true;
        } else if last_was_slash {
            base = p;
            last_was_slash = false;
        }
        p += 1;
    }
    let mut length = base;
    while prefix < length {
        if !is_slash(path[length - 1]) {
            break;
        }
        length -= 1;
    }
    length
}

fn dir_name(path: &[u8]) -> &[u8] {
    let len = dir_len(path);
    if len == 0 { b"." } else { &path[..len] }
}

const LONG_OPTS: [&str; 3] = ["zero", "help", "version"];

fn main() {
    let args: Vec<OsString> = std::env::args_os().skip(1).collect();
    let posixly = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut zero = false;
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let mut options_done = false;

    let mut i = 0;
    while i < args.len() {
        let arg = args[i].clone().into_vec();
        i += 1;
        if options_done {
            operands.push(arg);
            continue;
        }
        if arg == b"--" {
            options_done = true;
            continue;
        }
        if arg.len() > 2 && arg.starts_with(b"--") {
            let body = &arg[2..];
            let (name, value) = match body.iter().position(|&b| b == b'=') {
                Some(p) => (&body[..p], Some(&body[p + 1..])),
                None => (body, None),
            };
            let name = String::from_utf8_lossy(name).into_owned();
            let matches: Vec<&str> = LONG_OPTS
                .iter()
                .copied()
                .filter(|o| o.starts_with(name.as_str()))
                .collect();
            let full = matches
                .iter()
                .copied()
                .find(|o| *o == name)
                .or(if matches.len() == 1 { Some(matches[0]) } else { None });
            match full {
                None => {
                    let text = String::from_utf8_lossy(&arg).into_owned();
                    if matches.is_empty() {
                        eprintln!("{}: unrecognized option '{}'", PROG, text);
                    } else {
                        eprintln!("{}: option '{}' is ambiguous", PROG, text);
                    }
                    fail_usage();
                }
                Some(opt) => {
                    if value.is_some() {
                        eprintln!("{}: option '--{}' doesn't allow an argument", PROG, opt);
                        fail_usage();
                    }
                    match opt {
                        "zero" => zero = true,
                        "help" => {
                            print_out(HELP.as_bytes());
                            exit(0);
                        }
                        _ => {
                            print_out(VERSION.as_bytes());
                            exit(0);
                        }
                    }
                }
            }
            continue;
        }
        if arg.len() > 1 && arg[0] == b'-' {
            for &c in &arg[1..] {
                match c {
                    b'z' => zero = true,
                    _ => {
                        let ch = String::from_utf8_lossy(&[c]).into_owned();
                        eprintln!("{}: invalid option -- '{}'", PROG, ch);
                        fail_usage();
                    }
                }
            }
            continue;
        }
        operands.push(arg);
        if posixly {
            options_done = true;
        }
    }

    if operands.is_empty() {
        eprintln!("{}: missing operand", PROG);
        fail_usage();
    }

    let term: &[u8] = if zero { b"\0" } else { b"\n" };
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for op in &operands {
        let res = (|| -> io::Result<()> {
            out.write_all(dir_name(op))?;
            out.write_all(term)
        })();
        if res.is_err() {
            write_error();
        }
    }
    if out.flush().is_err() {
        write_error();
    }
    exit(0);
}

fn print_out(bytes: &[u8]) {
    let mut out = io::stdout().lock();
    if out.write_all(bytes).and_then(|_| out.flush()).is_err() {
        write_error();
    }
}

fn write_error() -> ! {
    eprintln!("{}: write error", PROG);
    exit(1);
}
