mod dec;
use dec::{Dec, Method};
use std::io::{Read, Write};

#[derive(Clone, Copy, PartialEq)]
enum Unit { None, Si, Iec, IecI, Auto }
#[derive(Clone, Copy, PartialEq)]
enum Mode { Abort, Fail, Warn, Ignore }

struct Fmt { prefix: String, suffix: String, prec: Option<u32>, width: usize, zero: bool, left: bool, grp: bool }

struct Cfg {
    from: Unit, to: Unit, from_unit: u64, to_unit: u64, method: Method,
    delim: Option<String>, fields: Vec<(usize, usize)>, format: Option<Fmt>,
    grouping: bool, padding: Option<i64>, header: usize, mode: Mode, suffix: String, zero: bool,
}

fn die_try(msg: &str) -> ! { eprintln!("numfmt: {}\nTry 'numfmt --help' for more information.", msg); std::process::exit(1) }
fn die(msg: &str) -> ! { eprintln!("numfmt: {}", msg); std::process::exit(1) }
fn fatal(out: &[u8], msg: &str) -> ! {
    let so = std::io::stdout();
    let mut l = so.lock();
    let _ = l.write_all(out);
    let _ = l.flush();
    eprintln!("numfmt: {}", msg);
    std::process::exit(2)
}

const LONGS: &[(&str, u8)] = &[
    ("debug", 0), ("delimiter", 1), ("field", 1), ("format", 1), ("from", 1), ("from-unit", 1),
    ("grouping", 0), ("header", 2), ("invalid", 1), ("padding", 1), ("round", 1), ("suffix", 1),
    ("to", 1), ("to-unit", 1), ("zero-terminated", 0), ("help", 0), ("version", 0),
];

fn parse_unit_word(s: &str) -> Option<Unit> {
    match s { "none" => Some(Unit::None), "si" => Some(Unit::Si), "iec" => Some(Unit::Iec), "iec-i" => Some(Unit::IecI), _ => None }
}

fn field_num(x: &str) -> usize {
    if x.is_empty() { return 0; }
    if !x.bytes().all(|c| c.is_ascii_digit()) { die_try(&format!("invalid field value ‘{}’", x)); }
    x.parse::<usize>().unwrap_or(usize::MAX)
}

fn parse_fields(s: &str) -> Vec<(usize, usize)> {
    let mut out = Vec::new();
    for part in s.split(',') {
        let (lo, hi) = match part.find('-') {
            None => { let n = field_num(part); (n, n) }
            Some(p) => {
                let rest = &part[p + 1..];
                if rest.contains('-') { die_try("invalid field range"); }
                let a = &part[..p];
                let lo = if a.is_empty() { 1 } else { field_num(a) };
                let hi = if rest.is_empty() { usize::MAX } else { field_num(rest) };
                (lo, hi)
            }
        };
        if lo == 0 { die_try("fields are numbered from 1"); }
        if hi < lo { die_try("invalid decreasing range"); }
        out.push((lo, hi));
    }
    out
}

fn parse_unit_size(s: &str) -> Option<u64> {
    let b = s.as_bytes();
    let mut i = 0;
    while i < b.len() && b[i].is_ascii_digit() { i += 1; }
    let num: Option<u64> = if i == 0 { None } else { s[..i].parse().ok() };
    let rest = &s[i..];
    let mut mult: u64 = 1;
    if !rest.is_empty() {
        let (suf, tail) = rest.split_at(1);
        let idx = match suf { "K" | "k" => 1, "M" => 2, "G" => 3, "T" => 4, "P" => 5, "E" => 6, "Z" => 7, "Y" => 8, "R" => 9, "Q" => 10, _ => return None };
        let base: u64 = if tail == "i" { 1024 } else if tail.is_empty() { 1000 } else { return None };
        mult = base.checked_pow(idx)?;
    }
    let n = num.unwrap_or(1);
    if n == 0 { return None; }
    n.checked_mul(mult)
}

fn parse_format(s: &str) -> Fmt {
    let cnt = s.matches('%').count();
    if cnt == 0 { die(&format!("format ‘{}’ has no % directive", s)); }
    if cnt > 1 { die(&format!("format ‘{}’ has too many % directives", s)); }
    if s.ends_with('%') { die(&format!("format ‘{}’ ends in %", s)); }
    let p = s.find('%').unwrap();
    let prefix = s[..p].to_string();
    let rest = &s[p + 1..];
    let bad = || -> ! { die(&format!("invalid format ‘{}’, directive must be %[0]['][-][N][.][N]f", s)) };
    let b = rest.as_bytes();
    let mut i = 0;
    let mut zero = false; let mut grp = false; let mut left = false;
    if i < b.len() && b[i] == b'0' { zero = true; i += 1; }
    if i < b.len() && b[i] == b'\'' { grp = true; i += 1; }
    if i < b.len() && b[i] == b'-' { left = true; i += 1; }
    let ws = i;
    while i < b.len() && b[i].is_ascii_digit() { i += 1; }
    let width: usize = if i > ws { rest[ws..i].parse().unwrap_or(0) } else { 0 };
    let mut prec = None;
    if i < b.len() && b[i] == b'.' {
        i += 1;
        let ps = i;
        while i < b.len() && b[i].is_ascii_digit() { i += 1; }
        prec = Some(if i > ps { rest[ps..i].parse().unwrap_or(0) } else { 0 });
    }
    if i >= b.len() || b[i] != b'f' { bad(); }
    i += 1;
    let suffix = rest[i..].to_string();
    Fmt { prefix, suffix, prec, width, zero, left, grp }
}

fn locale_sep() -> &'static str {
    let mut loc = String::new();
    for k in ["LC_ALL", "LC_NUMERIC", "LANG"] {
        if let Ok(v) = std::env::var(k) { if !v.is_empty() { loc = v; break; } }
    }
    let l = loc.as_str();
    if l.starts_with("en") || l.starts_with("ja") || l.starts_with("zh") { "," }
    else if l.starts_with("de") || l.starts_with("pt") { "." }
    else if l.starts_with("fr") { "\u{202f}" }
    else if l.starts_with("ru") { "\u{a0}" }
    else { "" }
}

fn group(int: &str) -> String {
    let sep = locale_sep();
    if sep.is_empty() || int.len() <= 3 { return int.to_string(); }
    let b = int.as_bytes();
    let mut out = String::new();
    for (i, &c) in b.iter().enumerate() {
        if i > 0 && (b.len() - i) % 3 == 0 { out.push_str(sep); }
        out.push(c as char);
    }
    out
}

fn parse_args(args: Vec<String>) -> (Cfg, Vec<String>, bool) {
    let mut c = Cfg {
        from: Unit::None, to: Unit::None, from_unit: 1, to_unit: 1, method: Method::FromZero,
        delim: None, fields: vec![(1, 1)], format: None, grouping: false, padding: None,
        header: 0, mode: Mode::Abort, suffix: String::new(), zero: false,
    };
    let mut fields_set = false;
    let mut pos = Vec::new();
    let mut i = 0;
    let mut only_pos = false;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if only_pos || a == "-" || !a.starts_with('-') { pos.push(a); continue; }
        if a == "--" { only_pos = true; continue; }
        let mut pending: Option<(&str, Option<String>)> = None;
        if let Some(rest) = a.strip_prefix("--") {
            let (n, v) = match rest.find('=') {
                Some(p) => (&rest[..p], Some(rest[p + 1..].to_string())),
                None => (rest, None),
            };
            let cands: Vec<&(&str, u8)> = LONGS.iter().filter(|(l, _)| l.starts_with(n)).collect();
            let chosen: (&str, u8) = if let Some(e) = LONGS.iter().find(|(l, _)| *l == n) { *e }
                else if cands.len() == 1 { *cands[0] }
                else if cands.is_empty() { die_try(&format!("unrecognized option '{}'", a)) }
                else { die_try(&format!("option '{}' is ambiguous", a)) };
            let name = chosen.0;
            let val = match chosen.1 {
                0 => { if v.is_some() { die_try(&format!("option '--{}' doesn't allow an argument", name)); } None }
                1 => match v {
                    Some(x) => Some(x),
                    None => {
                        if i >= args.len() { die_try(&format!("option '--{}' requires an argument", name)); }
                        i += 1; Some(args[i - 1].clone())
                    }
                },
                _ => v,
            };
            pending = Some((name, val));
        } else {
            let chars: Vec<char> = a[1..].chars().collect();
            let mut j = 0;
            while j < chars.len() {
                let ch = chars[j];
                j += 1;
                match ch {
                    'z' => c.zero = true,
                    'd' => {
                        let v = if j < chars.len() { chars[j..].iter().collect::<String>() } else {
                            if i >= args.len() { die_try("option requires an argument -- 'd'"); }
                            i += 1; args[i - 1].clone()
                        };
                        pending = Some(("delimiter", Some(v)));
                        break;
                    }
                    _ => die_try(&format!("invalid option -- '{}'", ch)),
                }
            }
        }
        let (name, val) = match pending { Some(p) => p, None => continue };
        let v = val.unwrap_or_default();
        match name {
            "zero-terminated" => c.zero = true,
            "grouping" => c.grouping = true,
            "delimiter" => {
                if v.chars().count() != 1 { die("the delimiter must be a single character"); }
                c.delim = Some(v);
            }
            "field" => {
                if fields_set { die("multiple field specifications"); }
                fields_set = true;
                c.fields = parse_fields(&v);
            }
            "format" => c.format = Some(parse_format(&v)),
            "from" | "to" => {
                let u = match parse_unit_word(&v) {
                    Some(u) => u,
                    None if name == "from" && v == "auto" => Unit::Auto,
                    None => die_try(&format!("invalid argument ‘{}’ for ‘--{}’", v, name)),
                };
                if name == "from" { c.from = u } else { c.to = u }
            }
            "from-unit" => c.from_unit = parse_unit_size(&v).unwrap_or_else(|| die(&format!("invalid unit size: ‘{}’", v))),
            "to-unit" => c.to_unit = parse_unit_size(&v).unwrap_or_else(|| die(&format!("invalid unit size: ‘{}’", v))),
            "padding" => match v.parse::<i64>() {
                Ok(n) if n != 0 => c.padding = Some(n),
                _ => die(&format!("invalid padding value ‘{}’", v)),
            },
            "header" => {
                c.header = if v.is_empty() { 1 } else {
                    match v.parse::<i64>() { Ok(n) if n > 0 => n as usize, _ => die(&format!("invalid header value ‘{}’", v)) }
                };
            }
            "invalid" => c.mode = match v.as_str() {
                "abort" => Mode::Abort, "fail" => Mode::Fail, "warn" => Mode::Warn, "ignore" => Mode::Ignore,
                _ => die_try(&format!("invalid argument ‘{}’ for ‘--invalid’", v)),
            },
            "round" => c.method = match v.as_str() {
                "up" => Method::Up, "down" => Method::Down, "from-zero" => Method::FromZero,
                "towards-zero" => Method::TowardsZero, "nearest" => Method::Nearest,
                _ => die_try(&format!("invalid argument ‘{}’ for ‘--round’", v)),
            },
            "suffix" => c.suffix = v,
            _ => {}
        }
    }
    let explicit_grouping = c.grouping;
    (c, pos, explicit_grouping)
}

const SI_CH: [&str; 11] = ["", "k", "M", "G", "T", "P", "E", "Z", "Y", "R", "Q"];
const IEC_CH: [&str; 11] = ["", "K", "M", "G", "T", "P", "E", "Z", "Y", "R", "Q"];

fn int_lt(r: &Dec, n: u128) -> bool { r.int_part().parse::<u128>().unwrap_or(u128::MAX) < n }

fn humanize(v0: &Dec, method: Method, base: u64) -> Option<(Dec, usize, u32)> {
    let mut cur = v0.clone();
    let mut k = 0usize;
    loop {
        if k == 0 {
            let m = if method == Method::FromZero { Method::Nearest } else { method };
            let r0 = cur.round(0, m);
            if int_lt(&r0, base as u128) { return Some((r0, 0, 0)); }
            cur = r0;
        } else {
            let r1 = cur.round(1, method);
            if int_lt(&r1, 10) { return Some((r1, k, 1)); }
            let r0 = cur.round(0, method);
            if int_lt(&r0, base as u128) { return Some((r0, k, 0)); }
            cur = r0;
        }
        if k == 10 { return None; }
        cur.div_u64(base);
        k += 1;
    }
}

fn fmt_exp(v: &Dec) -> String {
    let s: String = String::from_utf8(v.d.clone()).unwrap();
    let t = s.trim_start_matches('0');
    if t.is_empty() { return "0".to_string(); }
    let exp = t.len() as i64 - 1 - v.scale as i64;
    let rest = t[1..].trim_end_matches('0');
    let rest: String = rest.chars().take(5).collect();
    let m = if rest.is_empty() { t[..1].to_string() } else { format!("{}.{}", &t[..1], rest) };
    format!("{}{}e+{:02}", if v.neg { "-" } else { "" }, m, exp)
}

fn pad(s: &str, w: usize, left: bool) -> String {
    let n = s.chars().count();
    if n >= w { return s.to_string(); }
    let sp = " ".repeat(w - n);
    if left { format!("{}{}", s, sp) } else { format!("{}{}", sp, s) }
}

/// Returns (text, already_formatted_width)
fn convert(tok: &str, c: &Cfg) -> Result<(String, bool), String> {
    let orig = tok;
    let mut s = tok;
    if !c.suffix.is_empty() {
        match s.strip_suffix(c.suffix.as_str()) {
            Some(p) => s = p,
            None => return Err(format!("invalid suffix in input: ‘{}’", orig)),
        }
    }
    let b = s.as_bytes();
    let mut i = 0;
    let neg = b.first() == Some(&b'-');
    if neg { i = 1; }
    let is = i;
    while i < b.len() && b[i].is_ascii_digit() { i += 1; }
    let int = &s[is..i];
    let mut frac = "";
    let mut dot = false;
    if i < b.len() && b[i] == b'.' {
        dot = true;
        i += 1;
        let fs = i;
        while i < b.len() && b[i].is_ascii_digit() { i += 1; }
        frac = &s[fs..i];
    }
    if int.is_empty() && frac.is_empty() {
        if s[is..].starts_with('.') { return Err(format!("invalid suffix in input: ‘{}’", orig)); }
        return Err(format!("invalid number: ‘{}’", orig));
    }
    if dot && frac.is_empty() { return Err(format!("invalid number: ‘{}’", orig)); }
    let rest = &s[i..];
    let mut exp = 0u32;
    let mut base: u64 = 1000;
    if !rest.is_empty() {
        let idx = match rest.as_bytes()[0] {
            b'k' | b'K' => 1, b'M' => 2, b'G' => 3, b'T' => 4, b'P' => 5, b'E' => 6, b'Z' => 7, b'Y' => 8, b'R' => 9, b'Q' => 10, _ => 0,
        };
        if c.from == Unit::None {
            if idx > 0 { return Err(format!("rejecting suffix in input: ‘{}’ (consider using --from)", orig)); }
            return Err(format!("invalid suffix in input: ‘{}’", orig));
        }
        if idx == 0 { return Err(format!("invalid suffix in input: ‘{}’", orig)); }
        let after = &rest[1..];
        let (iec, tail) = match c.from {
            Unit::Iec => (true, after.strip_prefix('i').unwrap_or(after)),
            Unit::Auto => match after.strip_prefix('i') { Some(t) => (true, t), None => (false, after) },
            Unit::IecI => match after.strip_prefix('i') {
                Some(t) => (true, t),
                None => return Err(format!("missing 'i' suffix in input: ‘{}’ (e.g Ki/Mi/Gi)", orig)),
            },
            _ => (false, after),
        };
        if !tail.is_empty() { return Err(format!("invalid suffix in input ‘{}’: ‘{}’", orig, tail)); }
        base = if iec { 1024 } else { 1000 };
        exp = idx;
    }
    let ti = int.trim_start_matches('0');
    if ti.len() + frac.len() >= 34 { return Err(format!("value too large to be converted: ‘{}’", orig)); }
    let mut v = Dec::from_parts(neg, if int.is_empty() { "0" } else { int }, frac);
    if c.from_unit > 1 { v = v.mul(&Dec::from_parts(false, &c.from_unit.to_string(), "")); }
    for _ in 0..exp { v.mul_small(base as u32); }
    if c.to_unit > 1 { v.div_u64(c.to_unit); }
    let in_frac = frac.len() as u32;
    if let Some(f) = &c.format {
        let prec = f.prec.unwrap_or(in_frac);
        let r = v.round(prec, c.method);
        let mut num = if r.neg { "-".to_string() } else { String::new() };
        let ip = r.int_part();
        num.push_str(&if f.grp { group(&ip) } else { ip });
        if prec > 0 { num.push('.'); num.push_str(&r.frac_part()); }
        let num = if f.width > num.len() {
            let fill = f.width - num.len();
            if f.left { format!("{}{}", num, " ".repeat(fill)) }
            else if f.zero { let (sg, body) = if num.starts_with('-') { ("-", &num[1..]) } else { ("", &num[..]) }; format!("{}{}{}", sg, "0".repeat(fill), body) }
            else { format!("{}{}", " ".repeat(fill), num) }
        } else { num };
        return Ok((format!("{}{}{}{}", f.prefix, num, f.suffix, c.suffix), true));
    }
    if c.to == Unit::None {
        let r = v.round(in_frac, c.method);
        let mut num = if r.neg { "-".to_string() } else { String::new() };
        let ip = r.int_part();
        num.push_str(&if c.grouping { group(&ip) } else { ip });
        if in_frac > 0 { num.push('.'); num.push_str(&r.frac_part()); }
        return Ok((format!("{}{}", num, c.suffix), false));
    }
    let tb: u64 = if c.to == Unit::Iec || c.to == Unit::IecI { 1024 } else { 1000 };
    let (r, k, dec) = match humanize(&v, c.method, tb) {
        Some(x) => x,
        None => return Err(format!("value too large to be printed: '{}' (cannot handle values > 999Q)", fmt_exp(&v))),
    };
    let mut num = if r.neg { "-".to_string() } else { String::new() };
    num.push_str(&r.int_part());
    if dec > 0 { num.push('.'); num.push_str(&r.frac_part()); }
    let unit = match c.to {
        Unit::Si => SI_CH[k].to_string(),
        Unit::IecI => if k == 0 { String::new() } else { format!("{}i", IEC_CH[k]) },
        _ => IEC_CH[k].to_string(),
    };
    Ok((format!("{}{}{}", num, unit, c.suffix), false))
}

fn selected(c: &Cfg, n: usize) -> bool { c.fields.iter().any(|&(lo, hi)| n >= lo && n <= hi) }

fn do_line(line: &str, c: &Cfg, out: &mut Vec<u8>, status: &mut i32, term: u8) {
    let mut fields: Vec<(String, String)> = Vec::new();
    match &c.delim {
        None => {
            let mut rest = line;
            loop {
                let t = rest.trim_start();
                let pre = &rest[..rest.len() - t.len()];
                if t.is_empty() { if !pre.is_empty() { fields.push((pre.to_string(), String::new())); } break; }
                let end = t.find(char::is_whitespace).unwrap_or(t.len());
                fields.push((pre.to_string(), t[..end].to_string()));
                rest = &t[end..];
            }
        }
        Some(d) => {
            for f in line.split(d.as_str()) { fields.push((String::new(), f.to_string())); }
        }
    }
    for (idx, (pre, tok)) in fields.iter().enumerate() {
        if idx > 0 { if let Some(d) = &c.delim { out.extend_from_slice(d.as_bytes()); } }
        out.extend_from_slice(pre.as_bytes());
        let n = idx + 1;
        if !selected(c, n) || (tok.is_empty() && c.delim.is_none()) {
            out.extend_from_slice(tok.as_bytes());
            continue;
        }
        match convert(tok, c) {
            Ok((s, done)) => {
                let s = if done { s } else if let Some(p) = c.padding {
                    pad(&s, p.unsigned_abs() as usize, p < 0)
                } else if c.delim.is_none() {
                    pad(&s, tok.chars().count(), false)
                } else { s };
                out.extend_from_slice(s.as_bytes());
            }
            Err(msg) => match c.mode {
                Mode::Abort => fatal(out, &msg),
                Mode::Fail => { eprintln!("numfmt: {}", msg); *status = 2; out.extend_from_slice(tok.as_bytes()); }
                Mode::Warn => { eprintln!("numfmt: {}", msg); out.extend_from_slice(tok.as_bytes()); }
                Mode::Ignore => out.extend_from_slice(tok.as_bytes()),
            },
        }
    }
    out.push(term);
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (c, pos, explicit_grouping) = parse_args(args);
    if let Some(f) = &c.format {
        if explicit_grouping { die("--grouping cannot be combined with --format"); }
        let _ = f;
    }
    if explicit_grouping && c.to != Unit::None { die("--grouping cannot be combined with --to"); }
    if let Some(f) = &c.format { if f.grp && c.to != Unit::None { die("grouping cannot be combined with --to"); } }
    let term = if c.zero { 0u8 } else { b'\n' };
    let mut out: Vec<u8> = Vec::new();
    let mut status = 0;
    if pos.is_empty() {
        let mut buf = Vec::new();
        let _ = std::io::stdin().read_to_end(&mut buf);
        let text = String::from_utf8_lossy(&buf).into_owned();
        let mut lines: Vec<&str> = text.split(term as char).collect();
        if let Some(last) = lines.last() { if last.is_empty() { lines.pop(); } }
        for (i, l) in lines.iter().enumerate() {
            if i < c.header { out.extend_from_slice(l.as_bytes()); out.push(term); continue; }
            do_line(l, &c, &mut out, &mut status, term);
        }
    } else {
        for p in &pos { do_line(p, &c, &mut out, &mut status, term); }
    }
    let so = std::io::stdout();
    let mut l = so.lock();
    let _ = l.write_all(&out);
    let _ = l.flush();
    std::process::exit(status);
}
