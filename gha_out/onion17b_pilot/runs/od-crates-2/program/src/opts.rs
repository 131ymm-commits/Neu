use crate::fmt::Fmt;
use crate::Config;

const LONGS: [(&str, u8); 10] = [
    ("address-radix", 1),
    ("endian", 1),
    ("skip-bytes", 1),
    ("read-bytes", 1),
    ("strings", 2),
    ("format", 1),
    ("output-duplicates", 0),
    ("width", 2),
    ("traditional", 0),
    ("help", 0),
];

pub const TRY: &str = "Try 'od --help' for more information.";

fn fail_try(msg: &str) -> i32 {
    eprintln!("od: {}", msg);
    eprintln!("{}", TRY);
    1
}

fn fail_plain(msg: &str) -> i32 {
    eprintln!("od: {}", msg);
    1
}

fn fail_try_only() -> i32 {
    eprintln!("{}", TRY);
    1
}

fn quote(s: &str) -> String {
    format!("'{}'", s)
}

// xstrtoumax-like: base 0, optional suffixes. Err: 0 invalid, 1 bad suffix, 2 too large
pub fn parse_size(s: &str) -> Result<u64, u8> {
    let t = s.trim_start();
    let t = t.strip_prefix('+').unwrap_or(t);
    let (base, body) = if (t.starts_with("0x") || t.starts_with("0X"))
        && t[2..].starts_with(|c: char| c.is_ascii_hexdigit())
    {
        (16, &t[2..])
    } else if t.starts_with('0') {
        (8, t)
    } else {
        (10, t)
    };
    let digits = body.chars().take_while(|c| c.is_digit(base)).count();
    if digits == 0 {
        return Err(0);
    }
    let v = u64::from_str_radix(&body[..digits], base).map_err(|_| 2u8)?;
    let rest = &body[digits..];
    if rest.is_empty() {
        return Ok(v);
    }
    let mut cs = rest.chars();
    let c = cs.next().unwrap();
    let exp = match c {
        'b' => 9,
        'k' | 'K' => 10,
        'M' | 'm' => 20,
        'G' | 'g' => 30,
        'T' | 't' => 40,
        'P' | 'p' => 50,
        'E' | 'e' => 60,
        'Z' | 'z' => 70,
        'Y' | 'y' => 80,
        'R' | 'r' => 90,
        'Q' | 'q' => 100,
        _ => return Err(1),
    };
    let r2: String = cs.collect();
    let mult: u128 = match r2.as_str() {
        "" => 1u128 << exp,
        "B" if c != 'b' => 10u128.pow(exp / 10 * 3) ,
        "iB" => 1u128 << exp,
        _ => return Err(1),
    };
    let mult: u128 = if c == 'b' && r2.is_empty() { 512 } else { mult };
    let total = v as u128 * mult;
    if total > u64::MAX as u128 {
        return Err(2);
    }
    Ok(total as u64)
}

fn int_arg(name: &str, long: bool, arg: &str) -> Result<u64, i32> {
    let p = if long { "--" } else { "-" };
    match parse_size(arg) {
        Ok(v) => Ok(v),
        Err(k) => {
            let msg = match k {
                1 => format!("invalid suffix in {}{} argument '{}'", p, name, arg),
                2 => format!("{}{} argument '{}' too large", p, name, arg),
                _ => format!("invalid {}{} argument {}", p, name, quote(arg)),
            };
            eprintln!("od: {}", msg);
            Err(1)
        }
    }
}

// Operand offset: [+]N[.][b], 0x hex, leading 0 octal.
pub fn parse_offset(s: &str) -> Option<u64> {
    let mut t = s.strip_prefix('+').unwrap_or(s);
    let mut mult = 1u64;
    if let Some(r) = t.strip_suffix('b') {
        t = r;
        mult = 512;
    }
    let dec = if let Some(r) = t.strip_suffix('.') {
        t = r;
        true
    } else {
        false
    };
    let v = if dec {
        if t.is_empty() || !t.bytes().all(|b| b.is_ascii_digit()) { return None; }
        t.parse::<u64>().ok()?
    } else if let Some(h) = t.strip_prefix("0x").or_else(|| t.strip_prefix("0X")) {
        if h.is_empty() { return None; }
        u64::from_str_radix(h, 16).ok()?
    } else {
        if t.is_empty() { return None; }
        u64::from_str_radix(t, 8).ok()?
    };
    v.checked_mul(mult)
}

pub fn parse_type(s: &str) -> Result<Vec<Fmt>, i32> {
    let q = quote(s);
    let cs: Vec<char> = s.chars().collect();
    let mut out = Vec::new();
    let mut i = 0;
    while i < cs.len() {
        let kind = cs[i];
        i += 1;
        if !"acdfoux".contains(kind) {
            eprintln!("od: invalid character '{}' in type string {}", kind, q);
            return Err(1);
        }
        let mut size: usize = match kind {
            'f' => 8,
            'a' | 'c' => 1,
            _ => 4,
        };
        let mut bf16 = false;
        if kind == 'a' || kind == 'c' {
        } else if i < cs.len() && cs[i].is_ascii_digit() {
            let st = i;
            while i < cs.len() && cs[i].is_ascii_digit() {
                i += 1;
            }
            let t: String = cs[st..i].iter().collect();
            size = t.parse().unwrap_or(usize::MAX);
        } else if i < cs.len() {
            let sz = match (kind, cs[i]) {
                ('f', 'F') => Some(4),
                ('f', 'D') => Some(8),
                ('f', 'L') => Some(16),
                ('f', 'H') => Some(2),
                ('f', 'B') => {
                    bf16 = true;
                    Some(2)
                }
                (_, 'C') => Some(1),
                (_, 'S') => Some(2),
                (_, 'I') => Some(4),
                (_, 'L') => Some(8),
                _ => None,
            };
            if let Some(sz) = sz {
                size = sz;
                i += 1;
            }
        }
        if kind == 'f' {
            if !matches!(size, 2 | 4 | 8 | 16) {
                eprintln!(
                    "od: invalid type string {};\nthis system doesn't provide a {}-byte floating point type",
                    q, size
                );
                return Err(1);
            }
        } else if kind != 'a' && kind != 'c' && !matches!(size, 1 | 2 | 4 | 8) {
            eprintln!(
                "od: invalid type string {};\nthis system doesn't provide a {}-byte integral type",
                q, size
            );
            return Err(1);
        }
        let mut text = false;
        if i < cs.len() && cs[i] == 'z' {
            text = true;
            i += 1;
        }
        out.push(Fmt { kind, size, text, bf16 });
    }
    Ok(out)
}

fn lcm(a: usize, b: usize) -> usize {
    fn gcd(a: usize, b: usize) -> usize {
        if b == 0 { a } else { gcd(b, a % b) }
    }
    a / gcd(a, b) * b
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
An OFFSET operand means -j OFFSET.  LABEL is the pseudo-address
at first byte printed, incremented when dump is progressing.
For OFFSET and LABEL, a 0x or 0X prefix indicates hexadecimal;
suffixes may be . for decimal, or b for multiply by 512;
otherwise, octal.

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
  -w[BYTES], --width[=BYTES]  output BYTES bytes per output line;
                                32 is implied when BYTES is not specified
      --traditional           accept arguments in third form above
      --help                  display this help and exit
      --version               output version information and exit

Traditional format specifications may be intermixed; they accumulate:
  -a   same as -t a,  select named characters, ignoring high-order bit
  -b   same as -t o1, select octal bytes
  -c   same as -t c,  select printable characters or backslash escapes
  -d   same as -t u2, select unsigned decimal 2-byte units
  -f   same as -t fF, select floats
  -i   same as -t dI, select decimal ints
  -l   same as -t dL, select decimal longs
  -o   same as -t o2, select octal 2-byte units
  -s   same as -t d2, select decimal 2-byte units
  -x   same as -t x2, select hexadecimal 2-byte units

TYPE is made up of one or more of these specifications:
  a          named character, ignoring high-order bit
  c          printable character or backslash escape
  d[SIZE]    signed decimal, SIZE bytes per integer
  f[SIZE]    floating point, SIZE bytes per floating point
  o[SIZE]    octal, SIZE bytes per integer
  u[SIZE]    unsigned decimal, SIZE bytes per integer
  x[SIZE]    hexadecimal, SIZE bytes per integer

Adding a z suffix to any type displays printable characters at the end of
each output line.
";

fn shorthand(c: char) -> Option<&'static str> {
    Some(match c {
        'a' => "a", 'b' => "o1", 'c' => "c", 'd' => "u2", 'f' => "fF", 'i' => "dI",
        'l' => "dL", 'o' => "o2", 's' => "d2", 'x' => "x2",
        _ => return None,
    })
}

pub fn parse(args: &[String]) -> Result<Config, i32> {
    let mut radix = 'o';
    let mut be = false;
    let mut skip: u64 = 0;
    let mut limit: Option<u64> = None;
    let mut strings: Option<u64> = None;
    let mut fmts: Vec<Fmt> = Vec::new();
    let mut any_type = false;
    let mut width: Option<u64> = None;
    let mut dups = false;
    let mut traditional = false;
    let mut ops: Vec<String> = Vec::new();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut only_ops = false;
    let mut i = 0;

    // Apply one option; `val` is its argument if any.
    macro_rules! apply {
        ($name:expr, $long:expr, $val:expr) => {{
            let name: &str = $name;
            let long: bool = $long;
            match name {
                "A" | "address-radix" => {
                    let v: String = $val.unwrap_or_default();
                    let ch = v.chars().next().unwrap_or('\0');
                    if v.chars().count() == 1 && "doxn".contains(ch) {
                        radix = ch;
                    } else {
                        return Err(fail_plain(&format!(
                            "invalid output address radix '{}'; it must be one character from [doxn]",
                            v.chars().next().unwrap_or(' ')
                        )));
                    }
                }
                "endian" => {
                    let v: String = $val.unwrap_or_default();
                    if !v.is_empty() && "big".starts_with(&v) {
                        be = true;
                    } else if !v.is_empty() && "little".starts_with(&v) {
                        be = false;
                    } else {
                        eprintln!(
                            "od: invalid argument {} for '--endian'\nValid arguments are:\n  - 'big'\n  - 'little'",
                            quote(&v)
                        );
                        return Err(fail_try_only());
                    }
                }
                "j" | "skip-bytes" => {
                    skip = int_arg(if long { "skip-bytes" } else { "j" }, long, &$val.unwrap_or_default())?;
                }
                "N" | "read-bytes" => {
                    limit = Some(int_arg(if long { "read-bytes" } else { "N" }, long, &$val.unwrap_or_default())?);
                }
                "S" | "strings" => {
                    strings = Some(match $val {
                        Some(s) => int_arg(if long { "strings" } else { "S" }, long, &s)?,
                        None => 3,
                    });
                }
                "t" | "format" => {
                    fmts.extend(parse_type(&$val.unwrap_or_default())?);
                    any_type = true;
                }
                "v" | "output-duplicates" => dups = true,
                "w" | "width" => {
                    width = Some(match $val {
                        Some(s) => int_arg(if long { "width" } else { "w" }, long, &s)?,
                        None => 32,
                    });
                }
                "traditional" => traditional = true,
                "help" => {
                    print!("{}", HELP);
                    std::process::exit(0);
                }
                "version" => {
                    println!("od (GNU coreutils) 9.7");
                    std::process::exit(0);
                }
                _ => {
                    let c = name.chars().next().unwrap();
                    if let Some(spec) = shorthand(c) {
                        fmts.extend(parse_type(spec)?);
                        any_type = true;
                    }
                }
            }
        }};
    }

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
        if let Some(body) = a.strip_prefix("--") {
            let (name, val) = match body.split_once('=') {
                Some((n, v)) => (n.to_string(), Some(v.to_string())),
                None => (body.to_string(), None),
            };
            let cands: Vec<&(&str, u8)> = match LONGS.iter().find(|(n, _)| *n == name) {
                Some(e) => vec![e],
                None => LONGS.iter().filter(|(n, _)| n.starts_with(name.as_str())).collect(),
            };
            if cands.is_empty() {
                return Err(fail_try(&format!("unrecognized option '--{}'", body)));
            }
            if cands.len() > 1 {
                return Err(fail_try(&format!("option '--{}' is ambiguous", name)));
            }
            let (full, kind) = *cands[0];
            let mut v = val;
            match kind {
                0 => {
                    if v.is_some() {
                        return Err(fail_try(&format!("option '--{}' doesn't allow an argument", full)));
                    }
                }
                1 => {
                    if v.is_none() {
                        if i < args.len() {
                            v = Some(args[i].clone());
                            i += 1;
                        } else {
                            return Err(fail_try(&format!("option '--{}' requires an argument", full)));
                        }
                    }
                }
                _ => {}
            }
            apply!(full, true, v);
            continue;
        }
        // short option cluster
        let cs: Vec<char> = a[1..].chars().collect();
        let mut k = 0;
        while k < cs.len() {
            let c = cs[k];
            k += 1;
            let arg_kind = match c {
                'A' | 'j' | 'N' | 't' => 1,
                'S' | 'w' => 2,
                'a' | 'b' | 'c' | 'd' | 'f' | 'i' | 'l' | 'o' | 's' | 'x' | 'v' => 0,
                _ => return Err(fail_try(&format!("invalid option -- '{}'", c))),
            };
            let mut v: Option<String> = None;
            if arg_kind == 1 {
                if k < cs.len() {
                    v = Some(cs[k..].iter().collect());
                } else if i < args.len() {
                    v = Some(args[i].clone());
                    i += 1;
                } else {
                    return Err(fail_try(&format!("option requires an argument -- '{}'", c)));
                }
                k = cs.len();
            } else if arg_kind == 2 && k < cs.len() {
                v = Some(cs[k..].iter().collect());
                k = cs.len();
            }
            let name = c.to_string();
            apply!(name.as_str(), false, v);
        }
    }

    // Operands: files and offsets.
    let mut files = ops.clone();
    let mut label = None;
    if traditional {
        if files.len() > 3 {
            return Err(fail_try(&format!("extra operand '{}'", files[3])));
        }
        let rest = if files.len() > 1 { files.split_off(1) } else { Vec::new() };
        if let Some(o) = rest.first() {
            match parse_offset(o) {
                Some(v) => skip = v,
                None => return Err(fail_plain("invalid number of bytes to skip")),
            }
        }
        if let Some(l) = rest.get(1) {
            match parse_offset(l) {
                Some(v) => label = Some(v),
                None => return Err(fail_plain(&format!("invalid label {}", quote(l)))),
            }
        }
    } else if let Some(last) = files.last().cloned() {
        let is_off = last.starts_with('+')
            || (files.len() == 2 && last.starts_with(|c: char| c.is_ascii_digit()));
        if is_off {
            files.pop();
            match parse_offset(&last) {
                Some(v) => skip = v,
                None => return Err(fail_plain("invalid number of bytes to skip")),
            }
        }
    }
    if fmts.is_empty() {
        fmts = parse_type("o2")?;
    }
    if strings.is_some() && any_type {
        return Err(fail_plain("no type may be specified when dumping strings"));
    }
    let l = fmts.iter().fold(1, |acc, f| lcm(acc, f.size));
    let width_v = match width {
        None => 16usize,
        Some(w) => {
            if w == 0 || w % l as u64 != 0 {
                eprintln!("od: warning: invalid width {}; using {} instead", w, l);
                l
            } else {
                w as usize
            }
        }
    };
    if skip.checked_add(limit.unwrap_or(0)).is_none() {
        return Err(fail_plain("skip-bytes + read-bytes is too large"));
    }
    Ok(Config {
        radix,
        be,
        skip,
        limit,
        strings,
        fmts,
        width: width_v,
        dups,
        traditional_label: label,
        files,
    })
}
