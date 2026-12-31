use std::env;
use std::ffi::OsString;
use std::io::{self, Write};
use std::process::exit;

const LONG_OPTS: [&str; 3] = ["zero", "help", "version"];

const HELP: &str = "Usage: dirname [OPTION] NAME...
Output each NAME with its last non-slash component and trailing slashes
removed; if NAME contains no /'s, output '.' (meaning the current directory).

  -z, --zero     end each output line with NUL, not newline
      --help     display this help and exit
      --version  output version information and exit

Examples:
  dirname /usr/bin/          -> \"/usr\"
  dirname dir1/str dir2/str  -> \"dir1\" followed by \"dir2\"
  dirname stdio.h            -> \".\"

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

fn fail(msg: &[u8]) -> ! {
    let mut e = io::stderr();
    let _ = e.write_all(b"dirname: ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\nTry 'dirname --help' for more information.\n");
    exit(1);
}

fn dir_part(p: &[u8]) -> &[u8] {
    let mut end = p.len();
    while end > 0 && p[end - 1] == b'/' {
        end -= 1;
    }
    if end == 0 {
        return if p.is_empty() { b"." } else { b"/" };
    }
    match p[..end].iter().rposition(|&c| c == b'/') {
        None => b".",
        Some(s) => {
            let mut e = s;
            while e > 0 && p[e - 1] == b'/' {
                e -= 1;
            }
            if e == 0 { b"/" } else { &p[..e] }
        }
    }
}

fn main() {
    let args: Vec<OsString> = env::args_os().collect();
    let posix = env::var_os("POSIXLY_CORRECT").is_some();
    let mut zero = false;
    let mut operands: Vec<OsString> = Vec::new();
    let mut options_done = false;
    let mut i = 1;
    while i < args.len() {
        let arg = args[i].as_encoded_bytes();
        i += 1;
        if options_done || arg.len() < 2 || arg[0] != b'-' {
            operands.push(args[i - 1].clone());
            if posix {
                options_done = true;
            }
            continue;
        }
        if arg == b"--" {
            options_done = true;
            continue;
        }
        if arg.starts_with(b"--") {
            let body = &arg[2..];
            let (name, has_val) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], true),
                None => (body, false),
            };
            let exact = LONG_OPTS.iter().find(|o| o.as_bytes() == name);
            let opt = match exact {
                Some(o) => *o,
                None => {
                    let cands: Vec<&str> = LONG_OPTS
                        .iter()
                        .copied()
                        .filter(|o| o.as_bytes().starts_with(name))
                        .collect();
                    match cands.len() {
                        0 => {
                            let mut m = b"unrecognized option '".to_vec();
                            m.extend_from_slice(arg);
                            m.push(b'\'');
                            fail(&m);
                        }
                        1 => cands[0],
                        _ => {
                            let mut m = b"option '".to_vec();
                            m.extend_from_slice(arg);
                            m.extend_from_slice(b"' is ambiguous; possibilities:");
                            for c in &cands {
                                m.extend_from_slice(b" '--");
                                m.extend_from_slice(c.as_bytes());
                                m.push(b'\'');
                            }
                            fail(&m);
                        }
                    }
                }
            };
            if has_val {
                let mut m = b"option '--".to_vec();
                m.extend_from_slice(opt.as_bytes());
                m.extend_from_slice(b"' doesn't allow an argument");
                fail(&m);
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
            continue;
        }
        // short option cluster
        for &c in &arg[1..] {
            match c {
                b'z' => zero = true,
                _ => {
                    let mut m = b"invalid option -- '".to_vec();
                    m.push(c);
                    m.push(b'\'');
                    fail(&m);
                }
            }
        }
    }

    if operands.is_empty() {
        fail(b"missing operand");
    }

    let term = if zero { 0u8 } else { b'\n' };
    let mut out: Vec<u8> = Vec::new();
    for op in &operands {
        let op: &[u8] = op.as_encoded_bytes();
        out.extend_from_slice(dir_part(op));
        out.push(term);
    }
    print_out(&out);
    exit(0);
}

fn print_out(b: &[u8]) {
    let mut o = io::stdout().lock();
    if o.write_all(b).and_then(|_| o.flush()).is_err() {
        let _ = io::stderr().write_all(b"dirname: write error\n");
        exit(1);
    }
}
