use std::ffi::OsString;
use std::fs::File;
use std::io::{self, BufWriter, Read, Write};
use std::os::unix::ffi::OsStrExt;
use std::process::exit;

unsafe extern "C" {
    fn signal(signum: i32, handler: usize) -> usize;
}

const USAGE_HELP: &str = "Usage: fold [OPTION]... [FILE]...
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

const VERSION_TEXT: &str = "fold (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David MacKenzie.
";

fn die_usage() -> ! {
    eprintln!("Try 'fold --help' for more information.");
    exit(1);
}

fn fail(msg: &str) -> ! {
    eprintln!("fold: {}", msg);
    exit(1);
}

/// Mimics xstrtoumax for base 10 with no suffixes, minimum 1.
fn parse_width(s: &[u8]) -> Option<u64> {
    let mut i = 0;
    while i < s.len() && matches!(s[i], b' ' | b'\t' | b'\n' | 0x0b | 0x0c | b'\r') {
        i += 1;
    }
    if i < s.len() && s[i] == b'+' {
        i += 1;
    }
    let start = i;
    let mut v: u64 = 0;
    while i < s.len() && s[i].is_ascii_digit() {
        v = v.saturating_mul(10).saturating_add((s[i] - b'0') as u64);
        i += 1;
    }
    if i == start || i != s.len() || v == 0 {
        return None;
    }
    Some(v)
}

fn width_or_die(s: &[u8]) -> u64 {
    match parse_width(s) {
        Some(v) => v,
        None => {
            let mut m = b"invalid number of columns: '".to_vec();
            m.extend_from_slice(s);
            m.push(b'\'');
            let msg = String::from_utf8_lossy(&m).into_owned();
            fail(&msg);
        }
    }
}

struct Opts {
    bytes: bool,
    spaces: bool,
    width: u64,
}

#[derive(PartialEq)]
enum Arg {
    No,
    Req,
}

const LONGS: [(&str, Arg); 5] = [
    ("bytes", Arg::No),
    ("spaces", Arg::No),
    ("width", Arg::Req),
    ("help", Arg::No),
    ("version", Arg::No),
];

fn parse_args(args: &[OsString]) -> (Opts, Vec<OsString>) {
    let posixly = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut o = Opts { bytes: false, spaces: false, width: 80 };
    let mut operands: Vec<OsString> = Vec::new();
    let mut digit_elem: Option<usize> = None;
    let mut digit_buf: Vec<u8> = Vec::new();
    let mut i = 1;
    let n = args.len();
    while i < n {
        let a = args[i].as_bytes();
        if a == b"--" {
            operands.extend(args[i + 1..].iter().cloned());
            break;
        }
        if a.len() > 2 && a.starts_with(b"--") {
            let body = &a[2..];
            let (name, val): (&[u8], Option<&[u8]>) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(&body[p + 1..])),
                None => (body, None),
            };
            let exact = LONGS.iter().position(|(l, _)| l.as_bytes() == name);
            let idx = match exact {
                Some(k) => k,
                None => {
                    let cands: Vec<usize> = (0..LONGS.len())
                        .filter(|&k| LONGS[k].0.as_bytes().starts_with(name))
                        .collect();
                    match cands.len() {
                        0 => {
                            let msg = format!(
                                "unrecognized option '--{}'",
                                String::from_utf8_lossy(body)
                            );
                            fail_usage(&msg);
                        }
                        1 => cands[0],
                        _ => {
                            let mut msg = format!(
                                "option '--{}' is ambiguous; possibilities:",
                                String::from_utf8_lossy(name)
                            );
                            for k in cands {
                                msg.push_str(&format!(" '--{}'", LONGS[k].0));
                            }
                            fail_usage(&msg);
                        }
                    }
                }
            };
            let (lname, has) = &LONGS[idx];
            let value: Option<Vec<u8>> = if *has == Arg::No {
                if val.is_some() {
                    fail_usage(&format!("option '--{}' doesn't allow an argument", lname));
                }
                None
            } else {
                match val {
                    Some(v) => Some(v.to_vec()),
                    None => {
                        if i + 1 < n {
                            i += 1;
                            Some(args[i].as_bytes().to_vec())
                        } else {
                            fail_usage(&format!("option '--{}' requires an argument", lname));
                        }
                    }
                }
            };
            match *lname {
                "bytes" => o.bytes = true,
                "spaces" => o.spaces = true,
                "width" => o.width = width_or_die(&value.unwrap()),
                "help" => {
                    print!("{}", USAGE_HELP);
                    exit(0);
                }
                _ => {
                    print!("{}", VERSION_TEXT);
                    exit(0);
                }
            }
            i += 1;
        } else if a.len() > 1 && a[0] == b'-' {
            let mut j = 1;
            while j < a.len() {
                let c = a[j];
                j += 1;
                match c {
                    b'b' => o.bytes = true,
                    b's' => o.spaces = true,
                    b'w' => {
                        let v: Vec<u8> = if j < a.len() {
                            a[j..].to_vec()
                        } else if i + 1 < n {
                            i += 1;
                            args[i].as_bytes().to_vec()
                        } else {
                            fail_usage("option requires an argument -- 'w'");
                        };
                        o.width = width_or_die(&v);
                        break;
                    }
                    b'0'..=b'9' => {
                        if digit_elem != Some(i) {
                            digit_elem = Some(i);
                            digit_buf.clear();
                        }
                        digit_buf.push(c);
                        o.width = width_or_die(&digit_buf);
                    }
                    _ => {
                        let msg = format!(
                            "invalid option -- '{}'",
                            String::from_utf8_lossy(&[c])
                        );
                        fail_usage(&msg);
                    }
                }
            }
            i += 1;
        } else {
            operands.push(args[i].clone());
            i += 1;
            if posixly {
                operands.extend(args[i..].iter().cloned());
                break;
            }
        }
    }
    (o, operands)
}

fn fail_usage(msg: &str) -> ! {
    eprintln!("fold: {}", msg);
    die_usage();
}

fn strerror(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

struct Folder<'a, W: Write> {
    out: &'a mut W,
    opts: &'a Opts,
    seg: Vec<u8>,
    col: u64,
    started: bool,
}

#[inline]
fn adjust(col: u64, c: u8, bytes: bool) -> u64 {
    if bytes {
        return col + 1;
    }
    match c {
        b'\x08' => col.saturating_sub(1),
        b'\r' => 0,
        b'\t' => (col | 7) + 1,
        _ => col + 1,
    }
}

impl<'a, W: Write> Folder<'a, W> {
    fn recompute(&self, bytes: &[u8]) -> u64 {
        let mut c = 0;
        for &b in bytes {
            c = adjust(c, b, self.opts.bytes);
        }
        c
    }

    fn feed(&mut self, data: &[u8]) -> io::Result<()> {
        let width = self.opts.width;
        let bytes = self.opts.bytes;
        let spaces = self.opts.spaces;
        for &c in data {
            if c == b'\n' {
                self.out.write_all(&self.seg)?;
                self.out.write_all(b"\n")?;
                self.seg.clear();
                self.col = 0;
                self.started = false;
                continue;
            }
            let mut nc = adjust(self.col, c, bytes);
            if nc > width && self.started {
                if spaces {
                    if let Some(k) = self.seg.iter().rposition(|&b| b == b' ' || b == b'\t') {
                        self.out.write_all(&self.seg[..=k])?;
                        self.out.write_all(b"\n")?;
                        self.seg.drain(..=k);
                        self.col = self.recompute(&self.seg);
                        self.started = !self.seg.is_empty();
                        nc = adjust(self.col, c, bytes);
                    }
                }
                if nc > width && self.started {
                    self.out.write_all(&self.seg)?;
                    self.out.write_all(b"\n")?;
                    self.seg.clear();
                    self.col = 0;
                    self.started = false;
                    nc = adjust(0, c, bytes);
                }
            }
            self.seg.push(c);
            self.col = nc;
            self.started = true;
            if !spaces {
                self.out.write_all(&self.seg)?;
                self.seg.clear();
            }
        }
        Ok(())
    }

    fn finish(&mut self) -> io::Result<()> {
        self.out.write_all(&self.seg)?;
        self.seg.clear();
        self.col = 0;
        self.started = false;
        Ok(())
    }
}

enum Fail {
    Read,
    Write,
}

fn fold_reader<R: Read, W: Write>(
    r: &mut R,
    f: &mut Folder<W>,
) -> Result<(), (Fail, io::Error)> {
    let mut buf = vec![0u8; 1 << 16];
    loop {
        let n = match r.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => n,
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err((Fail::Read, e)),
        };
        if let Err(e) = f.feed(&buf[..n]) {
            return Err((Fail::Write, e));
        }
    }
    if let Err(e) = f.finish() {
        return Err((Fail::Write, e));
    }
    Ok(())
}

fn write_fail(e: &io::Error) -> ! {
    let _ = e;
    fail("write error");
}

fn main() {
    unsafe {
        signal(13, 0); // SIGPIPE: default action, like GNU tools
    }
    let args: Vec<OsString> = std::env::args_os().collect();
    let (opts, mut operands) = parse_args(&args);
    if operands.is_empty() {
        operands.push(OsString::from("-"));
    }
    let stdout = io::stdout();
    let lock = stdout.lock();
    let mut out = BufWriter::with_capacity(1 << 16, lock);
    let mut ok = true;
    for name in &operands {
        let mut folder = Folder {
            out: &mut out,
            opts: &opts,
            seg: Vec::new(),
            col: 0,
            started: false,
        };
        let res = if name.as_bytes() == b"-" {
            let mut si = io::stdin().lock();
            fold_reader(&mut si, &mut folder).map_err(|x| (x, name.clone()))
        } else {
            match File::open(name) {
                Ok(mut f) => fold_reader(&mut f, &mut folder).map_err(|x| (x, name.clone())),
                Err(e) => {
                    let shown = quote_name(name);
                    eprintln!("fold: {}: {}", shown, strerror(&e));
                    ok = false;
                    continue;
                }
            }
        };
        if let Err(((kind, e), nm)) = res {
            match kind {
                Fail::Write => write_fail(&e),
                Fail::Read => {
                    let shown = quote_name(&nm);
                    eprintln!("fold: {}: {}", shown, strerror(&e));
                    ok = false;
                }
            }
        }
    }
    if let Err(e) = out.flush() {
        write_fail(&e);
    }
    exit(if ok { 0 } else { 1 });
}

fn quote_name(name: &OsString) -> String {
    let mut v = b"'".to_vec();
    v.extend_from_slice(name.as_bytes());
    v.push(b'\'');
    String::from_utf8_lossy(&v).into_owned()
}
