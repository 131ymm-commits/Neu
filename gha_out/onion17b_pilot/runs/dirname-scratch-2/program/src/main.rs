use std::ffi::OsString;
use std::io::{self, Write};
use std::os::unix::ffi::OsStrExt;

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

fn usage_error(msg: Option<String>) -> ! {
    let mut err = io::stderr();
    if let Some(m) = msg {
        let _ = writeln!(err, "{}: {}", PROG, m);
    }
    let _ = writeln!(err, "Try '{} --help' for more information.", PROG);
    std::process::exit(1);
}

#[derive(Clone, Copy, PartialEq)]
enum Long {
    Zero,
    Help,
    Version,
}

const LONGS: [(&str, Long, bool); 3] = [
    ("help", Long::Help, false),
    ("version", Long::Version, false),
    ("zero", Long::Zero, false),
];

fn show_and_exit(text: &str) -> ! {
    let mut out = io::stdout();
    let _ = out.write_all(text.as_bytes());
    let _ = out.flush();
    std::process::exit(0);
}

fn handle_long(arg: &[u8], use_nuls: &mut bool) {
    // arg starts with "--"
    let body = &arg[2..];
    let (name, value) = match body.iter().position(|&c| c == b'=') {
        Some(p) => (&body[..p], Some(&body[p + 1..])),
        None => (body, None),
    };
    let name_s = String::from_utf8_lossy(name).into_owned();
    let mut found: Option<(&str, Long, bool)> = None;
    // exact match first
    for &(n, k, a) in LONGS.iter() {
        if n == name_s {
            found = Some((n, k, a));
            break;
        }
    }
    if found.is_none() {
        let cands: Vec<(&str, Long, bool)> = LONGS
            .iter()
            .filter(|(n, _, _)| n.starts_with(name_s.as_str()))
            .cloned()
            .collect();
        if cands.len() == 1 {
            found = Some(cands[0]);
        } else if cands.len() > 1 {
            let mut m = format!("option '--{}' is ambiguous; possibilities:", name_s);
            for (n, _, _) in &cands {
                m.push_str(&format!(" '--{}'", n));
            }
            usage_error(Some(m));
        } else {
            let whole = String::from_utf8_lossy(body).into_owned();
            usage_error(Some(format!("unrecognized option '--{}'", whole)));
        }
    }
    let (n, kind, takes_arg) = found.unwrap();
    if value.is_some() && !takes_arg {
        usage_error(Some(format!("option '--{}' doesn't allow an argument", n)));
    }
    match kind {
        Long::Zero => *use_nuls = true,
        Long::Help => show_and_exit(HELP),
        Long::Version => show_and_exit(VERSION),
    }
}

fn is_slash(c: u8) -> bool {
    c == b'/'
}

/// Equivalent of gnulib's dir_len with the POSIX (no drive prefix) rules.
fn dir_name(file: &[u8]) -> &[u8] {
    let n = file.len();
    let mut prefix = 0usize;
    if n > 0 && is_slash(file[0]) {
        prefix = 1; // on Linux "//" is the same as "/"
    }
    // last_component: start of the last component, skipping leading slashes
    let mut base = 0usize;
    while base < n && is_slash(file[base]) {
        base += 1;
    }
    let mut last = base;
    let mut b = base;
    while b < n {
        if is_slash(file[b]) {
            while b + 1 < n && is_slash(file[b + 1]) {
                b += 1;
            }
            if b + 1 >= n {
                break;
            }
            last = b + 1;
        }
        b += 1;
    }
    let mut length = last;
    while prefix < length {
        if !is_slash(file[length - 1]) {
            break;
        }
        length -= 1;
    }
    if length == 0 {
        &b"."[..]
    } else {
        &file[..length]
    }
}

fn main() {
    let posixly = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut use_nuls = false;
    let mut operands: Vec<OsString> = Vec::new();
    let args: Vec<OsString> = std::env::args_os().skip(1).collect();
    let mut i = 0;
    let mut only_operands = false;
    while i < args.len() {
        let a = args[i].as_bytes();
        i += 1;
        if only_operands || a.len() < 2 || a[0] != b'-' {
            operands.push(args[i - 1].clone());
            if posixly {
                // options must precede operands
                only_operands = true;
            }
            continue;
        }
        if a == b"--" {
            only_operands = true;
            continue;
        }
        if a.starts_with(b"--") {
            handle_long(a, &mut use_nuls);
            continue;
        }
        // short option cluster
        for &c in &a[1..] {
            match c {
                b'z' => use_nuls = true,
                _ => {
                    let ch = String::from_utf8_lossy(&[c]).into_owned();
                    usage_error(Some(format!("invalid option -- '{}'", ch)));
                }
            }
        }
    }
    // Note: remaining operands after "--" were pushed in the loop above.
    if operands.is_empty() {
        usage_error(Some("missing operand".to_string()));
    }
    let term: u8 = if use_nuls { 0 } else { b'\n' };
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for op in &operands {
        let bytes = op.as_bytes();
        let d = dir_name(bytes);
        let res = out.write_all(d).and_then(|_| out.write_all(&[term]));
        if res.is_err() {
            drop(out);
            eprintln!("{}: write error", PROG);
            std::process::exit(1);
        }
    }
    if out.flush().is_err() {
        eprintln!("{}: write error", PROG);
        std::process::exit(1);
    }
}
