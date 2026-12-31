mod fmt;

use std::env;
use std::ffi::OsString;
use std::fs::File;
use std::io::{self, Read, Write};
use std::process::exit;

pub struct Spec {
    pub ty: u8,
    pub size: usize,
    pub ascii: bool,
}

pub struct Opts {
    pub radix: u8,
    pub big: bool,
    pub skip: u64,
    pub read: Option<u64>,
    pub strings: Option<usize>,
    pub specs: Vec<Spec>,
    pub dup: bool,
    pub width: Option<u64>,
    pub label: Option<u64>,
}

const HINT: &str = "Try 'od --help' for more information.";

fn fail_usage(msg: &str) -> ! {
    eprintln!("od: {}\n{}", msg, HINT);
    exit(1)
}

fn fail(msg: &str) -> ! {
    eprintln!("od: {}", msg);
    exit(1)
}

fn suffix_mult(s: &str) -> Option<u64> {
    if s.is_empty() {
        return Some(1);
    }
    if s == "b" {
        return Some(512);
    }
    let mut cs = s.chars();
    let c = cs.next()?;
    let e: u32 = match c {
        'k' | 'K' => 1,
        'M' => 2,
        'G' => 3,
        'T' => 4,
        'P' => 5,
        'E' => 6,
        'Z' => 7,
        'Y' => 8,
        'R' => 9,
        'Q' => 10,
        _ => return None,
    };
    match cs.as_str() {
        "" | "iB" => 1024u64.checked_pow(e),
        "B" => 1000u64.checked_pow(e),
        _ => None,
    }
}

// Number with optional 0x / 0 prefix and multiplicative suffix.
fn parse_num(s: &str) -> Option<u64> {
    let b = s.as_bytes();
    let (base, ds) = if b.len() > 1 && b[0] == b'0' && (b[1] == b'x' || b[1] == b'X') {
        (16, 2)
    } else if b.len() > 1 && b[0] == b'0' {
        (8, 1)
    } else {
        (10, 0)
    };
    let mut end = ds;
    while end < b.len() && (b[end] as char).is_digit(base) {
        end += 1;
    }
    if end == ds {
        return None;
    }
    let n = u64::from_str_radix(&s[ds..end], base).ok()?;
    n.checked_mul(suffix_mult(&s[end..])?)
}

// Traditional offset/label: [+]N[.][b]; leading 0x = hex, else octal unless '.'.
fn parse_old(s: &str) -> Option<u64> {
    let mut t = s.strip_prefix('+').unwrap_or(s);
    let hex = t.starts_with("0x") || t.starts_with("0X");
    let mut mult = 1u64;
    let mut dec = false;
    if !hex {
        if let Some(x) = t.strip_suffix('b') {
            t = x;
            mult = 512;
        }
        if let Some(x) = t.strip_suffix('.') {
            t = x;
            dec = true;
        }
    }
    let (base, digits) = if hex {
        (16, &t[2..])
    } else if dec {
        (10, t)
    } else {
        (8, t)
    };
    if digits.is_empty() || !digits.chars().all(|c| c.is_digit(base)) {
        return None;
    }
    u64::from_str_radix(digits, base).ok()?.checked_mul(mult)
}

fn parse_types(s: &str, out: &mut Vec<Spec>) -> Result<(), String> {
    let bad = || format!("invalid type string '{}'", s);
    let b = s.as_bytes();
    if b.is_empty() {
        return Err(bad());
    }
    let mut i = 0;
    while i < b.len() {
        let ty = b[i];
        i += 1;
        if !b"acdfoux".contains(&ty) {
            return Err(bad());
        }
        let mut size: Option<usize> = None;
        if i < b.len() && b[i].is_ascii_digit() {
            let st = i;
            while i < b.len() && b[i].is_ascii_digit() {
                i += 1;
            }
            size = Some(s[st..i].parse::<usize>().map_err(|_| bad())?);
        } else if i < b.len() {
            let c = b[i];
            let mapped = match (ty, c) {
                (b'f', b'F') => Some(4),
                (b'f', b'D') => Some(8),
                (b'f', b'L') => Some(16),
                (b'f', b'H') | (b'f', b'B') => Some(2),
                (b'd' | b'o' | b'u' | b'x', b'C') => Some(1),
                (b'd' | b'o' | b'u' | b'x', b'S') => Some(2),
                (b'd' | b'o' | b'u' | b'x', b'I') => Some(4),
                (b'd' | b'o' | b'u' | b'x', b'L') => Some(8),
                _ => None,
            };
            if let Some(m) = mapped {
                size = Some(m);
                i += 1;
            }
        }
        let mut ascii = false;
        if i < b.len() && b[i] == b'z' {
            ascii = true;
            i += 1;
        }
        let (size, ok) = match ty {
            b'a' | b'c' => (1, size.is_none()),
            b'f' => {
                let s = size.unwrap_or(8);
                (s, matches!(s, 2 | 4 | 8 | 16))
            }
            _ => {
                let s = size.unwrap_or(4);
                (s, matches!(s, 1 | 2 | 4 | 8))
            }
        };
        if !ok {
            return Err(bad());
        }
        out.push(Spec { ty, size, ascii });
    }
    Ok(())
}

const LONGS: &[(&str, u8, char)] = &[
    ("address-radix", 1, 'A'),
    ("endian", 1, 'E'),
    ("skip-bytes", 1, 'j'),
    ("read-bytes", 1, 'N'),
    ("format", 1, 't'),
    ("output-duplicates", 0, 'v'),
    ("strings", 2, 'S'),
    ("traditional", 0, 'T'),
    ("width", 2, 'w'),
    ("help", 0, 'h'),
    ("version", 0, 'V'),
];

fn shorthand(c: char) -> Option<&'static str> {
    Some(match c {
        'a' => "a",
        'b' => "o1",
        'c' => "c",
        'd' => "u2",
        'f' => "fF",
        'i' => "dI",
        'l' => "dL",
        'o' => "o2",
        's' => "d2",
        'x' => "x2",
        _ => return None,
    })
}

struct Parser {
    o: Opts,
    traditional: bool,
}

impl Parser {
    fn apply(&mut self, key: char, val: Option<String>) {
        let o = &mut self.o;
        match key {
            'A' => {
                let v = val.unwrap_or_default();
                o.radix = match v.as_str() {
                    "d" => b'd',
                    "o" => b'o',
                    "x" => b'x',
                    "n" => b'n',
                    _ => fail(&format!(
                        "invalid output address radix '{}'; it must be one of: d o x n",
                        v
                    )),
                };
            }
            'E' => {
                let v = val.unwrap_or_default();
                o.big = match v.as_str() {
                    "big" => true,
                    "little" => false,
                    _ => fail_usage(&format!("invalid argument '{}' for '--endian'", v)),
                };
            }
            'j' => {
                let v = val.unwrap_or_default();
                o.skip = parse_num(&v).unwrap_or_else(|| fail(&format!("invalid number '{}'", v)));
            }
            'N' => {
                let v = val.unwrap_or_default();
                o.read = Some(parse_num(&v).unwrap_or_else(|| fail(&format!("invalid number '{}'", v))));
            }
            't' => {
                let v = val.unwrap_or_default();
                if let Err(e) = parse_types(&v, &mut o.specs) {
                    fail(&e);
                }
            }
            'S' => {
                o.strings = Some(match val {
                    None => 3,
                    Some(v) => parse_num(&v).unwrap_or_else(|| fail(&format!("invalid number '{}'", v))) as usize,
                });
            }
            'v' => o.dup = true,
            'w' => {
                o.width = Some(match val {
                    None => 32,
                    Some(v) => parse_num(&v).unwrap_or_else(|| fail(&format!("invalid number '{}'", v))),
                });
            }
            'T' => self.traditional = true,
            'h' => {
                print!("{}", HELP);
                exit(0);
            }
            'V' => {
                print!("{}", VERSION);
                exit(0);
            }
            c => {
                if let Some(t) = shorthand(c) {
                    parse_types(t, &mut o.specs).unwrap();
                }
            }
        }
    }

    fn long(&mut self, arg: &str, args: &[String], idx: &mut usize) {
        let body = &arg[2..];
        let (name, inline) = match body.find('=') {
            Some(p) => (&body[..p], Some(body[p + 1..].to_string())),
            None => (body, None),
        };
        let cands: Vec<&(&str, u8, char)> = match LONGS.iter().find(|l| l.0 == name) {
            Some(l) => vec![l],
            None => LONGS.iter().filter(|l| l.0.starts_with(name)).collect(),
        };
        if cands.is_empty() {
            fail_usage(&format!("unrecognized option '--{}'", name));
        }
        if cands.len() > 1 {
            let list: Vec<String> = cands.iter().map(|l| format!("'--{}'", l.0)).collect();
            fail_usage(&format!(
                "option '--{}' is ambiguous; possibilities: {}",
                name,
                list.join(" ")
            ));
        }
        let (lname, kind, key) = *cands[0];
        let val = match (kind, inline) {
            (0, Some(_)) => fail_usage(&format!("option '--{}' doesn't allow an argument", lname)),
            (0, None) => None,
            (1, Some(v)) => Some(v),
            (1, None) => {
                if *idx + 1 < args.len() {
                    *idx += 1;
                    Some(args[*idx].clone())
                } else {
                    fail_usage(&format!("option '--{}' requires an argument", lname))
                }
            }
            (_, v) => v,
        };
        self.apply(key, val);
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
An OFFSET operand means -j OFFSET.  LABEL means -A d -t d OFFSET.

Mandatory arguments to long options are mandatory for short options too.
  -A, --address-radix=RADIX   output format for file offsets; RADIX is one
                                of [doxn], for Decimal, Octal, Hex or None
      --endian={big|little}   swap input bytes according the specified order
  -j, --skip-bytes=BYTES      skip BYTES input bytes first
  -N, --read-bytes=BYTES      limit dump to BYTES input bytes
  -S, --strings[=BYTES]       output strings of at least BYTES graphic chars;
                                3 is implied when BYTES is not specified
  -t, --format=TYPE           select output format or formats
  -v, --output-duplicates     do not use * to mark line suppression
  -w, --width[=BYTES]         output BYTES bytes per output line;
                                32 is implied when BYTES is not specified;
                                default is 16
      --traditional           accept arguments in traditional format
  -a                          same as -t a,  select named characters, ignoring high-order bit
  -b                          same as -t o1, select octal bytes
  -c                          same as -t c,  select ASCII characters or backslash escapes
  -d                          same as -t u2, select unsigned decimal 2-byte units
  -f                          same as -t fF, select floats
  -i                          same as -t dI, select decimal ints
  -l                          same as -t dL, select decimal longs
  -o                          same as -t o2, select octal 2-byte units
  -s                          same as -t d2, select decimal 2-byte units
  -x                          same as -t x2, select hexadecimal 2-byte units

      --help     display this help and exit
      --version  output version information and exit
";

const VERSION: &str = "od (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.
";

fn read_all(name: &str, buf: &mut Vec<u8>, failed: &mut bool) {
    let res: io::Result<usize> = if name == "-" {
        io::stdin().lock().read_to_end(buf)
    } else {
        match File::open(name) {
            Ok(mut f) => f.read_to_end(buf),
            Err(e) => Err(e),
        }
    };
    if let Err(e) = res {
        let msg = e.to_string();
        let msg = match msg.find(" (os error") {
            Some(p) => msg[..p].to_string(),
            None => msg,
        };
        eprintln!("od: {}: {}", name, msg);
        *failed = true;
    }
}

fn main() {
    let args: Vec<String> = env::args_os()
        .skip(1)
        .map(|a: OsString| a.to_string_lossy().into_owned())
        .collect();
    let mut p = Parser {
        o: Opts {
            radix: b'o',
            big: false,
            skip: 0,
            read: None,
            strings: None,
            specs: Vec::new(),
            dup: false,
            width: None,
            label: None,
        },
        traditional: false,
    };
    let posix = env::var_os("POSIXLY_CORRECT").is_some();
    let mut ops: Vec<String> = Vec::new();
    let mut i = 0;
    while i < args.len() {
        let a = args[i].clone();
        if a == "--" {
            ops.extend(args[i + 1..].iter().cloned());
            break;
        }
        if a.starts_with("--") {
            p.long(&a, &args, &mut i);
        } else if a.starts_with('-') && a.len() > 1 {
            let chars: Vec<char> = a[1..].chars().collect();
            let mut j = 0;
            while j < chars.len() {
                let c = chars[j];
                let rest: String = chars[j + 1..].iter().collect();
                match c {
                    'A' | 'j' | 'N' | 't' => {
                        let v = if !rest.is_empty() {
                            rest.clone()
                        } else if i + 1 < args.len() {
                            i += 1;
                            args[i].clone()
                        } else {
                            fail_usage(&format!("option requires an argument -- '{}'", c))
                        };
                        p.apply(c, Some(v));
                        break;
                    }
                    'S' | 'w' => {
                        let v = if rest.is_empty() { None } else { Some(rest.clone()) };
                        p.apply(c, v);
                        break;
                    }
                    'a' | 'b' | 'c' | 'd' | 'f' | 'i' | 'l' | 'o' | 's' | 'x' | 'v' => {
                        p.apply(c, None);
                    }
                    _ => fail_usage(&format!("invalid option -- '{}'", c)),
                }
                j += 1;
            }
        } else if posix {
            ops.extend(args[i..].iter().cloned());
            break;
        } else {
            ops.push(a);
        }
        i += 1;
    }

    let mut o = p.o;
    let mut files: Vec<String> = Vec::new();
    if p.traditional {
        if ops.len() > 3 {
            fail_usage("too many operands");
        }
        let mut it = ops.into_iter();
        if let Some(f) = it.next() {
            files.push(f);
        }
        if let Some(off) = it.next() {
            o.skip = parse_old(&off).unwrap_or_else(|| fail(&format!("invalid offset '{}'", off)));
        }
        if let Some(l) = it.next() {
            o.label = Some(parse_old(&l).unwrap_or_else(|| fail(&format!("invalid label '{}'", l))));
        }
    } else {
        let mut ops = ops;
        if let Some(last) = ops.last().cloned() {
            if last.starts_with('+') || (ops.len() == 2 && last.starts_with(|c: char| c.is_ascii_digit())) {
                ops.pop();
                o.skip = parse_old(&last).unwrap_or_else(|| fail(&format!("invalid offset '{}'", last)));
            }
        }
        files = ops;
    }
    if files.is_empty() {
        files.push("-".to_string());
    }
    if o.specs.is_empty() {
        parse_types("o2", &mut o.specs).unwrap();
    }

    let mut failed = false;
    let mut data = Vec::new();
    for f in &files {
        read_all(f, &mut data, &mut failed);
    }
    let start = o.skip.min(data.len() as u64) as usize;
    let mut body = &data[start..];
    if let Some(n) = o.read {
        if (n as usize) < body.len() {
            body = &body[..n as usize];
        }
    }
    let mut out = Vec::new();
    match o.strings {
        Some(min) => fmt::strings(&mut out, body, o.skip, min, o.radix),
        None => fmt::dump(&mut out, body, o.skip, &o),
    }
    let so = io::stdout();
    let mut lock = so.lock();
    let _ = lock.write_all(&out);
    let _ = lock.flush();
    exit(if failed { 1 } else { 0 });
}
