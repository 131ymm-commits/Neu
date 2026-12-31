mod fmtout;

use fmtout::{ascii_col, decode_format, item_str, Spec};
use std::fs::File;
use std::io::{self, BufWriter, Read, Write};

const PROG: &str = "od";

fn fail(msg: &str) -> ! {
    eprintln!("{}: {}", PROG, msg);
    std::process::exit(1);
}

fn usage_fail() -> ! {
    eprintln!("Try '{} --help' for more information.", PROG);
    std::process::exit(1);
}

fn strerror(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

#[derive(PartialEq, Clone, Copy)]
enum ArgKind {
    No,
    Req,
    Opt,
}

const LONGS: [(&str, ArgKind, char); 11] = [
    ("skip-bytes", ArgKind::Req, 'j'),
    ("address-radix", ArgKind::Req, 'A'),
    ("read-bytes", ArgKind::Req, 'N'),
    ("format", ArgKind::Req, 't'),
    ("output-duplicates", ArgKind::No, 'v'),
    ("strings", ArgKind::Opt, 'S'),
    ("traditional", ArgKind::No, 'T'),
    ("width", ArgKind::Opt, 'w'),
    ("endian", ArgKind::Req, 'E'),
    ("help", ArgKind::No, 'H'),
    ("version", ArgKind::No, 'V'),
];

fn short_kind(c: char) -> Option<ArgKind> {
    match c {
        'A' | 't' | 'j' | 'N' => Some(ArgKind::Req),
        'S' | 'w' => Some(ArgKind::Opt),
        'a' | 'b' | 'c' | 'd' | 'f' | 'i' | 'l' | 'o' | 's' | 'x' | 'v' => Some(ArgKind::No),
        _ => None,
    }
}

#[derive(Default)]
struct Opts {
    radix: Option<char>,
    skip: Option<String>,
    nbytes: Option<String>,
    specs: Vec<Spec>,
    dup: bool,
    strings: Option<String>,
    width: Option<String>,
    traditional: bool,
    big_endian: bool,
}

fn add_fmt(o: &mut Opts, s: &str) {
    match decode_format(s) {
        Ok(v) => o.specs.extend(v),
        Err(e) => fail(&e),
    }
}

fn apply(o: &mut Opts, key: char, val: Option<String>) {
    match key {
        'A' => {
            let v = val.unwrap();
            let c = v.chars().next().unwrap_or('\0');
            match c {
                'd' | 'o' | 'x' | 'n' => o.radix = Some(c),
                _ => fail(&format!(
                    "invalid output address radix '{}'; it must be one character from [doxn]",
                    c
                )),
            }
        }
        'a' => add_fmt(o, "a"),
        'b' => add_fmt(o, "o1"),
        'c' => add_fmt(o, "c"),
        'd' => add_fmt(o, "u2"),
        'f' => add_fmt(o, "fF"),
        'i' => add_fmt(o, "dI"),
        'l' => add_fmt(o, "dL"),
        'o' => add_fmt(o, "o2"),
        's' => add_fmt(o, "d2"),
        'x' => add_fmt(o, "x2"),
        't' => add_fmt(o, &val.unwrap()),
        'v' => o.dup = true,
        'j' => o.skip = val,
        'N' => o.nbytes = val,
        'S' => o.strings = Some(val.unwrap_or_else(|| "3".to_string())),
        'w' => o.width = Some(val.unwrap_or_else(|| "32".to_string())),
        'T' => o.traditional = true,
        'E' => match val.unwrap().as_str() {
            "big" => o.big_endian = true,
            "little" => o.big_endian = false,
            v => fail(&format!("invalid argument '{}' for '--endian'\nValid arguments are:\n  - 'big'\n  - 'little'", v)),
        },
        'H' => {
            print!(
                "Usage: od [OPTION]... [FILE]...\n  or:  od [-abcdfilosx]... [FILE] [[+]OFFSET[.][b]]\n  or:  od --traditional [OPTION]... [FILE] [[+]OFFSET[.][b] [+][LABEL][.][b]]\nWrite an unambiguous representation, octal bytes by default,\nof FILE to standard output.  With more than one FILE argument,\nconcatenate them in the listed order to form the input.\n\nWith no FILE, or when FILE is -, read standard input.\n\nMandatory arguments to long options are mandatory for short options too.\n  -A, --address-radix=RADIX   output format for file offsets; RADIX is one\n                                of [doxn], for Decimal, Octal, Hex or None\n      --endian={{big|little}}   swap input bytes according the specified order\n  -j, --skip-bytes=BYTES      skip BYTES input bytes first\n  -N, --read-bytes=BYTES      limit dump to BYTES input bytes\n  -S, --strings[=BYTES]       output strings of at least BYTES graphic chars;\n                                3 is implied when BYTES is not specified\n  -t, --format=TYPE           select output format or formats\n  -v, --output-duplicates     do not use * to mark line suppression\n  -w[BYTES], --width[=BYTES]  output BYTES bytes per output line;\n                                32 is implied when BYTES is not specified\n      --traditional           accept arguments in third form above\n      --help        display this help and exit\n      --version     output version information and exit\n"
            );
            std::process::exit(0);
        }
        'V' => {
            print!("od (GNU coreutils) 9.7\nCopyright (C) 2025 Free Software Foundation, Inc.\nLicense GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.\nThis is free software: you are free to change and redistribute it.\nThere is NO WARRANTY, to the extent permitted by law.\n\nWritten by Jim Meyering.\n");
            std::process::exit(0);
        }
        _ => unreachable!(),
    }
}

fn parse_args(args: &[String]) -> (Opts, Vec<String>) {
    let mut o = Opts::default();
    let mut ops: Vec<String> = Vec::new();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut i = 0;
    let mut only_ops = false;
    while i < args.len() {
        let a = &args[i];
        i += 1;
        if only_ops || a == "-" || !a.starts_with('-') {
            ops.push(a.clone());
            if posix {
                only_ops = true;
            }
            continue;
        }
        if a == "--" {
            only_ops = true;
            continue;
        }
        if let Some(body) = a.strip_prefix("--") {
            let (name, inline) = match body.find('=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_string())),
                None => (body, None),
            };
            let exact: Vec<_> = LONGS.iter().filter(|l| l.0 == name).collect();
            let cands: Vec<_> = if exact.is_empty() {
                LONGS.iter().filter(|l| l.0.starts_with(name)).collect()
            } else {
                exact
            };
            if cands.is_empty() {
                eprintln!("{}: unrecognized option '--{}'", PROG, name);
                usage_fail();
            }
            if cands.len() > 1 {
                eprintln!("{}: option '--{}' is ambiguous", PROG, name);
                usage_fail();
            }
            let (lname, kind, key) = *cands[0];
            let val = match kind {
                ArgKind::No => {
                    if inline.is_some() {
                        eprintln!("{}: option '--{}' doesn't allow an argument", PROG, lname);
                        usage_fail();
                    }
                    None
                }
                ArgKind::Req => match inline {
                    Some(v) => Some(v),
                    None => {
                        if i < args.len() {
                            i += 1;
                            Some(args[i - 1].clone())
                        } else {
                            eprintln!("{}: option '--{}' requires an argument", PROG, lname);
                            usage_fail();
                        }
                    }
                },
                ArgKind::Opt => inline,
            };
            if key == 'T' || key == 'H' || key == 'V' {
                if key == 'T' {
                    o.traditional = true;
                } else {
                    apply(&mut o, key, None);
                }
            } else {
                apply(&mut o, key, val);
            }
            continue;
        }
        // short option cluster
        let chars: Vec<char> = a[1..].chars().collect();
        let mut k = 0;
        while k < chars.len() {
            let c = chars[k];
            k += 1;
            let kind = match short_kind(c) {
                Some(kd) => kd,
                None => {
                    eprintln!("{}: invalid option -- '{}'", PROG, c);
                    usage_fail();
                }
            };
            match kind {
                ArgKind::No => apply(&mut o, c, None),
                ArgKind::Req => {
                    let v: String = if k < chars.len() {
                        chars[k..].iter().collect()
                    } else if i < args.len() {
                        i += 1;
                        args[i - 1].clone()
                    } else {
                        eprintln!("{}: option requires an argument -- '{}'", PROG, c);
                        usage_fail();
                    };
                    apply(&mut o, c, Some(v));
                    break;
                }
                ArgKind::Opt => {
                    let v = if k < chars.len() {
                        Some(chars[k..].iter().collect())
                    } else {
                        None
                    };
                    apply(&mut o, c, v);
                    break;
                }
            }
        }
    }
    (o, ops)
}

#[derive(Debug)]
enum NumErr {
    Invalid,
    Suffix,
    Large,
}

/// xstrtoumax-like parser with base auto-detection and multiplicative suffixes.
fn parse_num(s: &str) -> Result<u64, NumErr> {
    let b = s.as_bytes();
    let (base, start) = if b.len() >= 3 && b[0] == b'0' && (b[1] == b'x' || b[1] == b'X') && b[2].is_ascii_hexdigit() {
        (16, 2)
    } else if !b.is_empty() && b[0] == b'0' {
        (8, 0)
    } else {
        (10, 0)
    };
    let mut i = start;
    let mut v: u64 = 0;
    let mut overflow = false;
    while i < b.len() {
        let d = match (b[i] as char).to_digit(base) {
            Some(d) => d as u64,
            None => break,
        };
        match v.checked_mul(base as u64).and_then(|x| x.checked_add(d)) {
            Some(x) => v = x,
            None => overflow = true,
        }
        i += 1;
    }
    if i == start {
        return Err(NumErr::Invalid);
    }
    let rest = &s[i..];
    let mult: u64 = match rest {
        "" => 1,
        "b" => 512,
        "KB" => 1000,
        "K" | "k" | "KiB" => 1024,
        "MB" => 1000u64.pow(2),
        "M" | "MiB" => 1024u64.pow(2),
        "GB" => 1000u64.pow(3),
        "G" | "GiB" => 1024u64.pow(3),
        "TB" => 1000u64.pow(4),
        "T" | "TiB" => 1024u64.pow(4),
        "PB" => 1000u64.pow(5),
        "P" | "PiB" => 1024u64.pow(5),
        "EB" => 1000u64.pow(6),
        "E" | "EiB" => 1024u64.pow(6),
        _ => return Err(NumErr::Suffix),
    };
    if overflow {
        return Err(NumErr::Large);
    }
    v.checked_mul(mult).ok_or(NumErr::Large)
}

fn xstr_fatal(e: NumErr, opt: &str, arg: &str) -> ! {
    match e {
        NumErr::Invalid => fail(&format!("invalid {} argument '{}'", opt, arg)),
        NumErr::Suffix => fail(&format!("invalid suffix in {} argument '{}'", opt, arg)),
        NumErr::Large => fail(&format!("{} argument '{}' too large", opt, arg)),
    }
}

fn opt_num(s: &str, long: &str, short: char) -> u64 {
    let _ = long;
    parse_num(s).unwrap_or_else(|e| xstr_fatal(e, &format!("-{}", short), s))
}

/// Offset operand: [+]N[.][b], with 0x hex, leading 0 octal, trailing '.' decimal.
fn parse_offset(s0: &str) -> u64 {
    let s = s0.strip_prefix('+').unwrap_or(s0);
    let (body, times) = match s.strip_suffix('b') {
        Some(p) => (p, 512u64),
        None => (s, 1u64),
    };
    let (body, dec) = match body.strip_suffix('.') {
        Some(p) => (p, true),
        None => (body, false),
    };
    let b = body.as_bytes();
    let (base, start) = if !dec && b.len() >= 2 && b[0] == b'0' && (b[1] == b'x' || b[1] == b'X') {
        (16, 2)
    } else if !dec && !b.is_empty() && b[0] == b'0' {
        (8, 0)
    } else {
        (10, 0)
    };
    let digits = &body[start..];
    if digits.is_empty() || !digits.chars().all(|c| c.is_digit(base)) {
        fail(&format!("invalid offset '{}'", s0));
    }
    let v = u64::from_str_radix(digits, base).unwrap_or_else(|_| fail(&format!("invalid offset '{}'", s0)));
    v.checked_mul(times).unwrap_or_else(|| fail(&format!("invalid offset '{}'", s0)))
}

fn is_offset_like(s: &str) -> bool {
    s.starts_with('+')
}

struct Input {
    names: Vec<String>,
    next: usize,
    cur: Option<(Box<dyn Read>, String)>,
    err: bool,
}

impl Input {
    fn read(&mut self, buf: &mut [u8]) -> usize {
        loop {
            if self.cur.is_none() {
                if self.next >= self.names.len() {
                    return 0;
                }
                let name = self.names[self.next].clone();
                self.next += 1;
                if name == "-" {
                    self.cur = Some((Box::new(io::stdin()), name));
                } else {
                    match File::open(&name) {
                        Ok(f) => self.cur = Some((Box::new(f), name)),
                        Err(e) => {
                            eprintln!("{}: {}: {}", PROG, name, strerror(&e));
                            self.err = true;
                            continue;
                        }
                    }
                }
            }
            let (r, name) = self.cur.as_mut().unwrap();
            match r.read(buf) {
                Ok(0) => self.cur = None,
                Ok(n) => return n,
                Err(e) if e.kind() == io::ErrorKind::Interrupted => {}
                Err(e) => {
                    eprintln!("{}: {}: read error: {}", PROG, name, strerror(&e));
                    self.err = true;
                    self.cur = None;
                }
            }
        }
    }

    fn fill(&mut self, buf: &mut [u8]) -> usize {
        let mut n = 0;
        while n < buf.len() {
            let k = self.read(&mut buf[n..]);
            if k == 0 {
                break;
            }
            n += k;
        }
        n
    }
}

struct Out {
    w: BufWriter<io::Stdout>,
    radix: char,
    label: Option<u64>,
}

impl Out {
    fn addr(&self, off: u64) -> String {
        let s = match self.radix {
            'o' => format!("{:07o}", off),
            'd' => format!("{:07}", off),
            _ => format!("{:06x}", off),
        };
        match self.label {
            Some(l) => {
                let lab = l.wrapping_add(off);
                let ls = match self.radix {
                    'o' => format!("{:07o}", lab),
                    'd' => format!("{:07}", lab),
                    _ => format!("{:06x}", lab),
                };
                format!("{} ({})", s, ls)
            }
            None => s,
        }
    }

    fn print_block(&mut self, off: u64, specs: &[Spec], block: &[u8], width: usize, big: bool) {
        let addr = if self.radix == 'n' { String::new() } else { self.addr(off) };
        for (si, sp) in specs.iter().enumerate() {
            let mut line = if si == 0 {
                addr.clone()
            } else {
                " ".repeat(addr.len())
            };
            let size = sp.size;
            let units = (block.len() + size - 1) / size;
            for u in 0..units {
                let mut buf = vec![0u8; size];
                let st = u * size;
                let en = (st + size).min(block.len());
                buf[..en - st].copy_from_slice(&block[st..en]);
                if big {
                    buf.reverse();
                }
                line.push_str(&item_str(sp, &buf));
            }
            if sp.z {
                let zero = item_str(sp, &vec![0u8; size]);
                let missing = width / size - units;
                for _ in 0..missing {
                    line.push_str(&" ".repeat(zero.len()));
                }
                line.push_str("  >");
                line.push_str(&ascii_col(block));
                line.push('<');
            }
            line.push('\n');
            let _ = self.w.write_all(line.as_bytes());
        }
    }

    fn final_line(&mut self, off: u64) {
        if self.radix != 'n' {
            let s = format!("{}\n", self.addr(off));
            let _ = self.w.write_all(s.as_bytes());
        }
    }
}

fn gcd(a: usize, b: usize) -> usize {
    if b == 0 { a } else { gcd(b, a % b) }
}

fn parse_label(s: &str) -> u64 {
    parse_offset(s)
}

fn main() {
    let args: Vec<String> = std::env::args_os()
        .skip(1)
        .map(|a| a.to_string_lossy().into_owned())
        .collect();
    let (mut o, mut ops) = parse_args(&args);

    let mut label: Option<u64> = None;
    let mut skip_from_operand: Option<u64> = None;
    if o.traditional {
        if ops.len() > 3 {
            eprintln!("{}: extra operand '{}'", PROG, ops[3]);
            usage_fail();
        }
        if ops.len() == 3 {
            label = Some(parse_label(&ops[2]));
        }
        if ops.len() >= 2 {
            skip_from_operand = Some(parse_offset(&ops[1]));
        }
        ops.truncate(1);
    } else if let Some(last) = ops.last().cloned() {
        let first_digit = last.chars().next().map_or(false, |c| c.is_ascii_digit());
        if ops.len() >= 1 && (is_offset_like(&last) || (ops.len() == 2 && first_digit)) {
            skip_from_operand = Some(parse_offset(&last));
            ops.pop();
        }
    }
    let names = ops;

    if let Some(s) = o.strings.clone() {
        if !o.specs.is_empty() {
            fail("no type may be specified when dumping strings");
        }
        let min = opt_num(&s, "strings", 'S');
        let skip = match (&skip_from_operand, &o.skip) {
            (Some(v), _) => *v,
            (None, Some(s)) => opt_num(s, "skip-bytes", 'j'),
            _ => 0,
        };
        let mut inp = Input { names: if names.is_empty() { vec!["-".into()] } else { names }, next: 0, cur: None, err: false };
        let mut data = Vec::new();
        let mut chunk = vec![0u8; 65536];
        loop {
            let n = inp.read(&mut chunk);
            if n == 0 {
                break;
            }
            data.extend_from_slice(&chunk[..n]);
        }
        let mut data: &[u8] = &data;
        let skip_n = (skip as usize).min(data.len());
        data = &data[skip_n..];
        if let Some(s) = &o.nbytes {
            let n = opt_num(s, "read-bytes", 'N') as usize;
            if n < data.len() {
                data = &data[..n];
            }
        }
        let radix = o.radix.unwrap_or('o');
        let out = Out { w: BufWriter::new(io::stdout()), radix, label: None };
        let mut out = out;
        let mut i = 0;
        let len = data.len();
        while i < len {
            let mut j = i;
            while j < len && (32..=126).contains(&data[j]) {
                j += 1;
            }
            if j > i && j < len && data[j] == 0 && (j - i) as u64 >= min {
                let pre = if radix == 'n' { String::new() } else { format!("{} ", out.addr((skip_n + i) as u64)) };
                let s = String::from_utf8_lossy(&data[i..j]).into_owned();
                let _ = out.w.write_all(format!("{}{}\n", pre, s).as_bytes());
            }
            i = j + 1;
        }
        let _ = out.w.flush();
        std::process::exit(if inp.err { 1 } else { 0 });
    }

    if o.specs.is_empty() {
        o.specs = decode_format("oS").unwrap_or_else(|_| decode_format("o2").unwrap());
    }
    let lcm = o.specs.iter().fold(1, |acc, sp| acc / gcd(acc, sp.size) * sp.size);
    let mut width = 16usize;
    if let Some(w) = &o.width {
        let v = w.parse::<usize>().unwrap_or_else(|_| {
            let n = parse_num(w).unwrap_or_else(|_| fail(&format!("invalid line size '{}'", w)));
            n as usize
        });
        width = v;
        if v == 0 || v % lcm != 0 {
            eprintln!("{}: warning: invalid width {}; using {} instead", PROG, v, lcm);
            width = lcm;
        }
    } else if width % lcm != 0 {
        width = lcm;
    }
    let skip = match (&skip_from_operand, &o.skip) {
        (Some(v), _) => *v,
        (None, Some(s)) => opt_num(s, "skip-bytes", 'j'),
        _ => 0,
    };
    let mut remaining: Option<u64> = o.nbytes.as_ref().map(|s| opt_num(s, "read-bytes", 'N'));
    let radix = o.radix.unwrap_or('o');
    let mut inp = Input { names: if names.is_empty() { vec!["-".into()] } else { names }, next: 0, cur: None, err: false };

    // skip input
    let mut sk = skip;
    let mut tmp = vec![0u8; 65536];
    while sk > 0 {
        let want = sk.min(tmp.len() as u64) as usize;
        let n = inp.fill(&mut tmp[..want]);
        if n == 0 {
            break;
        }
        sk -= n as u64;
    }
    let consumed_skip = skip - sk;
    let mut off = skip;
    let _ = consumed_skip;

    let mut out = Out { w: BufWriter::new(io::stdout()), radix, label };


    let mut buf = vec![0u8; width];
    let mut prev: Option<Vec<u8>> = None;
    let mut star = false;
    let big = o.big_endian;
    loop {
        let want = match remaining {
            Some(r) => r.min(width as u64) as usize,
            None => width,
        };
        if want == 0 {
            break;
        }
        let n = inp.fill(&mut buf[..want]);
        if n == 0 {
            break;
        }
        if let Some(r) = remaining {
            remaining = Some(r - n as u64);
        }
        let block = buf[..n].to_vec();
        if n == width && !o.dup && prev.as_deref() == Some(&block[..]) {
            if !star {
                let _ = out.w.write_all(b"*\n");
                star = true;
            }
        } else {
            star = false;
            out.print_block(off, &o.specs, &block, width, big);
        }
        prev = if n == width { Some(block) } else { None };
        off += n as u64;
        if n < want {
            break;
        }
    }
    out.final_line(off);
    let _ = out.w.flush();
    if inp.err {
        std::process::exit(1);
    }
}
