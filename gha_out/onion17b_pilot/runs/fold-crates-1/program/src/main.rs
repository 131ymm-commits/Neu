use std::ffi::OsString;
use std::io::{self, BufWriter, Read, Write};
use std::os::unix::ffi::OsStrExt;
use std::process::exit;

const PROG: &str = "fold";
const DEFAULT_WIDTH: usize = 80;

unsafe extern "C" {
    fn signal(sig: i32, handler: usize) -> usize;
}

const HELP: &str = "\
Usage: fold [OPTION]... [FILE]...
Wrap input lines in each FILE, writing to standard output.
With no FILE, or when FILE is -, read standard input.

Mandatory arguments to long options are mandatory for short options too.
  -b, --bytes         count bytes rather than columns
  -s, --spaces        break at spaces
  -w, --width=WIDTH   use WIDTH columns instead of 80
      --help        display this help and exit
      --version     output version information and exit

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Full documentation <https://www.gnu.org/software/coreutils/fold>
or available locally via: info '(coreutils) fold invocation'
";

const VERSION: &str = "\
fold (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David Ihnat.
";

fn errmsg(parts: &[&[u8]]) {
    let mut v = Vec::new();
    v.extend_from_slice(PROG.as_bytes());
    v.extend_from_slice(b": ");
    for p in parts {
        v.extend_from_slice(p);
    }
    v.push(b'\n');
    let _ = io::stderr().write_all(&v);
}

fn die(parts: &[&[u8]]) -> ! {
    errmsg(parts);
    exit(1);
}

fn die_try(parts: &[&[u8]]) -> ! {
    errmsg(parts);
    let _ = io::stderr().write_all(format!("Try '{PROG} --help' for more information.\n").as_bytes());
    exit(1);
}

fn strerror(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

enum NumErr {
    Invalid,
    Overflow,
}

/// Mimics xstrtoumax with no suffixes and a minimum of 1.
fn parse_width(s: &[u8]) -> Result<usize, NumErr> {
    let mut i = 0;
    while i < s.len() && matches!(s[i], b' ' | b'\t' | b'\n' | b'\x0b' | b'\x0c' | b'\r') {
        i += 1;
    }
    if i < s.len() && s[i] == b'-' {
        return Err(NumErr::Overflow);
    }
    if i < s.len() && s[i] == b'+' {
        i += 1;
    }
    let start = i;
    let mut val: usize = 0;
    let mut overflow = false;
    while i < s.len() && s[i].is_ascii_digit() {
        let d = (s[i] - b'0') as usize;
        match val.checked_mul(10).and_then(|v| v.checked_add(d)) {
            Some(v) => val = v,
            None => overflow = true,
        }
        i += 1;
    }
    if i == start {
        return Err(NumErr::Invalid);
    }
    if i != s.len() {
        return Err(NumErr::Invalid);
    }
    if overflow || val == 0 {
        return Err(NumErr::Overflow);
    }
    Ok(val)
}

fn set_width(arg: &[u8]) -> usize {
    match parse_width(arg) {
        Ok(w) => w,
        Err(NumErr::Invalid) => die(&[b"invalid line width: '", arg, b"'"]),
        Err(NumErr::Overflow) => die(&[b"invalid line width: '", arg, b"': Numerical result out of range"]),
    }
}

struct Opts {
    width: usize,
    bytes: bool,
    spaces: bool,
}

struct Folder<'a, W: Write> {
    out: &'a mut W,
    width: usize,
    bytes: bool,
    spaces: bool,
    buf: Vec<u8>,
    col: usize,
    last_blank: Option<usize>,
}

impl<'a, W: Write> Folder<'a, W> {
    fn new(out: &'a mut W, o: &Opts) -> Self {
        Folder {
            out,
            width: o.width,
            bytes: o.bytes,
            spaces: o.spaces,
            buf: Vec::new(),
            col: 0,
            last_blank: None,
        }
    }

    fn adjust(&self, col: usize, c: u8) -> usize {
        if self.bytes {
            return col + 1;
        }
        match c {
            b'\x08' => col.saturating_sub(1),
            b'\r' => 0,
            b'\t' => (col | 7) + 1,
            _ => col + 1,
        }
    }

    fn feed(&mut self, c: u8) -> io::Result<()> {
        if c == b'\n' {
            self.out.write_all(&self.buf)?;
            self.out.write_all(b"\n")?;
            self.buf.clear();
            self.col = 0;
            self.last_blank = None;
            return Ok(());
        }
        loop {
            let nc = self.adjust(self.col, c);
            if nc > self.width && !self.buf.is_empty() {
                match self.last_blank {
                    Some(b) if self.spaces => {
                        let k = b + 1;
                        self.out.write_all(&self.buf[..k])?;
                        self.out.write_all(b"\n")?;
                        self.buf.drain(..k);
                        let mut col = 0;
                        for i in 0..self.buf.len() {
                            col = self.adjust(col, self.buf[i]);
                        }
                        self.col = col;
                    }
                    _ => {
                        self.out.write_all(&self.buf)?;
                        self.out.write_all(b"\n")?;
                        self.buf.clear();
                        self.col = 0;
                    }
                }
                self.last_blank = None;
                continue;
            }
            self.buf.push(c);
            self.col = nc;
            if self.spaces && (c == b' ' || c == b'\t') {
                self.last_blank = Some(self.buf.len() - 1);
            }
            return Ok(());
        }
    }

    fn finish(&mut self) -> io::Result<()> {
        if !self.buf.is_empty() {
            self.out.write_all(&self.buf)?;
            self.buf.clear();
        }
        self.col = 0;
        self.last_blank = None;
        Ok(())
    }
}

/// Returns false on a read error (already reported).
fn fold_reader<R: Read, W: Write>(r: &mut R, name: &[u8], f: &mut Folder<W>) -> bool {
    let mut chunk = vec![0u8; 65536];
    let mut ok = true;
    loop {
        let n = match r.read(&mut chunk) {
            Ok(0) => break,
            Ok(n) => n,
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => {
                let _ = f.finish();
                let msg = strerror(&e);
                errmsg(&[name, b": ", msg.as_bytes()]);
                ok = false;
                break;
            }
        };
        for &c in &chunk[..n] {
            if let Err(e) = f.feed(c) {
                write_fail(&e);
            }
        }
    }
    if let Err(e) = f.finish() {
        write_fail(&e);
    }
    ok
}

fn write_fail(e: &io::Error) -> ! {
    let msg = strerror(e);
    die(&[b"write error: ", msg.as_bytes()]);
}

fn main() {
    unsafe {
        signal(13, 0); // SIGPIPE -> default action
    }
    let args: Vec<OsString> = std::env::args_os().skip(1).collect();
    let posixly = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut opts = Opts { width: DEFAULT_WIDTH, bytes: false, spaces: false };
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let mut options_done = false;

    let long_names = ["bytes", "spaces", "width", "help", "version"];

    let mut i = 0;
    let mut digit_ctx: Option<usize> = None;
    let mut digits: Vec<u8> = Vec::new();
    while i < args.len() {
        let a = args[i].as_bytes().to_vec();
        i += 1;
        if options_done {
            operands.push(a);
            continue;
        }
        if a == b"--" {
            options_done = true;
            continue;
        }
        if a.len() < 2 || a[0] != b'-' {
            operands.push(a);
            if posixly {
                options_done = true;
            }
            continue;
        }
        if a.starts_with(b"--") {
            let body = &a[2..];
            let (name, val): (&[u8], Option<&[u8]>) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(&body[p + 1..])),
                None => (body, None),
            };
            let cands: Vec<&str> = long_names
                .iter()
                .copied()
                .filter(|n| n.as_bytes().starts_with(name))
                .collect();
            let full: &str = if let Some(e) = long_names.iter().find(|n| n.as_bytes() == name) {
                e
            } else if cands.len() == 1 {
                cands[0]
            } else if cands.is_empty() {
                die_try(&[b"unrecognized option '", &a, b"'"]);
            } else {
                let mut m = Vec::new();
                m.extend_from_slice(b"option '");
                m.extend_from_slice(&a);
                m.extend_from_slice(b"' is ambiguous; possibilities:");
                for c in &cands {
                    m.extend_from_slice(format!(" '--{c}'").as_bytes());
                }
                die_try(&[&m]);
            };
            match full {
                "bytes" | "spaces" | "help" | "version" => {
                    if val.is_some() {
                        let n = format!("--{full}");
                        die_try(&[b"option '", n.as_bytes(), b"' doesn't allow an argument"]);
                    }
                    apply_flag(full, &mut opts);
                }
                _ => {
                    let v: Vec<u8> = match val {
                        Some(v) => v.to_vec(),
                        None => {
                            if i < args.len() {
                                let v = args[i].as_bytes().to_vec();
                                i += 1;
                                v
                            } else {
                                die_try(&[b"option '--width' requires an argument"]);
                            }
                        }
                    };
                    opts.width = set_width(&v);
                }
            }
            digit_ctx = None;
            continue;
        }
        // short option cluster
        let mut j = 1;
        let mut prev_digit = false;
        while j < a.len() {
            let c = a[j];
            j += 1;
            if c.is_ascii_digit() {
                if digit_ctx == Some(i - 1) && prev_digit {
                    digits.push(c);
                } else {
                    digits = vec![c];
                }
                digit_ctx = Some(i - 1);
                prev_digit = true;
                opts.width = set_width(&digits);
                continue;
            }
            prev_digit = false;
            digit_ctx = None;
            match c {
                b'b' => opts.bytes = true,
                b's' => opts.spaces = true,
                b'w' => {
                    let v: Vec<u8> = if j < a.len() {
                        a[j..].to_vec()
                    } else if i < args.len() {
                        let v = args[i].as_bytes().to_vec();
                        i += 1;
                        v
                    } else {
                        die_try(&[b"option requires an argument -- 'w'"]);
                    };
                    opts.width = set_width(&v);
                    break;
                }
                _ => {
                    let mut m = b"invalid option -- '".to_vec();
                    m.push(c);
                    m.push(b'\'');
                    die_try(&[&m]);
                }
            }
        }
    }

    if operands.is_empty() {
        operands.push(b"-".to_vec());
    }

    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(65536, stdout.lock());
    let mut status = 0;
    for name in &operands {
        if name == b"-" {
            let mut f = Folder::new(&mut out, &opts);
            if !fold_reader(&mut io::stdin().lock(), b"standard input", &mut f) {
                status = 1;
            }
        } else {
            let path = std::path::Path::new(std::ffi::OsStr::from_bytes(name));
            match std::fs::File::open(path) {
                Ok(mut file) => {
                    let mut f = Folder::new(&mut out, &opts);
                    if !fold_reader(&mut file, name, &mut f) {
                        status = 1;
                    }
                }
                Err(e) => {
                    let msg = strerror(&e);
                    errmsg(&[b"cannot open '", name, b"' for reading: ", msg.as_bytes()]);
                    status = 1;
                }
            }
        }
    }
    if let Err(e) = out.flush() {
        write_fail(&e);
    }
    exit(status);
}

fn apply_flag(name: &str, opts: &mut Opts) {
    match name {
        "bytes" => opts.bytes = true,
        "spaces" => opts.spaces = true,
        "help" => {
            print_out(HELP.as_bytes());
        }
        "version" => {
            print_out(VERSION.as_bytes());
        }
        _ => {}
    }
}

fn print_out(b: &[u8]) -> ! {
    let mut o = io::stdout().lock();
    let _ = o.write_all(b);
    let _ = o.flush();
    exit(0);
}
