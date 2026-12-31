use std::fs::File;
use std::io::{self, BufWriter, Read, Write};
use std::os::unix::ffi::OsStrExt;
use std::process::exit;

unsafe extern "C" {
    fn signal(sig: i32, handler: usize) -> usize;
}

const PROG: &str = "fold";
const TRY: &str = "Try 'fold --help' for more information.";

const HELP: &str = "Usage: fold [OPTION]... [FILE]...
Wrap input lines in each FILE, writing to standard output.

With no FILE, or when FILE is -, read standard input.

Mandatory arguments to long options are mandatory for short options too.
  -b, --bytes         count bytes rather than columns
  -s, --spaces        break at spaces
  -w, --width=WIDTH   use WIDTH columns instead of 80
      --help     display this help and exit
      --version  output version information and exit

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Report any translation bugs to <https://translationproject.org/team/>
Full documentation <https://www.gnu.org/software/coreutils/fold>
or available locally via: info '(coreutils) fold invocation'
";

const VERSION: &str = "fold (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David MacKenzie.
";

fn err_msg(msg: &str) {
    eprintln!("{}: {}", PROG, msg);
}

fn usage_err(msg: &str) -> ! {
    err_msg(msg);
    eprintln!("{}", TRY);
    exit(1);
}

/// Quote a file name the way GNU shell-escaping quoting does (approximation).
fn quote_name(s: &[u8]) -> String {
    let safe = |c: u8| c.is_ascii_alphanumeric() || b"_-./:@%+,=^".contains(&c);
    let text = String::from_utf8_lossy(s).into_owned();
    if !s.is_empty() && s.iter().all(|&c| safe(c)) {
        return text;
    }
    if s.is_empty() {
        return "''".to_string();
    }
    let mut out = String::from("'");
    for &c in s {
        if c == b'\'' {
            out.push_str("'\\''");
        } else {
            out.push(c as char);
        }
    }
    out.push('\'');
    out
}

/// Parse a width the way xdectoumax does (min 1, no suffixes).
fn parse_width(s: &[u8]) -> Option<usize> {
    let mut i = 0;
    while i < s.len() && matches!(s[i], b' ' | b'\t' | b'\n' | b'\x0b' | b'\x0c' | b'\r') {
        i += 1;
    }
    if i < s.len() && s[i] == b'+' {
        i += 1;
    }
    let start = i;
    let mut v: usize = 0;
    while i < s.len() && s[i].is_ascii_digit() {
        v = v.checked_mul(10)?.checked_add((s[i] - b'0') as usize)?;
        i += 1;
    }
    if i == start || i != s.len() || v == 0 {
        return None;
    }
    Some(v)
}

fn invalid_width(s: &[u8]) -> ! {
    err_msg(&format!("invalid line width: {}", quote_name(s)));
    exit(1);
}

struct Opts {
    bytes: bool,
    spaces: bool,
    width: usize,
}

const LONGS: [&str; 5] = ["bytes", "spaces", "width", "help", "version"];

fn main() {
    // Restore default SIGPIPE behaviour as GNU tools do.
    unsafe {
        signal(13, 0);
    }
    use std::os::unix::ffi::OsStringExt;
    let args: Vec<Vec<u8>> = std::env::args_os().skip(1).map(|a| a.into_vec()).collect();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut opts = Opts { bytes: false, spaces: false, width: 80 };
    let mut files: Vec<Vec<u8>> = Vec::new();
    let mut i = 0;
    let mut only_operands = false;
    // Digits given as an obsolete -NUM option.
    let mut digit_run: Option<Vec<u8>> = None;
    while i < args.len() {
        let a = &args[i];
        i += 1;
        if only_operands || a.len() < 2 || a[0] != b'-' {
            if posix {
                only_operands = true;
            }
            files.push(a.clone());
            continue;
        }
        if a == b"--" {
            only_operands = true;
            continue;
        }
        if a.starts_with(b"--") {
            let body = &a[2..];
            let (name, val) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(&body[p + 1..])),
                None => (body, None),
            };
            let name_s = String::from_utf8_lossy(name).into_owned();
            let matches: Vec<&str> = LONGS
                .iter()
                .copied()
                .filter(|l| l.as_bytes().starts_with(name))
                .collect();
            let full = if let Some(e) = LONGS.iter().find(|l| l.as_bytes() == name) {
                *e
            } else if matches.len() == 1 {
                matches[0]
            } else if matches.is_empty() {
                usage_err(&format!(
                    "unrecognized option '--{}'",
                    String::from_utf8_lossy(body)
                ));
            } else {
                usage_err(&format!(
                    "option '--{}' is ambiguous; possibilities: {}",
                    name_s,
                    matches
                        .iter()
                        .map(|m| format!("'--{}'", m))
                        .collect::<Vec<_>>()
                        .join(" ")
                ));
            };
            let takes_arg = full == "width";
            digit_run = None;
            if !takes_arg && val.is_some() {
                usage_err(&format!("option '--{}' doesn't allow an argument", full));
            }
            if takes_arg {
                let v: Vec<u8> = match val {
                    Some(v) => v.to_vec(),
                    None => {
                        if i < args.len() {
                            i += 1;
                            args[i - 1].clone()
                        } else {
                            usage_err(&format!("option '--{}' requires an argument", full));
                        }
                    }
                };
                match parse_width(&v) {
                    Some(w) => opts.width = w,
                    None => invalid_width(&v),
                }
            } else {
                match full {
                    "bytes" => opts.bytes = true,
                    "spaces" => opts.spaces = true,
                    "help" => {
                        print!("{}", HELP);
                        exit(0);
                    }
                    _ => {
                        print!("{}", VERSION);
                        exit(0);
                    }
                }
            }
            continue;
        }
        // Short option cluster.
        let mut j = 1;
        digit_run = None;
        while j < a.len() {
            let c = a[j];
            j += 1;
            match c {
                b'b' => {
                    opts.bytes = true;
                    digit_run = None;
                }
                b's' => {
                    opts.spaces = true;
                    digit_run = None;
                }
                b'w' => {
                    digit_run = None;
                    let v: Vec<u8> = if j < a.len() {
                        let v = a[j..].to_vec();
                        j = a.len();
                        v
                    } else if i < args.len() {
                        i += 1;
                        args[i - 1].clone()
                    } else {
                        usage_err("option requires an argument -- 'w'");
                    };
                    match parse_width(&v) {
                        Some(w) => opts.width = w,
                        None => invalid_width(&v),
                    }
                }
                b'0'..=b'9' => {
                    let run = digit_run.get_or_insert_with(Vec::new);
                    run.push(c);
                    let v = run.clone();
                    match parse_width(&v) {
                        Some(w) => opts.width = w,
                        None => invalid_width(&v),
                    }
                }
                _ => {
                    usage_err(&format!(
                        "invalid option -- '{}'",
                        String::from_utf8_lossy(&[c])
                    ));
                }
            }
        }
    }
    let _ = digit_run;
    if files.is_empty() {
        files.push(b"-".to_vec());
    }

    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(1 << 16, stdout.lock());
    let mut status = 0;
    for f in &files {
        if !fold_file(f, &opts, &mut out) {
            status = 1;
        }
    }
    if let Err(e) = out.flush() {
        write_error(&e);
    }
    exit(status);
}

fn write_error(e: &io::Error) -> ! {
    let s = e.raw_os_error().map(|c| {
        let m = io::Error::from_raw_os_error(c).to_string();
        // strip " (os error N)"
        match m.find(" (os error") {
            Some(p) => m[..p].to_string(),
            None => m,
        }
    });
    match s {
        Some(s) => err_msg(&format!("write error: {}", s)),
        None => err_msg("write error"),
    }
    exit(1);
}

struct Folder<'a, W: Write> {
    out: &'a mut W,
    line: Vec<u8>,
    column: usize,
    width: usize,
    bytes: bool,
    spaces: bool,
}

impl<'a, W: Write> Folder<'a, W> {
    fn adjust(&self, column: usize, c: u8) -> usize {
        if !self.bytes {
            match c {
                b'\x08' => return column.saturating_sub(1),
                b'\r' => return 0,
                b'\t' => return (column / 8 + 1) * 8,
                _ => {}
            }
        }
        column + 1
    }

    fn emit_line(&mut self, upto: usize) {
        if let Err(e) = self.out.write_all(&self.line[..upto]) {
            write_error(&e);
        }
        if let Err(e) = self.out.write_all(b"\n") {
            write_error(&e);
        }
    }

    fn recompute_column(&self, s: &[u8]) -> usize {
        s.iter().fold(0, |col, &c| self.adjust(col, c))
    }

    fn put(&mut self, c: u8) {
        if c == b'\n' {
            let n = self.line.len();
            if let Err(e) = self.out.write_all(&self.line[..n]) {
                write_error(&e);
            }
            if let Err(e) = self.out.write_all(b"\n") {
                write_error(&e);
            }
            self.line.clear();
            self.column = 0;
            return;
        }
        loop {
            let newcol = self.adjust(self.column, c);
            if newcol <= self.width || self.line.is_empty() {
                self.line.push(c);
                self.column = newcol;
                return;
            }
            if self.spaces {
                if let Some(p) = self.line.iter().rposition(|&b| b == b' ' || b == b'\t') {
                    self.emit_line(p + 1);
                    self.line.drain(..p + 1);
                    self.column = self.recompute_column(&self.line.clone());
                    continue;
                }
            }
            let n = self.line.len();
            self.emit_line(n);
            self.line.clear();
            self.column = 0;
        }
    }
}

fn fold_file<W: Write>(name: &[u8], opts: &Opts, out: &mut W) -> bool {
    let is_stdin = name == b"-";
    let mut reader: Box<dyn Read> = if is_stdin {
        Box::new(io::stdin().lock())
    } else {
        let path = std::ffi::OsStr::from_bytes(name);
        match File::open(path) {
            Ok(f) => Box::new(f),
            Err(e) => {
                err_msg(&format!("{}: {}", quote_name(name), strerror(&e)));
                return false;
            }
        }
    };
    let mut f = Folder {
        out,
        line: Vec::new(),
        column: 0,
        width: opts.width,
        bytes: opts.bytes,
        spaces: opts.spaces,
    };
    let mut buf = vec![0u8; 1 << 16];
    loop {
        match reader.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => {
                for &c in &buf[..n] {
                    f.put(c);
                }
            }
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => {
                err_msg(&format!("{}: {}", quote_name(name), strerror(&e)));
                return false;
            }
        }
    }
    if !f.line.is_empty() {
        if let Err(e) = f.out.write_all(&f.line) {
            write_error(&e);
        }
    }
    true
}

fn strerror(e: &io::Error) -> String {
    let m = e.to_string();
    match m.find(" (os error") {
        Some(p) => m[..p].to_string(),
        None => m,
    }
}
