use std::io::{self, Read, Write};

const UNITS: &[u8] = b"KMGTPEZYRQ";

#[derive(Clone, Copy, PartialEq)]
enum Sc { No, Auto, Si, Iec, IecI }
#[derive(Clone, Copy, PartialEq)]
enum Rd { Up, Down, FromZero, TowardsZero, Nearest }
#[derive(Clone, Copy, PartialEq)]
enum Inv { Abort, Fail, Warn, Ignore }

#[derive(Clone)]
struct Fmt { pre: String, post: String, zero: bool, left: bool, group: bool, width: usize, prec: Option<usize> }

struct Cfg {
    from: Sc,
    from_unit: f64,
    to: Sc,
    to_unit: f64,
    to_unit_set: bool,
    padding: Option<i64>,
    header: usize,
    round: Option<Rd>,
    suffix: String,
    fmt: Option<Fmt>,
    fields: Option<Vec<(usize, usize)>>,
    delim: Option<u8>,
    grouping: bool,
    inv: Inv,
    zero: bool,
    sep: String,
    ascii: bool,
}

fn die(msg: &str, try_: bool) -> ! {
    eprintln!("numfmt: {}", msg);
    if try_ {
        eprintln!("Try 'numfmt --help' for more information.");
    }
    std::process::exit(1);
}

fn q(c: &Cfg, s: &str) -> String {
    if c.ascii { format!("'{}'", s) } else { format!("\u{2018}{}\u{2019}", s) }
}

fn blank(b: u8) -> bool {
    matches!(b, b' ' | b'\t' | b'\n' | 0x0b | 0x0c | b'\r')
}

fn unit_idx(b: u8) -> Option<usize> {
    if b == b'k' {
        return Some(1);
    }
    UNITS.iter().position(|&u| u == b).map(|p| p + 1)
}

fn env_nonempty(n: &str) -> Option<String> {
    match std::env::var(n) {
        Ok(v) if !v.is_empty() => Some(v),
        _ => None,
    }
}

fn parse_unit(s: &str) -> Option<f64> {
    let b = s.as_bytes();
    let mut i = 0;
    while i < b.len() && b[i].is_ascii_digit() {
        i += 1;
    }
    let num: f64 = if i == 0 { 1.0 } else { s[..i].parse().ok()? };
    let rest = &b[i..];
    let v = if rest.is_empty() {
        if i == 0 {
            return None;
        }
        num
    } else {
        let idx = unit_idx(rest[0])?;
        let mut r = &rest[1..];
        let mut base: f64 = 1000.0;
        if r.first() == Some(&b'i') {
            base = 1024.0;
            r = &r[1..];
        }
        if !r.is_empty() {
            return None;
        }
        num * base.powi(idx as i32)
    };
    if v > 0.0 { Some(v) } else { None }
}

fn parse_fields(s: &str) -> Result<Vec<(usize, usize)>, (String, bool)> {
    if s == "-" {
        return Ok(vec![(1, usize::MAX)]);
    }
    if s.is_empty() {
        return Err(("invalid field range".into(), true));
    }
    let mut out = Vec::new();
    let s2 = s.replace(' ', ",");
    let s = s2.as_str();
    for part in s.split(',') {
        let bad = || (format!("invalid field value \u{2018}{}\u{2019}", s), true);
        let num = |t: &str| -> Result<usize, (String, bool)> {
            if t.is_empty() {
                return Ok(0);
            }
            if !t.bytes().all(|b| b.is_ascii_digit()) {
                return Err((format!("invalid field value \u{2018}{}\u{2019}", t), true));
            }
            Ok(t.parse::<usize>().unwrap_or(usize::MAX))
        };
        let (lo, hi) = match part.find('-') {
            None => {
                let n = num(part)?;
                (n, n)
            }
            Some(p) => {
                let a = num(&part[..p])?;
                let bpart = &part[p + 1..];
                if bpart.contains('-') {
                    return Err(("invalid field range".into(), true));
                }
                if part[..p].is_empty() && bpart.is_empty() {
                    (1, usize::MAX)
                } else {
                if part[..p].is_empty() && bpart == "0" {
                    return Err(("invalid decreasing range".into(), true));
                }
                if part[..p].is_empty() {
                    (1, num(bpart)?)
                } else if bpart.is_empty() {
                    (a, usize::MAX)
                } else {
                    let b2 = num(bpart)?;
                    if b2 < a && b2 != 0 && a != 0 {
                        return Err(("invalid decreasing range".into(), true));
                    }
                    (a, b2)
                }
                }
            }
        };
        if lo == 0 || hi == 0 {
            return Err(("fields are numbered from 1".into(), true));
        }
        out.push((lo, hi));
    }
    Ok(out)
}

fn parse_format(s: &str) -> Result<Fmt, String> {
    let b = s.as_bytes();
    let p = match b.iter().position(|&x| x == b'%') {
        None => return Err(format!("format \u{2018}{}\u{2019} has no % directive", s)),
        Some(p) => p,
    };
    let mut j = p + 1;
    if j >= b.len() {
        return Err(format!("format \u{2018}{}\u{2019} ends in %", s));
    }
    let (mut zero, mut group, mut left) = (false, false, false);
    while j < b.len() && matches!(b[j], b'0' | b'\'' | b'-' | b' ') {
        match b[j] {
            b'0' => zero = true,
            b'\'' => group = true,
            b'-' => left = true,
            _ => {}
        }
        j += 1;
    }
    let ws = j;
    while j < b.len() && b[j].is_ascii_digit() {
        j += 1;
    }
    let width: usize = s[ws..j].parse().unwrap_or(0);
    let mut prec = None;
    if j < b.len() && b[j] == b'.' {
        j += 1;
        let ps = j;
        while j < b.len() && b[j].is_ascii_digit() {
            j += 1;
        }
        prec = Some(s[ps..j].parse().unwrap_or(0));
    }
    if j >= b.len() || b[j] != b'f' {
        return Err(format!(
            "invalid format \u{2018}{}\u{2019}, directive must be %[0]['][-][N][.][N]f",
            s
        ));
    }
    let post = &s[j + 1..];
    if post.contains('%') {
        return Err(format!("format \u{2018}{}\u{2019} has too many % directives", s));
    }
    Ok(Fmt {
        pre: s[..p].to_string(),
        post: post.to_string(),
        zero,
        left,
        group,
        width,
        prec,
    })
}

fn apply_opt(c: &mut Cfg, name: &str, val: &str) {
    match name {
        "from" | "to" => {
            let names = ["none", "auto", "si", "iec", "iec-i"];
            let v = match val {
                "none" => Sc::No,
                "auto" => Sc::Auto,
                "si" => Sc::Si,
                "iec" => Sc::Iec,
                "iec-i" => Sc::IecI,
                _ => {
                    let mut m = format!("invalid argument {} for \u{2018}--{}\u{2019}\nValid arguments are:", q(c, val), name);
                    let list: &[&str] = if name == "from" { &names } else { &names[..1] };
                    let _ = list;
                    for n in names.iter() {
                        if name == "to" && *n == "auto" {
                            continue;
                        }
                        m.push_str(&format!("\n  - {}", q(c, n)));
                    }
                    die(&format!("{}\nTry 'numfmt --help' for more information.", m), false);
                }
            };
            if name == "from" {
                c.from = v;
            } else {
                c.to = v;
            }
        }
        "from-unit" => {
            c.from_unit = parse_unit(val)
                .unwrap_or_else(|| die(&format!("invalid unit size: {}", q(c, val)), false));
        }
        "to-unit" => {
            c.to_unit = parse_unit(val)
                .unwrap_or_else(|| die(&format!("invalid unit size: {}", q(c, val)), false));
            c.to_unit_set = true;
        }
        "padding" => {
            let v: i64 = match val.parse::<i64>() {
                Ok(v) => v,
                Err(_) => die(&format!("invalid padding value {}", q(c, val)), false),
            };
            if v == 0 {
                die(&format!("invalid padding value {}", q(c, val)), false);
            }
            c.padding = Some(v);
        }
        "header" => {
            let v = if val.is_empty() { 1 } else { val.parse::<i64>().unwrap_or(0) };
            if v <= 0 {
                die(&format!("invalid header value {}", q(c, val)), false);
            }
            c.header = v as usize;
        }
        "round" => {
            c.round = Some(match val {
                "up" => Rd::Up,
                "down" => Rd::Down,
                "from-zero" => Rd::FromZero,
                "towards-zero" => Rd::TowardsZero,
                "nearest" => Rd::Nearest,
                _ => {
                    let mut m = format!("invalid argument {} for \u{2018}--round\u{2019}\nValid arguments are:", q(c, val));
                    for n in ["up", "down", "from-zero", "towards-zero", "nearest"] {
                        m.push_str(&format!("\n  - {}", q(c, n)));
                    }
                    die(&format!("{}\nTry 'numfmt --help' for more information.", m), false);
                }
            });
        }
        "suffix" => c.suffix = val.to_string(),
        "format" => {
            c.fmt = Some(parse_format(val).unwrap_or_else(|e| die(&e, false)));
        }
        "field" => {
            if c.fields.is_some() {
                die("multiple field specifications", false);
            }
            c.fields = Some(parse_fields(val).unwrap_or_else(|(m, t)| die(&m, t)));
        }
        "delimiter" => {
            if val.len() > 1 {
                die("the delimiter must be a single character", false);
            }
            c.delim = Some(if val.is_empty() { 0 } else { val.as_bytes()[0] });
        }
        "grouping" => c.grouping = true,
        "zero-terminated" => c.zero = true,
        "invalid" => {
            c.inv = match val {
                "abort" => Inv::Abort,
                "fail" => Inv::Fail,
                "warn" => Inv::Warn,
                "ignore" => Inv::Ignore,
                _ => {
                    let mut m = format!("invalid argument {} for \u{2018}--invalid\u{2019}\nValid arguments are:", q(c, val));
                    for n in ["abort", "fail", "warn", "ignore"] {
                        m.push_str(&format!("\n  - {}", q(c, n)));
                    }
                    die(&format!("{}\nTry 'numfmt --help' for more information.", m), false);
                }
            };
        }
        "help" => {
            println!("Usage: numfmt [OPTION]... [NUMBER]...");
            std::process::exit(0);
        }
        "version" => {
            println!("numfmt (rust) 1.0");
            std::process::exit(0);
        }
        _ => {}
    }
}

const LONGS: &[(&str, u8)] = &[
    ("from", 1), ("from-unit", 1), ("to", 1), ("to-unit", 1), ("padding", 1),
    ("header", 2), ("round", 1), ("suffix", 1), ("format", 1), ("field", 1),
    ("delimiter", 1), ("grouping", 0), ("zero-terminated", 0), ("invalid", 1),
    ("debug", 0), ("help", 0), ("version", 0),
];

fn getopt(args: &[String], c: &mut Cfg) -> Vec<String> {
    let mut operands = Vec::new();
    let mut i = 0;
    let mut only = false;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if only || a == "-" || !a.starts_with('-') {
            operands.push(a);
            continue;
        }
        if a == "--" {
            only = true;
            continue;
        }
        if let Some(body) = a.strip_prefix("--") {
            let (name, val) = match body.find('=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_string())),
                None => (body, None),
            };
            let ent = if let Some(e) = LONGS.iter().find(|(n, _)| *n == name) {
                *e
            } else {
                let cands: Vec<&(&str, u8)> = LONGS.iter().filter(|(n, _)| n.starts_with(name)).collect();
                if cands.is_empty() {
                    die(&format!("unrecognized option '{}'", a), true);
                } else if cands.len() > 1 {
                    let mut m = format!("option '{}' is ambiguous; possibilities:", a);
                    for x in &cands {
                        m.push_str(&format!(" '--{}'", x.0));
                    }
                    die(&m, true);
                }
                *cands[0]
            };
            let v = match (ent.1, val) {
                (0, Some(_)) => die(&format!("option '--{}' doesn't allow an argument", ent.0), true),
                (1, None) => {
                    if i < args.len() {
                        i += 1;
                        args[i - 1].clone()
                    } else {
                        die(&format!("option '--{}' requires an argument", ent.0), true);
                    }
                }
                (_, Some(v)) => v,
                (_, None) => String::new(),
            };
            apply_opt(c, ent.0, &v);
        } else {
            let chars: Vec<char> = a[1..].chars().collect();
            let mut j = 0;
            while j < chars.len() {
                let ch = chars[j];
                j += 1;
                match ch {
                    'z' => c.zero = true,
                    'd' => {
                        let v: String = if j < chars.len() {
                            let s: String = chars[j..].iter().collect();
                            j = chars.len();
                            s
                        } else if i < args.len() {
                            i += 1;
                            args[i - 1].clone()
                        } else {
                            die("option requires an argument -- 'd'", true);
                        };
                        apply_opt(c, "delimiter", &v);
                    }
                    _ => die(&format!("invalid option -- '{}'", ch), true),
                }
            }
        }
    }
    operands
}

fn fmt_g6(x: f64) -> String {
    if x == 0.0 {
        return "0".into();
    }
    let s = format!("{:.5e}", x);
    let (m, ex) = s.split_once('e').unwrap();
    let ex: i32 = ex.parse().unwrap();
    if !(-4..6).contains(&ex) {
        let m = if m.contains('.') { m.trim_end_matches('0').trim_end_matches('.') } else { m };
        format!("{}e{}{:02}", m, if ex < 0 { '-' } else { '+' }, ex.abs())
    } else {
        let s = format!("{:.*}", (5 - ex).max(0) as usize, x);
        if s.contains('.') { s.trim_end_matches('0').trim_end_matches('.').to_string() } else { s }
    }
}

fn apply_mode(s: f64, md: Rd) -> f64 {
    let r = s.round();
    let s2 = if (s - r).abs() <= 1e-9 * s.abs().max(1.0) { r } else { s };
    match md {
        Rd::Up => s2.ceil(),
        Rd::Down => s2.floor(),
        Rd::TowardsZero => s2.trunc(),
        Rd::FromZero => s2.abs().ceil().copysign(s2),
        Rd::Nearest => s2.round(),
    }
}

// returns (signed text, magnitude)
fn fmt_round(x: f64, p: usize, mode: Option<Rd>) -> (String, f64) {
    let neg = x < 0.0;
    let (body, mag) = match mode {
        None => {
            let s = format!("{:.*}", p, x.abs());
            let m = s.parse::<f64>().unwrap_or(0.0);
            (s, m)
        }
        Some(md) => {
            let pw = 10f64.powi(p as i32);
            let k = apply_mode(x * pw, md);
            let m = (k / pw).abs();
            (format!("{:.*}", p, m), m)
        }
    };
    (if neg { format!("-{}", body) } else { body }, mag)
}

struct Conv {
    num: String,
    unit: String,
}

fn convert(tok_in: &[u8], c: &Cfg) -> Result<Conv, String> {
    let tok = String::from_utf8_lossy(tok_in).into_owned();
    let mut s = tok_in;
    if !c.suffix.is_empty() && s.ends_with(c.suffix.as_bytes()) {
        s = &s[..s.len() - c.suffix.len()];
    }
    let mut i = 0;
    while i < s.len() && blank(s[i]) {
        i += 1;
    }
    let ns = i;
    if i < s.len() && (s[i] == b'+' || s[i] == b'-') {
        i += 1;
    }
    let ds = i;
    while i < s.len() && s[i].is_ascii_digit() {
        i += 1;
    }
    let int_d = i - ds;
    let mut frac_d = 0;
    let mut dot = false;
    if i < s.len() && s[i] == b'.' {
        dot = true;
        i += 1;
        let fs = i;
        while i < s.len() && s[i].is_ascii_digit() {
            i += 1;
        }
        frac_d = i - fs;
    }
    if int_d + frac_d == 0 || (dot && frac_d == 0) {
        return Err(format!("invalid number: {}", q(c, &tok)));
    }
    let numstr = String::from_utf8_lossy(&s[ns..i]).into_owned();
    let rest_all = &s[i..];
    let bl = rest_all.iter().take_while(|&&b| blank(b)).count();
    let rest = &rest_all[bl..];
    if int_d > 30 {
        return Err(format!("value too large to be converted: {}", q(c, &tok)));
    }
    let mut idx = 0usize;
    let mut base = 1000.0f64;
    match c.from {
        Sc::No => {
            if !rest.is_empty() {
                if unit_idx(rest[0]).is_some() {
                    return Err(format!("rejecting suffix in input: {} (consider using --from)", q(c, &tok)));
                }
                return Err(format!("invalid suffix in input: {}", q(c, &tok)));
            }
        }
        _ => {
            if !rest.is_empty() {
                idx = unit_idx(rest[0])
                    .ok_or_else(|| format!("invalid suffix in input: {}", q(c, &tok)))?;
                let mut r = &rest[1..];
                match c.from {
                    Sc::IecI => {
                        if r.first() == Some(&b'i') {
                            r = &r[1..];
                            base = 1024.0;
                        } else {
                            return Err(format!("missing 'i' suffix in input: {} (e.g Ki/Mi/Gi)", q(c, &tok)));
                        }
                    }
                    Sc::Iec => base = 1024.0,
                    Sc::Auto => {
                        if r.first() == Some(&b'i') {
                            r = &r[1..];
                            base = 1024.0;
                        }
                    }
                    _ => {}
                }
                if !r.is_empty() {
                    return Err(format!(
                        "invalid suffix in input {}: {}",
                        q(c, &tok),
                        q(c, &String::from_utf8_lossy(r))
                    ));
                }
            }
        }
    }
    let v: f64 = numstr.parse().unwrap_or(0.0);
    let mult = base.powi(idx as i32);
    let verbatim = c.to == Sc::No && c.fmt.is_none() && c.from_unit == 1.0 && c.to_unit == 1.0 && mult == 1.0;
    if verbatim {
        let (sg, body) = match numstr.strip_prefix('-') {
            Some(r) => ("-", r.to_string()),
            None => ("", numstr.clone()),
        };
        let (ip, fp) = match body.find('.') {
            Some(k) => (body[..k].to_string(), body[k..].to_string()),
            None => (body.clone(), String::new()),
        };
        let t = ip.trim_start_matches('0');
        let ip = if t.is_empty() { "0".to_string() } else { t.to_string() };
        let zero = ip.bytes().all(|b| b == b'0') && fp.bytes().all(|b| b == b'0' || b == b'.');
        let sg = if zero { "" } else { sg };
        return Ok(Conv { num: format!("{}{}{}", sg, ip, fp), unit: String::new() });
    }
    let w = v * mult * c.from_unit / c.to_unit;
    let fprec = c.fmt.as_ref().and_then(|f| f.prec);
    let p0 = if c.to_unit_set || c.fmt.is_some() { frac_d } else { 0 };
    if c.to == Sc::No {
        let p = fprec.unwrap_or(p0);
        let r = if c.fmt.is_some() { c.round.or(Some(Rd::FromZero)) } else { c.round };
        let (d, _) = fmt_round(w, p, r);
        return Ok(Conv { num: d, unit: String::new() });
    }
    let bf = if c.to == Sc::Si { 1000.0 } else { 1024.0 };
    let mut e = 0usize;
    let mut x = w;
    let disp;
    loop {
        if e > 10 {
            return Err(format!("value too large to be printed: '{}' (cannot handle values > 999Q)", fmt_g6(w)));
        }
        let (d, m) = if e == 0 {
            fmt_round(x, fprec.unwrap_or(p0), c.round)
        } else {
            let mode = c.round.unwrap_or(Rd::FromZero);
            let mut p = fprec.unwrap_or(if x.abs() < 10.0 { if c.to_unit_set { frac_d.max(1) } else { 1 } } else { 0 });
            let (mut d, mut m) = fmt_round(x, p, Some(mode));
            if fprec.is_none() && p >= 1 && m >= 10.0 {
                let r = fmt_round(x, 0, Some(mode));
                d = r.0;
                m = r.1;
                p = 0;
            }
            let _ = p;
            (d, m)
        };
        if m >= bf {
            e += 1;
            x /= bf;
            continue;
        }
        disp = d;
        break;
    }
    let unit = if e == 0 {
        String::new()
    } else {
        let ch = if c.to == Sc::Si && e == 1 { 'k' } else { UNITS[e - 1] as char };
        let mut u = ch.to_string();
        if c.to == Sc::IecI {
            u.push('i');
        }
        u
    };
    Ok(Conv { num: disp, unit })
}

fn group(s: &str, sep: &str) -> String {
    if sep.is_empty() {
        return s.to_string();
    }
    let (sign, rest) = if let Some(r) = s.strip_prefix('-') { ("-", r) } else { ("", s) };
    let (ip, fp) = match rest.find('.') {
        Some(p) => (&rest[..p], &rest[p..]),
        None => (rest, ""),
    };
    let mut out = String::new();
    let n = ip.len();
    for (k, ch) in ip.chars().enumerate() {
        if k > 0 && (n - k) % 3 == 0 {
            out.push_str(sep);
        }
        out.push(ch);
    }
    format!("{}{}{}", sign, out, fp)
}

fn assemble(f: &Fmt, body: &str, suffix: &str) -> String {
    let len = body.chars().count();
    let pad = f.width.saturating_sub(len);
    let padded = if f.left {
        format!("{}{}", body, " ".repeat(pad))
    } else if f.zero {
        let sl = if body.starts_with('-') || body.starts_with('+') { 1 } else { 0 };
        format!("{}{}{}", &body[..sl], "0".repeat(pad), &body[sl..])
    } else {
        format!("{}{}", " ".repeat(pad), body)
    };
    format!("{}{}{}{}", f.pre, padded, f.post, suffix)
}

fn render(tok: &[u8], c: &Cfg) -> Result<(String, String), String> {
    let cv = convert(tok, c)?;
    let mut num = cv.num;
    let fgroup = c.fmt.as_ref().map(|f| f.group).unwrap_or(false);
    if c.grouping || fgroup {
        num = group(&num, &c.sep);
    }
    let body = format!("{}{}", num, cv.unit);
    match &c.fmt {
        Some(f) => {
            let f2 = match c.padding {
                Some(p) if p > 0 => Fmt { width: p as usize, left: false, zero: false, ..f.clone() },
                _ => f.clone(),
            };
            Ok((assemble(&f2, &body, &c.suffix), String::new()))
        }
        None => Ok((body, c.suffix.clone())),
    }
}

fn pad_to(s: &str, width: usize, left_align: bool) -> String {
    let len = s.chars().count();
    if len >= width {
        return s.to_string();
    }
    let p = " ".repeat(width - len);
    if left_align { format!("{}{}", s, p) } else { format!("{}{}", p, s) }
}

struct St {
    out: Vec<u8>,
    failed: bool,
}

fn report(st: &mut St, c: &Cfg, e: &str, tok: &[u8]) -> bool {
    // returns true when processing must abort
    let _ = tok;
    match c.inv {
        Inv::Ignore => false,
        Inv::Abort => {
            eprintln!("numfmt: {}", e);
            true
        }
        Inv::Fail => {
            eprintln!("numfmt: {}", e);
            st.failed = true;
            false
        }
        Inv::Warn => {
            eprintln!("numfmt: {}", e);
            false
        }
    }
}

fn finish_abort(st: &St) -> ! {
    let _ = io::stdout().write_all(&st.out);
    let _ = io::stdout().flush();
    std::process::exit(2);
}

// converts one field; returns false on abort
fn field(st: &mut St, c: &Cfg, tok: &[u8], width_src: Option<usize>, lead: &[u8]) -> bool {
    match render(tok, c) {
        Ok((body, suf)) => {
            st.out.extend_from_slice(lead);
            let mut text = body;
            if c.fmt.is_none() {
                if let Some(w) = width_src {
                    let (w, left) = match c.padding {
                        Some(p) => (p.unsigned_abs() as usize, p < 0),
                        None => (w, false),
                    };
                    let full = format!("{}{}", text, suf);
                    st.out.extend_from_slice(pad_to(&full, w, left).as_bytes());
                    return true;
                }
            }
            text.push_str(&suf);
            st.out.extend_from_slice(text.as_bytes());
            true
        }
        Err(e) => {
            let abort = report(st, c, &e, tok);
            st.out.extend_from_slice(lead);
            if !abort {
                st.out.extend_from_slice(tok);
            }
            !abort
        }
    }
}

fn process_line(st: &mut St, c: &Cfg, line: &[u8], term: &[u8], auto: bool) {
    let sel = |n: usize| -> bool {
        match &c.fields {
            None => n == 1,
            Some(v) => v.iter().any(|&(lo, hi)| n >= lo && n <= hi),
        }
    };
    if let Some(d) = c.delim {
        let mut first = true;
        for (i, f) in line.split(|&b| b == d).enumerate() {
            if !first {
                st.out.push(d);
            }
            first = false;
            if sel(i + 1) {
                if !field(st, c, f, None, b"") {
                    finish_abort(st);
                }
            } else {
                st.out.extend_from_slice(f);
            }
        }
    } else {
        // whitespace mode: split into (lead, token) pairs
        let mut i = 0;
        let mut n = 0;
        while i < line.len() {
            let ls = i;
            while i < line.len() && blank(line[i]) {
                i += 1;
            }
            let lead = &line[ls..i];
            if i >= line.len() {
                st.out.extend_from_slice(lead);
                break;
            }
            let ts = i;
            while i < line.len() && !blank(line[i]) {
                i += 1;
            }
            let tok = &line[ts..i];
            n += 1;
            if sel(n) {
                let w = String::from_utf8_lossy(tok).chars().count();
                let wsrc = if (auto && !lead.is_empty()) || c.padding.is_some() { Some(w) } else { None };
                if !field(st, c, tok, wsrc, lead) {
                    finish_abort(st);
                }
            } else {
                st.out.extend_from_slice(lead);
                st.out.extend_from_slice(tok);
            }
        }
    }
    st.out.extend_from_slice(term);
}

fn main() {
    let args: Vec<String> = std::env::args_os().skip(1).map(|a| a.to_string_lossy().into_owned()).collect();
    let msg_loc = env_nonempty("LC_ALL")
        .or_else(|| env_nonempty("LC_MESSAGES"))
        .or_else(|| env_nonempty("LANG"))
        .unwrap_or_default();
    let ascii = msg_loc == "C" || msg_loc == "POSIX";
    let num_loc = env_nonempty("LC_ALL")
        .or_else(|| env_nonempty("LC_NUMERIC"))
        .or_else(|| env_nonempty("LANG"))
        .unwrap_or_default();
    let sep = if num_loc.starts_with("en_") || num_loc.starts_with("ja_") || num_loc.starts_with("zh_") {
        ",".to_string()
    } else if num_loc.starts_with("de_") || num_loc.starts_with("pt_") {
        ".".to_string()
    } else if num_loc.starts_with("fr_") {
        "\u{202f}".to_string()
    } else if num_loc.starts_with("ru_") {
        "\u{202f}".to_string()
    } else {
        String::new()
    };
    let mut c = Cfg {
        from: Sc::No,
        from_unit: 1.0,
        to: Sc::No,
        to_unit: 1.0,
        to_unit_set: false,
        padding: None,
        header: 0,
        round: None,
        suffix: String::new(),
        fmt: None,
        fields: None,
        delim: None,
        grouping: false,
        inv: Inv::Abort,
        zero: false,
        sep,
        ascii,
    };
    let operands = getopt(&args, &mut c);
    if c.grouping && c.fmt.is_some() {
        die("--grouping cannot be combined with --format", false);
    }
    if c.grouping && c.to != Sc::No {
        die("grouping cannot be combined with --to", false);
    }
    let term: &[u8] = if c.zero { b"\0" } else { b"\n" };
    let tb = term[0];
    let mut st = St { out: Vec::new(), failed: false };
    if operands.is_empty() {
        let mut data = Vec::new();
        let _ = io::stdin().read_to_end(&mut data);
        let mut items: Vec<(&[u8], bool)> = Vec::new();
        let mut s = 0;
        for (i, &b) in data.iter().enumerate() {
            if b == tb {
                items.push((&data[s..i], true));
                s = i + 1;
            }
        }
        if s < data.len() {
            items.push((&data[s..], false));
        }
        for (k, (line, has)) in items.iter().enumerate() {
            let t: &[u8] = if *has { term } else { b"" };
            if k < c.header {
                st.out.extend_from_slice(line);
                st.out.extend_from_slice(t);
                continue;
            }
            process_line(&mut st, &c, line, t, true);
        }
    } else {
        for op in &operands {
            if op.bytes().all(blank) {
                if !field(&mut st, &c, b"", Some(0), b"") {
                    finish_abort(&st);
                }
                st.out.extend_from_slice(term);
                continue;
            }
            process_line(&mut st, &c, op.as_bytes(), term, true);
        }
    }
    let _ = io::stdout().write_all(&st.out);
    let _ = io::stdout().flush();
    if st.failed {
        std::process::exit(2);
    }
}
