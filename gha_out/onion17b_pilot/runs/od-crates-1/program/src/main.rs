use std::fs::File;
use std::io::{self, BufWriter, Read, Write};

#[derive(Clone, Copy, PartialEq, Debug)]
enum Kind { Named, Char, SInt, UInt, Oct, Hex, Float }

#[derive(Clone, Copy, Debug)]
struct Spec { kind: Kind, size: usize, z: bool, fl: u8 }

#[derive(Clone, Copy, PartialEq)]
enum Radix { O, D, X, N }

fn die(msg: &str) -> ! {
    eprintln!("od: {}", msg);
    std::process::exit(1)
}

fn usage_err(msg: &str) -> ! {
    eprintln!("od: {}", msg);
    eprintln!("Try 'od --help' for more information.");
    std::process::exit(1)
}

fn q(s: &str) -> String {
    format!("'{}'", s)
}

fn errstr(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

const HELP: &str = "Usage: od [OPTION]... [FILE]...
  or:  od [-abcdfilosx]... [FILE] [[+]OFFSET[.][b]]
  or:  od --traditional [OPTION]... [FILE] [[+]OFFSET[.][b] [[+]LABEL[.][b]]]
Write an unambiguous representation, octal bytes by default,
of FILE to standard output.  With more than one FILE argument,
concatenate them in the listed order to form the input.

With no FILE, or when FILE is -, read standard input.

If first and second call formats both apply, the second format is assumed
if the last operand begins with + or (if there are two operands) a digit.
An OFFSET operand means -j OFFSET.  LABEL means -N LABEL.

Mandatory arguments to long options are mandatory for short options too.
  -A, --address-radix=RADIX   output format for file offsets; RADIX is one
                                of [doxn], for Decimal, Octal, Hex or None
      --endian={big|little}   swap input bytes according the specified order
  -j, --skip-bytes=BYTES      skip BYTES input bytes first
  -N, --read-bytes=BYTES      limit dump to BYTES input bytes
  -S, --strings[=BYTES]       output strings of at least BYTES graphic chars
  -t, --format=TYPE           select output format or formats
  -v, --output-duplicates     do not use * to mark line suppression
  -w, --width[=BYTES]         output BYTES bytes per output line;
                                32 is implied when BYTES is not specified
      --traditional           accept arguments in traditional form

Traditional format specifications may be intermixed; they accumulate:
  -a   same as -t a,  select named characters, ignoring high-order bit
  -b   same as -t o1, select octal bytes
  -c   same as -t c,  select ASCII characters or backslash escapes
  -d   same as -t u2, select unsigned decimal 2-byte units
  -f   same as -t fF, select floats
  -i   same as -t dI, select decimal ints
  -l   same as -t dL, select decimal longs
  -o   same as -t o2, select octal 2-byte units
  -s   same as -t d2, select decimal 2-byte units
  -x   same as -t x2, select hexadecimal 2-byte units

      --help        display this help and exit
      --version     output version information and exit
";

const LONGS: &[(&str, u8)] = &[
    ("address-radix", 1),
    ("endian", 1),
    ("format", 1),
    ("skip-bytes", 1),
    ("read-bytes", 1),
    ("strings", 2),
    ("output-duplicates", 0),
    ("width", 2),
    ("traditional", 0),
    ("help", 0),
    ("version", 0),
];

struct Opts {
    radix: Radix,
    big: bool,
    skip: Option<u64>,
    read: Option<u64>,
    strings: Option<u64>,
    verbose: bool,
    width: Option<u64>,
    traditional: bool,
    fmts: Vec<String>,
    format_given: bool,
}

/// Parse an integer with optional suffix, as xstrtoumax does for od.
fn parse_num(s: &str, label: &str) -> Result<u64, String> {
    let b = s.as_bytes();
    let mut radix = 10u32;
    let mut i = 0;
    if s.len() >= 3 && (s.starts_with("0x") || s.starts_with("0X")) && b[2].is_ascii_hexdigit() {
        radix = 16;
        i = 2;
    } else if s.starts_with('0') {
        radix = 8;
    }
    let start = i;
    while i < b.len() && (if radix == 16 { b[i].is_ascii_hexdigit() } else { b[i].is_ascii_digit() }) {
        i += 1;
    }
    if i == start {
        return Err(format!("invalid {} argument {}", label, q(s)));
    }
    let suffix = &s[i..];
    let mut num: u128 = 0;
    for &c in &b[start..i] {
        let d = (c as char).to_digit(radix).unwrap() as u128;
        num = match num.checked_mul(radix as u128).and_then(|x| x.checked_add(d)) {
            Some(x) => x,
            None => return Err(format!("{} argument {} too large", label, q(s))),
        };
    }
    let mult: u128 = if suffix.is_empty() {
        1
    } else if suffix == "b" {
        512
    } else {
        let mut chars = suffix.chars();
        let letter = chars.next().unwrap();
        let rest: String = chars.collect();
        let idx = match "KMGTPEZYRQ".find(letter) {
            Some(x) => x as u32 + 1,
            None => return Err(format!("invalid suffix in {} argument {}", label, q(s))),
        };
        match rest.as_str() {
            "" | "iB" => 1024u128.pow(idx),
            "B" => 1000u128.pow(idx),
            _ => return Err(format!("invalid suffix in {} argument {}", label, q(s))),
        }
    };
    match num.checked_mul(mult) {
        Some(x) if x <= u64::MAX as u128 => Ok(x as u64),
        _ => Err(format!("{} argument {} too large", label, q(s))),
    }
}

/// Old-style operand offset: [+]OFFSET[.][b]
fn parse_old(s: &str) -> u64 {
    let mut t = s.strip_prefix('+').unwrap_or(s);
    let mut mult = 1u64;
    if let Some(r) = t.strip_suffix('b') {
        t = r;
        mult = 512;
    }
    let mut decimal = false;
    if let Some(r) = t.strip_suffix('.') {
        t = r;
        decimal = true;
    }
    let (digits, radix) = if !decimal && (t.starts_with("0x") || t.starts_with("0X")) {
        (&t[2..], 16)
    } else if !decimal && t.len() > 1 && t.starts_with('0') {
        (&t[1..], 8)
    } else {
        (t, 10)
    };
    let ok = !digits.is_empty() && digits.chars().all(|c| c.is_digit(radix));
    if !ok {
        die(&format!("invalid offset {}", q(s)));
    }
    match u64::from_str_radix(digits, radix).ok().and_then(|v| v.checked_mul(mult)) {
        Some(v) => v,
        None => die(&format!("offset {} is too large", q(s))),
    }
}

fn decode_format(t: &str, specs: &mut Vec<Spec>) {
    let b = t.as_bytes();
    let start = specs.len();
    let bad = || -> ! { die(&format!("invalid type string {}", q(t))) };
    if b.is_empty() {
        bad();
    }
    let mut i = 0;
    while i < b.len() {
        let c = b[i];
        i += 1;
        let mut take_num = |i: &mut usize| -> Option<usize> {
            let s = *i;
            while *i < b.len() && b[*i].is_ascii_digit() {
                *i += 1;
            }
            if *i == s { None } else { t[s..*i].parse().ok() }
        };
        match c {
            b'a' | b'c' => {
                let _ = take_num(&mut i);
                specs.push(Spec { kind: if c == b'a' { Kind::Named } else { Kind::Char }, size: 1, z: false, fl: 0 });
            }
            b'd' | b'o' | b'u' | b'x' => {
                let kind = match c { b'd' => Kind::SInt, b'o' => Kind::Oct, b'u' => Kind::UInt, _ => Kind::Hex };
                let size = if i < b.len() && b[i].is_ascii_digit() {
                    take_num(&mut i).unwrap()
                } else if i < b.len() && "CSIL".as_bytes().contains(&b[i]) {
                    i += 1;
                    match b[i - 1] { b'C' => 1, b'S' => 2, b'I' => 4, _ => 8 }
                } else {
                    4
                };
                if ![1, 2, 4, 8].contains(&size) {
                    bad();
                }
                specs.push(Spec { kind, size, z: false, fl: 0 });
            }
            b'f' => {
                let (size, fl) = if i < b.len() && b[i].is_ascii_digit() {
                    let n = take_num(&mut i).unwrap();
                    (n, match n { 2 => b'H', 4 => b'F', 8 => b'D', 16 => b'L', _ => 0 })
                } else if i < b.len() && b"FDLBH".contains(&b[i]) {
                    i += 1;
                    match b[i - 1] { b'F' => (4, b'F'), b'D' => (8, b'D'), b'L' => (16, b'L'), b'B' => (2, b'B'), _ => (2, b'H') }
                } else {
                    (8, b'D')
                };
                if ![2, 4, 8, 16].contains(&size) || fl == 0 {
                    bad();
                }
                specs.push(Spec { kind: Kind::Float, size, z: false, fl });
            }
            b'z' => {
                if specs.len() == start {
                    bad();
                }
                specs.last_mut().unwrap().z = true;
            }
            _ => die(&format!("invalid character '{}' in type string {}", c as char, q(t))),
        }
    }
}

fn long_match(name: &str) -> Result<(&'static str, u8), String> {
    if let Some(&(n, a)) = LONGS.iter().find(|(n, _)| *n == name) {
        return Ok((n, a));
    }
    let cands: Vec<&(&str, u8)> = LONGS.iter().filter(|(n, _)| n.starts_with(name)).collect();
    match cands.len() {
        0 => Err(format!("unrecognized option '--{}'", name)),
        1 => Ok((cands[0].0, cands[0].1)),
        _ => {
            let mut m = format!("option '--{}' is ambiguous; possibilities:", name);
            for c in &cands {
                m.push_str(&format!(" '--{}'", c.0));
            }
            Err(m)
        }
    }
}

fn parse_args(args: &[String]) -> (Opts, Vec<String>) {
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut o = Opts {
        radix: Radix::O, big: false, skip: None, read: None, strings: None, verbose: false,
        width: None, traditional: false, fmts: vec![], format_given: false,
    };
    let mut ops = vec![];
    let mut only_ops = false;
    let mut i = 0;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if only_ops || a == "-" || !a.starts_with('-') {
            ops.push(a);
            if posix {
                only_ops = true;
            }
            continue;
        }
        if a == "--" {
            only_ops = true;
            continue;
        }
        // (name, value)
        let mut pending: Vec<(String, Option<String>)> = vec![];
        if let Some(body) = a.strip_prefix("--") {
            let (name, val) = match body.find('=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_string())),
                None => (body, None),
            };
            let (full, has) = match long_match(name) {
                Ok(x) => x,
                Err(m) => usage_err(&m),
            };
            let val = match (has, val) {
                (0, Some(_)) => usage_err(&format!("option '--{}' doesn't allow an argument", full)),
                (1, None) => {
                    if i < args.len() {
                        i += 1;
                        Some(args[i - 1].clone())
                    } else {
                        usage_err(&format!("option '--{}' requires an argument", full))
                    }
                }
                (_, v) => v,
            };
            pending.push((full.to_string(), val));
        } else {
            let chars: Vec<char> = a[1..].chars().collect();
            let mut k = 0;
            while k < chars.len() {
                let c = chars[k];
                k += 1;
                match c {
                    'A' | 'j' | 'N' | 'S' | 't' => {
                        let rest: String = chars[k..].iter().collect();
                        k = chars.len();
                        let v = if !rest.is_empty() {
                            rest
                        } else if i < args.len() {
                            i += 1;
                            args[i - 1].clone()
                        } else {
                            usage_err(&format!("option requires an argument -- '{}'", c))
                        };
                        pending.push((c.to_string(), Some(v)));
                    }
                    'w' => {
                        let rest: String = chars[k..].iter().collect();
                        k = chars.len();
                        pending.push(("w".into(), if rest.is_empty() { None } else { Some(rest) }));
                    }
                    'a' | 'b' | 'c' | 'd' | 'f' | 'i' | 'l' | 'o' | 's' | 'x' | 'v' => {
                        pending.push((c.to_string(), None));
                    }
                    _ => usage_err(&format!("invalid option -- '{}'", c)),
                }
            }
        }
        for (name, val) in pending {
            apply(&mut o, &name, val);
        }
    }
    (o, ops)
}

fn apply(o: &mut Opts, name: &str, val: Option<String>) {
    let v = val.clone().unwrap_or_default();
    match name {
        "address-radix" | "A" => {
            let c = v.chars().next().unwrap_or(' ');
            o.radix = match (v.len(), c) {
                (1, 'd') => Radix::D,
                (1, 'o') => Radix::O,
                (1, 'x') => Radix::X,
                (1, 'n') => Radix::N,
                _ => die(&format!("invalid output address radix '{}'; it must be one character from [doxn]", c)),
            };
        }
        "endian" => match v.as_str() {
            "big" => o.big = true,
            "little" => o.big = false,
            _ => usage_err(&format!("invalid argument {} for '--endian'\nValid arguments are:\n  - 'big'\n  - 'little'", q(&v)).replace("Valid", "Valid")),
        },
        "format" | "t" => {
            o.fmts.push(v);
            o.format_given = true;
        }
        "skip-bytes" | "j" => o.skip = Some(or_die(parse_num(&v, if name == "j" { "-j" } else { "--skip-bytes" }))),
        "read-bytes" | "N" => o.read = Some(or_die(parse_num(&v, if name == "N" { "-N" } else { "--read-bytes" }))),
        "strings" | "S" => {
            o.strings = Some(match val {
                None => 3,
                Some(s) => or_die(parse_num(&s, if name == "S" { "-S" } else { "--strings" })),
            })
        }
        "output-duplicates" | "v" => o.verbose = true,
        "width" | "w" => {
            o.width = Some(match val {
                None => 32,
                Some(s) => match parse_num(&s, "-w") {
                    Ok(n) => n,
                    Err(_) => die(&format!("invalid line width: {}", q(&s))),
                },
            })
        }
        "traditional" => o.traditional = true,
        "help" => {
            print!("{}", HELP);
            std::process::exit(0)
        }
        "version" => {
            print!("od (GNU coreutils) 9.7\nCopyright (C) 2025 Free Software Foundation, Inc.\nLicense GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.\nThis is free software: you are free to change and redistribute it.\nThere is NO WARRANTY, to the extent permitted by law.\n");
            std::process::exit(0)
        }
        _ => {
            // short format flags
            let s = match name {
                "a" => "a", "b" => "o1", "c" => "c", "d" => "u2", "f" => "fF", "i" => "dI",
                "l" => "dL", "o" => "o2", "s" => "d2", "x" => "x2", _ => "",
            };
            o.fmts.push(s.to_string());
            o.format_given = true;
        }
    }
}

fn or_die<T>(r: Result<T, String>) -> T {
    match r {
        Ok(x) => x,
        Err(m) => die(&m),
    }
}

struct Input {
    names: Vec<String>,
    next: usize,
    cur: Option<(String, Box<dyn Read>)>,
    buf: Vec<u8>,
    pos: usize,
    len: usize,
    status: i32,
}

impl Input {
    fn raw_read(&mut self, buf: &mut [u8]) -> usize {
        loop {
            if self.cur.is_none() {
                if self.next >= self.names.len() {
                    return 0;
                }
                let name = self.names[self.next].clone();
                self.next += 1;
                if name == "-" {
                    self.cur = Some((name, Box::new(io::stdin())));
                } else {
                    match File::open(&name) {
                        Ok(f) => self.cur = Some((name, Box::new(f))),
                        Err(e) => {
                            eprintln!("od: {}: {}", q(&name), errstr(&e));
                            self.status = 1;
                            continue;
                        }
                    }
                }
            }
            let (name, r) = self.cur.as_mut().unwrap();
            match r.read(buf) {
                Ok(0) => self.cur = None,
                Ok(n) => return n,
                Err(e) if e.kind() == io::ErrorKind::Interrupted => {}
                Err(e) => {
                    eprintln!("od: {}: read error: {}", q(name), errstr(&e));
                    self.status = 1;
                    self.cur = None;
                }
            }
        }
    }

    /// Fill `out` as much as possible from the concatenated input.
    fn fill(&mut self, out: &mut [u8]) -> usize {
        let mut got = 0;
        while got < out.len() {
            if self.pos < self.len {
                let n = (out.len() - got).min(self.len - self.pos);
                out[got..got + n].copy_from_slice(&self.buf[self.pos..self.pos + n]);
                self.pos += n;
                got += n;
                continue;
            }
            let mut b = std::mem::take(&mut self.buf);
            let n = self.raw_read(&mut b);
            self.buf = b;
            if n == 0 {
                break;
            }
            self.pos = 0;
            self.len = n;
        }
        got
    }

    fn skip(&mut self, mut n: u64) {
        let mut tmp = vec![0u8; 65536];
        while n > 0 {
            let want = n.min(tmp.len() as u64) as usize;
            let got = self.fill(&mut tmp[..want]);
            if got == 0 {
                die("cannot skip past end of combined input");
            }
            n -= got as u64;
        }
    }
}

fn addr_width(r: Radix) -> usize {
    match r {
        Radix::O | Radix::D => 7,
        Radix::X => 6,
        Radix::N => 0,
    }
}

struct Cfg {
    radix: Radix,
    big: bool,
    verbose: bool,
    specs: Vec<Spec>,
    width: usize,
    label: Option<u64>,
    skip: u64,
}

impl Cfg {
    fn addr_field(&self, addr: u64) -> String {
        let a = match self.radix {
            Radix::O => format!("{:07o}", addr),
            Radix::D => format!("{:07}", addr),
            Radix::X => format!("{:06x}", addr),
            Radix::N => return String::new(),
        };
        match self.label {
            Some(l) => {
                let lv = l.wrapping_add(addr - self.skip);
                let ls = match self.radix {
                    Radix::O => format!("{:07o}", lv),
                    Radix::D => format!("{:07}", lv),
                    _ => format!("{:06x}", lv),
                };
                format!("{} ({})", a, ls)
            }
            None => a,
        }
    }
}

const NAMES: [&str; 33] = [
    "nul", "soh", "stx", "etx", "eot", "enq", "ack", "bel", "bs", "ht", "nl", "vt", "ff", "cr", "so", "si",
    "dle", "dc1", "dc2", "dc3", "dc4", "nak", "syn", "etb", "can", "em", "sub", "esc", "fs", "gs", "rs", "us", "sp",
];

fn field_width(sp: &Spec) -> usize {
    match sp.kind {
        Kind::Named | Kind::Char => 4,
        Kind::Oct => (sp.size * 8).div_ceil(3),
        Kind::Hex => sp.size * 2,
        Kind::UInt => [3, 5, 10, 20][sp.size.trailing_zeros() as usize],
        Kind::SInt => [4, 6, 11, 20][sp.size.trailing_zeros() as usize],
        Kind::Float => float_prec(sp) + 7,
    }
}

fn float_prec(sp: &Spec) -> usize {
    match sp.fl {
        b'H' => 6,
        b'B' => 5,
        b'F' => 9,
        b'D' => 18,
        _ => 21,
    }
}

/// C-style %*.*e formatting.
fn fmt_e(v: f64, prec: usize, width: usize) -> String {
    let s = if v.is_nan() {
        if v.is_sign_negative() { "-nan".to_string() } else { "nan".to_string() }
    } else if v.is_infinite() {
        if v < 0.0 { "-inf".to_string() } else { "inf".to_string() }
    } else {
        let e = format!("{:.*e}", prec, v);
        let (m, x) = e.split_once('e').unwrap();
        let x: i32 = x.parse().unwrap();
        format!("{}e{}{:02}", m, if x < 0 { '-' } else { '+' }, x.abs())
    };
    format!("{:>w$}", s, w = width)
}

fn float_value(sp: &Spec, b: &[u8]) -> f64 {
    match sp.fl {
        b'H' => {
            let h = u16::from_le_bytes([b[0], b[1]]) as u32;
            let sign = if h & 0x8000 != 0 { -1.0 } else { 1.0 };
            let e = ((h >> 10) & 0x1f) as i32;
            let m = (h & 0x3ff) as f64;
            sign * if e == 0 {
                m * 2f64.powi(-24)
            } else if e == 31 {
                if m == 0.0 { f64::INFINITY } else { f64::NAN }
            } else {
                (1.0 + m / 1024.0) * 2f64.powi(e - 15)
            }
        }
        b'B' => f32::from_bits((u16::from_le_bytes([b[0], b[1]]) as u32) << 16) as f64,
        b'F' => f32::from_le_bytes([b[0], b[1], b[2], b[3]]) as f64,
        b'D' => f64::from_le_bytes(b[..8].try_into().unwrap()),
        _ => {
            // x87 extended precision, approximated in f64
            let mant = u64::from_le_bytes(b[..8].try_into().unwrap());
            let se = u16::from_le_bytes([b[8], b[9]]);
            let sign = if se & 0x8000 != 0 { -1.0 } else { 1.0 };
            let e = (se & 0x7fff) as i32;
            if e == 0x7fff {
                return if mant << 1 == 0 { sign * f64::INFINITY } else { f64::NAN };
            }
            let e = if e == 0 { 1 } else { e };
            sign * (mant as f64) * 2f64.powi(e - 16383 - 63)
        }
    }
}

fn format_unit(sp: &Spec, bytes: &[u8], big: bool) -> String {
    let w = field_width(sp);
    let n = sp.size;
    let mut tmp = bytes[..n].to_vec();
    if big {
        tmp.reverse();
    }
    if sp.kind == Kind::Float {
        let v = float_value(sp, &tmp);
        return fmt_e(v, float_prec(sp), w);
    }
    let mut v: u128 = 0;
    for &b in tmp.iter().rev() {
        v = (v << 8) | b as u128;
    }
    let bits = (n * 8) as u32;
    match sp.kind {
        Kind::Named => {
            let c = (v & 0x7f) as u8;
            let s = if (c as usize) < NAMES.len() {
                NAMES[c as usize].to_string()
            } else if c == 127 {
                "del".to_string()
            } else {
                (c as char).to_string()
            };
            format!("{:>w$}", s, w = w)
        }
        Kind::Char => {
            let c = v as u8;
            let s = match c {
                0 => "\\0".to_string(),
                7 => "\\a".to_string(),
                8 => "\\b".to_string(),
                12 => "\\f".to_string(),
                10 => "\\n".to_string(),
                13 => "\\r".to_string(),
                9 => "\\t".to_string(),
                11 => "\\v".to_string(),
                0x20..=0x7e => (c as char).to_string(),
                _ => format!("\\{:03o}", c),
            };
            format!("{:>w$}", s, w = w)
        }
        Kind::Oct => format!("{:0w$o}", v, w = w),
        Kind::Hex => format!("{:0w$x}", v, w = w),
        Kind::UInt => format!("{:>w$}", v, w = w),
        Kind::SInt => {
            let sv = ((v << (128 - bits)) as i128) >> (128 - bits);
            format!("{:>w$}", sv, w = w)
        }
        Kind::Float => unreachable!(),
    }
}

fn print_line(o: &mut impl Write, cfg: &Cfg, addr: u64, data: &[u8]) {
    let aw = addr_width(cfg.radix);
    for (si, sp) in cfg.specs.iter().enumerate() {
        if cfg.radix != Radix::N {
            if si == 0 {
                let _ = write!(o, "{}", cfg.addr_field(addr));
            } else {
                let _ = write!(o, "{:w$}", "", w = aw);
            }
        }
        let units = cfg.width / sp.size;
        let used = data.len().div_ceil(sp.size);
        let w = field_width(sp);
        let sep = !matches!(sp.kind, Kind::Named | Kind::Char);
        let count = if sp.z { units } else { used };
        for k in 0..count {
            let text = if k < used {
                let mut chunk = [0u8; 16];
                let s = k * sp.size;
                let e = (s + sp.size).min(data.len());
                chunk[..e - s].copy_from_slice(&data[s..e]);
                format_unit(sp, &chunk[..sp.size], cfg.big)
            } else {
                " ".repeat(w)
            };
            if sep {
                let _ = write!(o, " ");
            }
            let _ = write!(o, "{}", text);
        }
        if sp.z {
            let s: String = data
                .iter()
                .map(|&c| if (0x20..=0x7e).contains(&c) { c as char } else { '.' })
                .collect();
            let _ = write!(o, "  >{}<", s);
        }
        let _ = writeln!(o);
    }
}

fn dump(o: &mut impl Write, inp: &mut Input, cfg: &Cfg, read: Option<u64>) {
    let w = cfg.width;
    let mut buf = vec![0u8; w];
    let mut prev = vec![0u8; w];
    let mut have_prev = false;
    let mut star = false;
    let mut addr = cfg.skip;
    let mut remaining = read;
    loop {
        let want = match remaining {
            Some(r) => r.min(w as u64) as usize,
            None => w,
        };
        if want == 0 {
            break;
        }
        let n = inp.fill(&mut buf[..want]);
        if n == 0 {
            break;
        }
        if let Some(r) = remaining.as_mut() {
            *r -= n as u64;
        }
        if n == w && have_prev && !cfg.verbose && buf == prev {
            if !star {
                let _ = writeln!(o, "*");
                star = true;
            }
        } else {
            star = false;
            print_line(o, cfg, addr, &buf[..n]);
            if n == w {
                prev.copy_from_slice(&buf);
                have_prev = true;
            } else {
                have_prev = false;
            }
        }
        addr += n as u64;
    }
    if cfg.radix != Radix::N {
        let _ = writeln!(o, "{}", cfg.addr_field(addr));
    }
}

fn strings(o: &mut impl Write, inp: &mut Input, minlen: usize, radix: Radix, skip: u64, read: Option<u64>) {
    let mut buf = vec![0u8; 65536];
    let mut run: Vec<u8> = vec![];
    let mut start = 0u64;
    let mut pos = skip;
    let mut remaining = read;
    loop {
        let want = match remaining {
            Some(r) => r.min(buf.len() as u64) as usize,
            None => buf.len(),
        };
        if want == 0 {
            break;
        }
        let n = inp.fill(&mut buf[..want]);
        if n == 0 {
            break;
        }
        if let Some(r) = remaining.as_mut() {
            *r -= n as u64;
        }
        for &b in &buf[..n] {
            if b == 0 {
                if !run.is_empty() && run.len() >= minlen {
                    let s = String::from_utf8_lossy(&run).into_owned();
                    let line = match radix {
                        Radix::N => s,
                        Radix::O => format!("{:07o} {}", start, s),
                        Radix::D => format!("{:07} {}", start, s),
                        Radix::X => format!("{:06x} {}", start, s),
                    };
                    let _ = writeln!(o, "{}", line);
                }
                run.clear();
            } else if (0x20..=0x7e).contains(&b) {
                if run.is_empty() {
                    start = pos;
                }
                run.push(b);
            } else {
                run.clear();
            }
            pos += 1;
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (mut o, mut ops) = parse_args(&args);
    if o.traditional {
        if ops.len() > 3 {
            usage_err(&format!("extra operand {}", q(&ops[3])));
        }
    } else if let Some(last) = ops.last() {
        if last.starts_with('+') || (ops.len() == 2 && last.starts_with(|c: char| c.is_ascii_digit())) {
            let off = ops.pop().unwrap();
            o.skip = Some(parse_old(&off));
        }
    }
    let mut label = None;
    if o.traditional {
        let rest: Vec<String> = ops.drain(..).collect();
        ops = rest.iter().take(1).cloned().collect();
        if let Some(off) = rest.get(1) {
            o.skip = Some(parse_old(off));
        }
        if let Some(l) = rest.get(2) {
            label = Some(parse_old(l));
        }
    }
    let skip = o.skip.or(o.skip).unwrap_or(0);
    let skip = if o.skip.is_some() { skip } else { 0 };
    if ops.is_empty() {
        ops.push("-".to_string());
    }

    if let Some(minlen) = o.strings {
        if o.format_given {
            usage_err("no type may be specified when dumping strings");
        }
        let mut inp = Input { names: ops, next: 0, cur: None, buf: vec![0u8; 65536], pos: 0, len: 0, status: 0 };
        inp.skip(skip);
        let stdout = io::stdout();
        let mut out = BufWriter::new(stdout.lock());
        strings(&mut out, &mut inp, minlen as usize, o.radix, skip, o.read);
        let _ = out.flush();
        std::process::exit(inp.status);
    }

    let mut fmts = o.fmts.clone();
    if fmts.is_empty() {
        fmts.push("o2".to_string());
    }
    let mut specs = vec![];
    for f in &fmts {
        decode_format(f, &mut specs);
    }
    let mut lcm = 1usize;
    for s in &specs {
        let (a, b) = (lcm, s.size);
        let mut x = a;
        let mut y = b;
        while y != 0 {
            let t = x % y;
            x = y;
            y = t;
        }
        lcm = a / x * b;
    }
    let mut width = o.width.unwrap_or(16) as usize;
    if width == 0 || width % lcm != 0 {
        let fixed = if width < lcm { lcm } else { width - width % lcm };
        if width != 0 {
            eprintln!("od: warning: invalid width {}; using {} instead", width, fixed);
        }
        width = fixed;
    }
    let cfg = Cfg { radix: o.radix, big: o.big, verbose: o.verbose, specs, width, label, skip };
    let mut inp = Input { names: ops, next: 0, cur: None, buf: vec![0u8; 65536], pos: 0, len: 0, status: 0 };
    inp.skip(skip);
    let stdout = io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    dump(&mut out, &mut inp, &cfg, o.read);
    let _ = out.flush();
    std::process::exit(inp.status);
}
