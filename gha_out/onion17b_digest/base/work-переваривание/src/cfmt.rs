//! Take it when: numbers or columns must print as C printf / awk / Python `%` do (`%5.2f`, `%-8s`, `%g`, `%e`, `%#x`), or floats as Python repr.
//! Call: `cfmt::format(fmt: &str, args: &[Val]) -> Result<Vec<u8>, String>`; `Val::{Int(i128), Float(f64), Str(&[u8])}`; `cfmt::g(x: f64, prec: usize) -> String` (`%.*g`); `cfmt::repr(x: f64) -> String`.
//! Promises: flags `-+ #0`, width, precision, `*`, conversions `d i u o x X c s f F e E g G %`; length letters `hlLqjzt` are ignored;
//!   width and precision count bytes; negative ints in `u o x X` wrap as 64-bit; a missing argument is 0 or empty; inf/nan as in C.
//!   `repr` is Python's shortest round-trip form (`1.0`, `1e+16`, `1e-05`, `-0.0`, `inf`, `nan`).
//! Does not promise: `%a %n %p`, `$` positions, argument reuse or escapes (see `escapes`), long double digits.
//! Example:
//!   use kit::cfmt::{format, Val};
//!   assert_eq!(format("%-4s|%06.2f", &[Val::Str(b"ab"), Val::Float(-1.5)]).unwrap(), b"ab  |-01.50");
//! From: C99 printf rules; Rust's exact float digits.
//! Checked: python3 `%` and `repr`, /usr/bin/printf, on thousands of flag/width/precision/value combinations.

#[derive(Clone, Copy, Debug)]
pub enum Val<'a> {
    Int(i128),
    Float(f64),
    Str(&'a [u8]),
}

#[derive(Default)]
struct Flags {
    left: bool,
    plus: bool,
    space: bool,
    alt: bool,
    zero: bool,
}

/// mantissa and exponent of `x` rounded to `p` decimals in scientific form
fn sci(x: f64, p: usize) -> (String, i32) {
    let s = std::format!("{x:.p$e}");
    let (m, e) = s.split_once('e').unwrap();
    (m.to_string(), e.parse().unwrap())
}

fn exp_form(mut m: String, e: i32, alt: bool) -> String {
    if alt && !m.contains('.') {
        m.push('.');
    }
    std::format!("{m}e{}{:02}", if e < 0 { '-' } else { '+' }, e.abs())
}

fn trim_zeros(s: &str) -> &str {
    if s.contains('.') { s.trim_end_matches('0').trim_end_matches('.') } else { s }
}

/// `x` finite and not negative
fn g_abs(x: f64, prec: usize, alt: bool) -> String {
    let p = prec.max(1);
    let (m, e) = sci(x, p - 1);
    if e < -4 || e >= p as i32 {
        let m = if alt { m } else { trim_zeros(&m).to_string() };
        exp_form(m, e, alt)
    } else {
        let mut s = std::format!("{x:.*}", (p as i32 - 1 - e) as usize);
        if !alt {
            return trim_zeros(&s).to_string();
        }
        if !s.contains('.') {
            s.push('.');
        }
        s
    }
}

pub fn g(x: f64, prec: usize) -> String {
    let sign = if x.is_sign_negative() { "-" } else { "" };
    if !x.is_finite() {
        return std::format!("{sign}{}", if x.is_nan() { "nan" } else { "inf" });
    }
    std::format!("{sign}{}", g_abs(x.abs(), prec, false))
}

pub fn repr(x: f64) -> String {
    if x.is_nan() {
        return "nan".into();
    }
    if x.is_infinite() {
        return if x < 0.0 { "-inf".into() } else { "inf".into() };
    }
    let s = std::format!("{x:e}");
    let (m, e) = s.split_once('e').unwrap();
    let e: i32 = e.parse().unwrap();
    if !(-4..16).contains(&e) {
        return exp_form(m.to_string(), e, false);
    }
    let mut s = std::format!("{x}");
    if !s.contains('.') {
        s.push_str(".0");
    }
    s
}

pub fn format(fmt: &str, args: &[Val]) -> Result<Vec<u8>, String> {
    let f = fmt.as_bytes();
    let mut args = args.iter().copied();
    let mut out = Vec::new();
    let mut i = 0;
    while i < f.len() {
        if f[i] != b'%' {
            out.push(f[i]);
            i += 1;
            continue;
        }
        i += 1;
        let mut fl = Flags::default();
        while i < f.len() {
            match f[i] {
                b'-' => fl.left = true,
                b'+' => fl.plus = true,
                b' ' => fl.space = true,
                b'#' => fl.alt = true,
                b'0' => fl.zero = true,
                _ => break,
            }
            i += 1;
        }
        let number = |i: &mut usize, args: &mut dyn Iterator<Item = Val>| -> i64 {
            if f.get(*i) == Some(&b'*') {
                *i += 1;
                return args.next().map_or(0, |v| int(v) as i64);
            }
            let mut n = 0;
            while let Some(d) = f.get(*i).filter(|c| c.is_ascii_digit()) {
                n = n * 10 + i64::from(d - b'0');
                *i += 1;
            }
            n
        };
        let width = number(&mut i, &mut args);
        if width < 0 {
            fl.left = true;
        }
        let width = width.unsigned_abs() as usize;
        let mut prec = None;
        if f.get(i) == Some(&b'.') {
            i += 1;
            prec = usize::try_from(number(&mut i, &mut args)).ok();
        }
        while i < f.len() && b"hlLqjzt".contains(&f[i]) {
            i += 1;
        }
        let c = *f.get(i).ok_or("missing conversion")?;
        i += 1;
        if c == b'%' {
            out.push(b'%');
            continue;
        }
        if !b"diuoxXcsfFeEgG".contains(&c) {
            return Err(std::format!("unknown conversion %{}", c as char));
        }
        let arg = args.next();
        // prefix (sign, 0x) goes before zero padding, body after it
        let mut prefix = String::new();
        let mut zero = fl.zero;
        let body: Vec<u8> = match c {
            b's' | b'c' => {
                zero = false;
                let mut s = match arg {
                    Some(Val::Str(s)) => s.to_vec(),
                    Some(Val::Int(n)) if c == b'c' => vec![n as u8],
                    Some(Val::Int(n)) => n.to_string().into_bytes(),
                    Some(Val::Float(x)) => repr(x).into_bytes(),
                    None => Vec::new(),
                };
                if c == b'c' {
                    s.truncate(1);
                } else if let Some(p) = prec {
                    s.truncate(p);
                }
                s
            }
            b'd' | b'i' | b'u' | b'o' | b'x' | b'X' => {
                let mut n = arg.map_or(0, int);
                if c == b'd' || c == b'i' {
                    prefix = sign(n < 0, &fl).into();
                } else if n < 0 {
                    n = i128::from(n as u64);
                }
                let m = n.unsigned_abs();
                let mut s = match c {
                    b'o' => std::format!("{m:o}"),
                    b'x' => std::format!("{m:x}"),
                    b'X' => std::format!("{m:X}"),
                    _ => m.to_string(),
                };
                if let Some(p) = prec {
                    zero = false;
                    if p == 0 && m == 0 {
                        s.clear();
                    }
                    s = std::format!("{s:0>p$}");
                }
                if fl.alt && c == b'o' && !s.starts_with('0') {
                    s.insert(0, '0');
                }
                if fl.alt && m != 0 && (c == b'x' || c == b'X') {
                    prefix = std::format!("0{}", c as char);
                }
                s.into_bytes()
            }
            _ => {
                let x = match arg {
                    Some(Val::Float(x)) => x,
                    Some(Val::Int(n)) => n as f64,
                    _ => 0.0,
                };
                prefix = sign(x.is_sign_negative(), &fl).into();
                let a = x.abs();
                let p = prec.unwrap_or(6);
                let mut s = if !x.is_finite() {
                    zero = false;
                    if x.is_nan() { "nan".into() } else { "inf".into() }
                } else if c.eq_ignore_ascii_case(&b'f') {
                    let mut s = std::format!("{a:.p$}");
                    if fl.alt && p == 0 {
                        s.push('.');
                    }
                    s
                } else if c.eq_ignore_ascii_case(&b'e') {
                    let (m, e) = sci(a, p);
                    exp_form(m, e, fl.alt)
                } else {
                    g_abs(a, p, fl.alt)
                };
                if c.is_ascii_uppercase() {
                    s.make_ascii_uppercase();
                }
                s.into_bytes()
            }
        };
        let pad = width.saturating_sub(prefix.len() + body.len());
        let (before, zeros, after) = match (fl.left, zero) {
            (true, _) => (0, 0, pad),
            (false, true) => (0, pad, 0),
            (false, false) => (pad, 0, 0),
        };
        out.resize(out.len() + before, b' ');
        out.extend_from_slice(prefix.as_bytes());
        out.resize(out.len() + zeros, b'0');
        out.extend_from_slice(&body);
        out.resize(out.len() + after, b' ');
    }
    Ok(out)
}

fn int(v: Val) -> i128 {
    match v {
        Val::Int(n) => n,
        Val::Float(x) => x as i128,
        Val::Str(s) => std::str::from_utf8(s).ok().and_then(|s| s.trim().parse().ok()).unwrap_or(0),
    }
}

fn sign(negative: bool, fl: &Flags) -> &'static str {
    match () {
        _ if negative => "-",
        _ if fl.plus => "+",
        _ if fl.space => " ",
        _ => "",
    }
}
