use std::env;
use std::ffi::OsString;
use std::io::{self, Write};
use std::os::unix::ffi::OsStringExt;
use std::process::exit;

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

Written by David MacKenzie and Jim Meyering.
";

fn fail_usage() -> ! {
    let _ = io::stdout().flush();
    eprint!("Try 'dirname --help' for more information.\n");
    exit(1);
}

fn bad(msg: &[u8]) -> ! {
    let mut e = io::stderr().lock();
    let _ = e.write_all(b"dirname: ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
    drop(e);
    fail_usage();
}

/// Directory part of a name, following GNU dirname semantics on Linux.
fn dir_part(p: &[u8]) -> Vec<u8> {
    let mut end = p.len();
    while end > 0 && p[end - 1] == b'/' {
        end -= 1;
    }
    if end == 0 {
        return if p.is_empty() { b".".to_vec() } else { b"/".to_vec() };
    }
    let slash = match p[..end].iter().rposition(|&c| c == b'/') {
        None => return b".".to_vec(),
        Some(i) => i,
    };
    let mut k = slash;
    while k > 0 && p[k - 1] == b'/' {
        k -= 1;
    }
    if k == 0 { b"/".to_vec() } else { p[..k].to_vec() }
}

fn main() {
    let args: Vec<Vec<u8>> = env::args_os().skip(1).map(OsString::into_vec).collect();
    let posix = env::var_os("POSIXLY_CORRECT").is_some();
    let mut zero = false;
    let mut operands: Vec<Vec<u8>> = Vec::new();
    const LONGS: [&str; 3] = ["zero", "help", "version"];

    let mut i = 0;
    let mut options_open = true;
    while i < args.len() {
        let a = &args[i];
        i += 1;
        if !options_open {
            operands.push(a.clone());
            continue;
        }
        if a == b"--" {
            options_open = false;
            continue;
        }
        if a.len() > 2 && a.starts_with(b"--") {
            let body = &a[2..];
            let (name_raw, value) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(&body[p + 1..])),
                None => (body, None),
            };
            let name = String::from_utf8_lossy(name_raw).into_owned();
            let matches: Vec<&str> = if let Some(e) = LONGS.iter().find(|l| **l == name) {
                vec![*e]
            } else {
                LONGS.iter().copied().filter(|l| l.starts_with(&name)).collect()
            };
            if matches.is_empty() {
                let mut m = b"unrecognized option '".to_vec();
                m.extend_from_slice(a);
                m.push(b'\'');
                bad(&m);
            }
            if matches.len() > 1 {
                let mut m = b"option '".to_vec();
                m.extend_from_slice(a);
                m.extend_from_slice(b"' is ambiguous; possibilities:");
                for l in &matches {
                    m.extend_from_slice(format!(" '--{}'", l).as_bytes());
                }
                bad(&m);
            }
            let opt = matches[0];
            if value.is_some() {
                bad(format!("option '--{}' doesn't allow an argument", opt).as_bytes());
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
        } else if a.len() > 1 && a[0] == b'-' {
            for &c in &a[1..] {
                if c == b'z' {
                    zero = true;
                } else {
                    let mut m = b"invalid option -- '".to_vec();
                    m.push(c);
                    m.push(b'\'');
                    bad(&m);
                }
            }
        } else {
            operands.push(a.clone());
            if posix {
                options_open = false;
            }
        }
    }
    if operands.is_empty() {
        bad(b"missing operand");
    }

    let mut out = Vec::new();
    for op in &operands {
        out.extend_from_slice(&dir_part(op));
        out.push(if zero { 0 } else { b'\n' });
    }
    print_out(&out);
    exit(0);
}

fn print_out(bytes: &[u8]) {
    let mut o = io::stdout().lock();
    if o.write_all(bytes).and_then(|_| o.flush()).is_err() {
        let _ = io::stderr().write_all(b"dirname: write error\n");
        exit(1);
    }
}
