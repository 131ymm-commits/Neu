use std::ffi::OsString;
use std::io::{self, BufRead, BufReader, BufWriter, Read, Write};
use std::os::unix::ffi::OsStringExt;

unsafe extern "C" {
    fn signal(sig: i32, handler: usize) -> usize;
}

const HELP: &str = "Usage: cut OPTION... [FILE]...
Print selected parts of lines from each FILE to standard output.

With no FILE, or when FILE is -, read standard input.

  -b, --bytes=LIST        select only these bytes
  -c, --characters=LIST   select only these characters
  -d, --delimiter=DELIM   use DELIM instead of TAB for field delimiter
  -f, --fields=LIST       select only these fields;  also print any line
                            that contains no delimiter character, unless
                            the -s option is specified
  -n                      (ignored)
      --complement        complement the set of selected bytes, characters
                            or fields
  -s, --only-delimited    do not print lines not containing delimiters
      --output-delimiter=STRING  use STRING as the output delimiter
                            the default is to use the input delimiter
  -z, --zero-terminated    line delimiter is NUL, not newline
      --help     display this help and exit
      --version  output version information and exit

Use one, and only one of -b, -c or -f.  Each LIST is made up of one
range, or many ranges separated by commas.  Selected input is written
in the same order that it is read, and is written exactly once.
Each range is one of:

  N     N'th byte, character or field, counted from 1
  N-    from N'th byte, character or field, to end of line
  N-M   from N'th to M'th (included) byte, character or field
  -M    from first to M'th (included) byte, character or field

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Full documentation <https://www.gnu.org/software/coreutils/cut>
or available locally via: info '(coreutils) cut invocation'
";

const VERSION: &str = "cut (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David M. Ihnat and David MacKenzie.
";

#[derive(Clone, Copy, PartialEq)]
enum Mode {
    None,
    Bytes,
    Chars,
    Fields,
}

fn err_out(msg: &[u8]) {
    let mut e = io::stderr().lock();
    let _ = e.write_all(b"cut: ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
}

fn die(msg: &[u8]) -> ! {
    err_out(msg);
    std::process::exit(1);
}

fn die_usage(msg: &[u8]) -> ! {
    err_out(msg);
    let _ = io::stderr().write_all(b"Try 'cut --help' for more information.\n");
    std::process::exit(1);
}

fn quote(s: &[u8]) -> Vec<u8> {
    let mut v = vec![b'\''];
    v.extend_from_slice(s);
    v.push(b'\'');
    v
}

enum NumErr {
    Invalid,
    Overflow,
}

fn parse_num(s: &[u8]) -> Result<u64, NumErr> {
    let digits = if s.first() == Some(&b'+') { &s[1..] } else { s };
    if digits.is_empty() || !digits.iter().all(|c| c.is_ascii_digit()) {
        return Err(NumErr::Invalid);
    }
    let mut n: u64 = 0;
    for &c in digits {
        n = match n.checked_mul(10).and_then(|x| x.checked_add((c - b'0') as u64)) {
            Some(v) => v,
            None => return Err(NumErr::Overflow),
        };
    }
    Ok(n)
}

/// Parses a LIST; returns merged, sorted inclusive ranges.
fn parse_list(list: &[u8], mode: Mode) -> Vec<(u64, u64)> {
    let zero_msg: &[u8] = if mode == Mode::Fields {
        b"fields are numbered from 1"
    } else {
        b"byte/character positions are numbered from 1"
    };
    let num = |t: &[u8]| -> u64 {
        match parse_num(t) {
            Ok(v) => v,
            Err(NumErr::Invalid) => {
                let mut m = if mode == Mode::Fields {
                    b"invalid field value ".to_vec()
                } else {
                    b"invalid byte/character position ".to_vec()
                };
                m.extend(quote(t));
                die_usage(&m)
            }
            Err(NumErr::Overflow) => {
                let mut m = if mode == Mode::Fields {
                    b"field number ".to_vec()
                } else {
                    b"byte/character offset ".to_vec()
                };
                m.extend_from_slice(t);
                m.extend_from_slice(if mode == Mode::Fields {
                    b" is too large"
                } else {
                    b" is too large"
                });
                die_usage(&m)
            }
        }
    };
    let mut ranges: Vec<(u64, u64)> = Vec::new();
    for elem in list.split(|&c| c == b',') {
        let (start, end) = if let Some(p) = elem.iter().position(|&c| c == b'-') {
            let lo = &elem[..p];
            let hi = &elem[p + 1..];
            let start = if lo.is_empty() { 1 } else { num(lo) };
            let end = if hi.is_empty() { u64::MAX } else { num(hi) };
            if start == 0 || (!hi.is_empty() && end == 0) {
                die_usage(zero_msg);
            }
            if end < start {
                die_usage(b"invalid decreasing range");
            }
            (start, end)
        } else {
            if elem.is_empty() {
                die_usage(zero_msg);
            }
            let n = num(elem);
            if n == 0 {
                die_usage(zero_msg);
            }
            (n, n)
        };
        ranges.push((start, end));
    }
    ranges.sort();
    let mut merged: Vec<(u64, u64)> = Vec::new();
    for (s, e) in ranges {
        if let Some(last) = merged.last_mut() {
            if s <= last.1.saturating_add(1) {
                if e > last.1 {
                    last.1 = e;
                }
                continue;
            }
        }
        merged.push((s, e));
    }
    merged
}

struct Sel<'a> {
    r: &'a [(u64, u64)],
    i: usize,
    complement: bool,
}

impl<'a> Sel<'a> {
    /// Positions must be queried in increasing order.
    fn is(&mut self, pos: u64) -> bool {
        while self.i < self.r.len() && self.r[self.i].1 < pos {
            self.i += 1;
        }
        let inside = self.i < self.r.len() && self.r[self.i].0 <= pos;
        inside != self.complement
    }
}

struct Config {
    mode: Mode,
    ranges: Vec<(u64, u64)>,
    complement: bool,
    delim: u8,
    delim_specified: bool,
    out_delim: Option<Vec<u8>>,
    suppress: bool,
    eol: u8,
}

fn process<R: Read, W: Write>(
    input: R,
    cfg: &Config,
    out: &mut W,
    buf: &mut Vec<u8>,
) -> io::Result<()> {
    let mut reader = BufReader::with_capacity(1 << 16, input);
    loop {
        buf.clear();
        let n = reader.read_until(cfg.eol, buf)?;
        if n == 0 {
            break;
        }
        // The output always ends with the line delimiter, as GNU cut does.
        let had_eol = buf.last() == Some(&cfg.eol);
        let line: &[u8] = if had_eol { &buf[..buf.len() - 1] } else { &buf[..] };
        let mut sel = Sel { r: &cfg.ranges, i: 0, complement: cfg.complement };
        match cfg.mode {
            Mode::Bytes | Mode::Chars => {
                let mut printed = false;
                let mut prev = false;
                for (idx, &b) in line.iter().enumerate() {
                    let s = sel.is(idx as u64 + 1);
                    if s {
                        if !prev && printed {
                            if let Some(d) = &cfg.out_delim {
                                out.write_all(d)?;
                            }
                        }
                        out.write_all(&[b])?;
                        printed = true;
                    }
                    prev = s;
                }
                out.write_all(&[cfg.eol])?;
            }
            Mode::Fields => {
                if !line.contains(&cfg.delim) {
                    if !cfg.suppress {
                        out.write_all(line)?;
                        out.write_all(&[cfg.eol])?;
                    }
                    continue;
                }
                let odelim: Vec<u8> = match &cfg.out_delim {
                    Some(d) => d.clone(),
                    None => vec![cfg.delim],
                };
                let mut printed = false;
                for (k, field) in line.split(|&c| c == cfg.delim).enumerate() {
                    if sel.is(k as u64 + 1) {
                        if printed {
                            out.write_all(&odelim)?;
                        }
                        out.write_all(field)?;
                        printed = true;
                    }
                }
                out.write_all(&[cfg.eol])?;
            }
            Mode::None => {}
        }
    }
    Ok(())
}

fn strerror_of(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

fn main() {
    unsafe {
        signal(13, 0); // SIGPIPE -> SIG_DFL, as GNU programs do
    }
    let args: Vec<Vec<u8>> = std::env::args_os().skip(1).map(OsString::into_vec).collect();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();

    const LONG: &[(&str, u8)] = &[
        // (name, arg kind: 0 none, 1 required)
        ("bytes", 1),
        ("characters", 1),
        ("delimiter", 1),
        ("fields", 1),
        ("only-delimited", 0),
        ("output-delimiter", 1),
        ("complement", 0),
        ("zero-terminated", 0),
        ("help", 0),
        ("version", 0),
    ];

    let mut cfg = Config {
        mode: Mode::None,
        ranges: Vec::new(),
        complement: false,
        delim: b'\t',
        delim_specified: false,
        out_delim: None,
        suppress: false,
        eol: b'\n',
    };
    let mut operands: Vec<Vec<u8>> = Vec::new();

    // Applies one option; `key` is the short letter or long canonical name.
    let apply = |key: &str, val: Option<Vec<u8>>, cfg: &mut Config| {
        match key {
            "b" | "c" | "f" => {
                if cfg.mode != Mode::None {
                    die(b"only one type of list may be specified");
                }
                let mode = match key {
                    "b" => Mode::Bytes,
                    "c" => Mode::Chars,
                    _ => Mode::Fields,
                };
                cfg.mode = mode;
                cfg.ranges = parse_list(&val.unwrap_or_default(), mode);
            }
            "d" => {
                let v = val.unwrap_or_default();
                if v.len() > 1 {
                    die(b"the delimiter must be a single character");
                }
                cfg.delim = v.first().copied().unwrap_or(0);
                cfg.delim_specified = true;
            }
            "n" => {}
            "s" | "only-delimited" => cfg.suppress = true,
            "z" | "zero-terminated" => cfg.eol = 0,
            "complement" => cfg.complement = true,
            "output-delimiter" => cfg.out_delim = Some(val.unwrap_or_default()),
            "help" => {
                print!("{}", HELP);
                std::process::exit(0);
            }
            "version" => {
                print!("{}", VERSION);
                std::process::exit(0);
            }
            _ => {}
        }
    };

    let mut i = 0;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if a == b"--" {
            operands.extend(args[i..].iter().cloned());
            break;
        }
        if a.starts_with(b"--") {
            let body = &a[2..];
            let (name, inline): (&[u8], Option<Vec<u8>>) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                None => (body, None),
            };
            let exact = LONG.iter().find(|(n, _)| n.as_bytes() == name);
            let cands: Vec<&(&str, u8)> = if exact.is_some() {
                vec![exact.unwrap()]
            } else {
                LONG.iter().filter(|(n, _)| n.as_bytes().starts_with(name)).collect()
            };
            if cands.is_empty() {
                let mut m = b"unrecognized option '".to_vec();
                m.extend_from_slice(&a);
                m.push(b'\'');
                die_usage(&m);
            }
            if cands.len() > 1 {
                let mut m = b"option '".to_vec();
                m.extend_from_slice(&a);
                m.extend_from_slice(b"' is ambiguous; possibilities:");
                for c in &cands {
                    m.extend_from_slice(b" '--");
                    m.extend_from_slice(c.0.as_bytes());
                    m.push(b'\'');
                }
                die_usage(&m);
            }
            let (cname, kind) = *cands[0];
            let val = if kind == 1 {
                match inline {
                    Some(v) => Some(v),
                    None => {
                        if i < args.len() {
                            i += 1;
                            Some(args[i - 1].clone())
                        } else {
                            let mut m = b"option '--".to_vec();
                            m.extend_from_slice(cname.as_bytes());
                            m.extend_from_slice(b"' requires an argument");
                            die_usage(&m);
                        }
                    }
                }
            } else {
                if inline.is_some() {
                    let mut m = b"option '--".to_vec();
                    m.extend_from_slice(cname.as_bytes());
                    m.extend_from_slice(b"' doesn't allow an argument");
                    die_usage(&m);
                }
                None
            };
            let key = match cname {
                "bytes" => "b",
                "characters" => "c",
                "fields" => "f",
                "delimiter" => "d",
                other => other,
            };
            apply(key, val, &mut cfg);
        } else if a.len() > 1 && a[0] == b'-' {
            let mut j = 1;
            while j < a.len() {
                let c = a[j];
                j += 1;
                match c {
                    b'b' | b'c' | b'd' | b'f' => {
                        let val = if j < a.len() {
                            let v = a[j..].to_vec();
                            j = a.len();
                            v
                        } else if i < args.len() {
                            i += 1;
                            args[i - 1].clone()
                        } else {
                            die_usage(format!("option requires an argument -- '{}'", c as char).as_bytes());
                        };
                        apply(&(c as char).to_string(), Some(val), &mut cfg);
                    }
                    b'n' | b's' | b'z' => apply(&(c as char).to_string(), None, &mut cfg),
                    _ => {
                        let m = format!("invalid option -- '{}'", c as char);
                        die_usage(m.as_bytes());
                    }
                }
            }
        } else if posix {
            operands.push(a);
            operands.extend(args[i..].iter().cloned());
            break;
        } else {
            operands.push(a);
        }
    }

    if cfg.mode == Mode::None {
        die_usage(b"you must specify a list of bytes, characters, or fields");
    }
    if cfg.delim_specified && cfg.mode != Mode::Fields {
        die(b"an input delimiter may be specified only when operating on fields");
    }
    if cfg.suppress && cfg.mode != Mode::Fields {
        die(b"suppressing non-delimited lines makes sense only when operating on fields");
    }

    if operands.is_empty() {
        operands.push(b"-".to_vec());
    }

    let stdout = io::stdout();
    let mut out = Tracked { inner: BufWriter::with_capacity(1 << 16, stdout.lock()), failed: false };
    let mut status = 0;
    let mut buf = Vec::new();
    for name in &operands {
        let res = if name == b"-" {
            let stdin = io::stdin();
            process(stdin.lock(), &cfg, &mut out, &mut buf)
        } else {
            let path = std::path::PathBuf::from(OsString::from_vec(name.clone()));
            match std::fs::File::open(&path) {
                Ok(f) => process(f, &cfg, &mut out, &mut buf),
                Err(e) => {
                    let mut m = name.clone();
                    m.extend_from_slice(b": ");
                    m.extend_from_slice(strerror_of(&e).as_bytes());
                    err_out(&m);
                    status = 1;
                    continue;
                }
            }
        };
        if out.failed {
            die(b"write error");
        }
        if let Err(e) = res {
            let mut m = if name == b"-" { b"standard input".to_vec() } else { name.clone() };
            m.extend_from_slice(b": ");
            m.extend_from_slice(strerror_of(&e).as_bytes());
            err_out(&m);
            status = 1;
        }
    }
    if out.inner.flush().is_err() || out.failed {
        die(b"write error");
    }
    std::process::exit(status);
}

struct Tracked<W: Write> {
    inner: W,
    failed: bool,
}

impl<W: Write> Write for Tracked<W> {
    fn write(&mut self, b: &[u8]) -> io::Result<usize> {
        match self.inner.write(b) {
            Ok(n) => Ok(n),
            Err(e) => {
                self.failed = true;
                Err(e)
            }
        }
    }
    fn flush(&mut self) -> io::Result<()> {
        match self.inner.flush() {
            Ok(()) => Ok(()),
            Err(e) => {
                self.failed = true;
                Err(e)
            }
        }
    }
}
