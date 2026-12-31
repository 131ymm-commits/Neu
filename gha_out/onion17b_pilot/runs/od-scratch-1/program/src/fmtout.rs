// Formatting of data items for od.

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Kind {
    Char,
    Named,
    Signed,
    Unsigned,
    Octal,
    Hex,
    Float,
}

#[derive(Clone, Copy, Debug)]
pub struct Spec {
    pub kind: Kind,
    pub size: usize,
    pub z: bool,
    pub bf: bool,
}

const NAMES: [&str; 33] = [
    "nul", "soh", "stx", "etx", "eot", "enq", "ack", "bel", "bs", "ht", "nl", "vt", "ff", "cr",
    "so", "si", "dle", "dc1", "dc2", "dc3", "dc4", "nak", "syn", "etb", "can", "em", "sub", "esc",
    "fs", "gs", "rs", "us", "sp",
];

pub fn decode_format(s: &str) -> Result<Vec<Spec>, String> {
    let b = s.as_bytes();
    let mut specs: Vec<Spec> = Vec::new();
    let mut i = 0;
    if b.is_empty() {
        return Err(format!("invalid type string '{}'", s));
    }
    while i < b.len() {
        let c = b[i];
        i += 1;
        if c == b'z' {
            match specs.last_mut() {
                Some(sp) => sp.z = true,
                None => return Err(format!("invalid character 'z' in type string '{}'", s)),
            }
            continue;
        }
        let kind = match c {
            b'a' => Kind::Named,
            b'c' => Kind::Char,
            b'd' => Kind::Signed,
            b'u' => Kind::Unsigned,
            b'o' => Kind::Octal,
            b'x' => Kind::Hex,
            b'f' => Kind::Float,
            _ => {
                return Err(format!(
                    "invalid character '{}' in type string '{}'",
                    c as char, s
                ));
            }
        };
        let mut size: Option<usize> = None;
        let mut bf = false;
        if kind == Kind::Named || kind == Kind::Char {
            size = Some(1);
        } else if i < b.len() && b[i].is_ascii_digit() {
            let st = i;
            while i < b.len() && b[i].is_ascii_digit() {
                i += 1;
            }
            let n: usize = s[st..i].parse().unwrap_or(usize::MAX);
            size = Some(n);
        } else if i < b.len() {
            let l = b[i];
            let mapped = match (kind, l) {
                (Kind::Float, b'F') => Some(4),
                (Kind::Float, b'D') => Some(8),
                (Kind::Float, b'L') => Some(16),
                (Kind::Float, b'H') => Some(2),
                (Kind::Float, b'B') => {
                    bf = true;
                    Some(2)
                }
                (Kind::Float, _) => None,
                (_, b'C') => Some(1),
                (_, b'S') => Some(2),
                (_, b'I') => Some(4),
                (_, b'L') => Some(8),
                _ => None,
            };
            if let Some(m) = mapped {
                size = Some(m);
                i += 1;
            }
        }
        let size = match size {
            Some(n) => n,
            None => {
                if kind == Kind::Float {
                    8
                } else {
                    4
                }
            }
        };
        if kind == Kind::Float {
            if ![2, 4, 8, 16].contains(&size) {
                return Err(format!(
                    "invalid type string '{}';\nthis system doesn't provide a {}-byte floating point type",
                    s, size
                ));
            }
        } else if kind != Kind::Named && kind != Kind::Char && ![1, 2, 4, 8].contains(&size) {
            return Err(format!(
                "invalid type string '{}';\nthis system doesn't provide a {}-byte integral type",
                s, size
            ));
        }
        specs.push(Spec { kind, size, z: false, bf });
    }
    Ok(specs)
}

fn half_to_f64(bits: u16) -> f64 {
    let sign = if bits & 0x8000 != 0 { -1.0 } else { 1.0 };
    let exp = ((bits >> 10) & 0x1f) as i32;
    let frac = (bits & 0x3ff) as f64;
    if exp == 0 {
        sign * frac * 2f64.powi(-24)
    } else if exp == 31 {
        if frac == 0.0 { sign * f64::INFINITY } else { f64::NAN }
    } else {
        sign * (1024.0 + frac) * 2f64.powi(exp - 25)
    }
}

fn float_value(sp: &Spec, u: &[u8]) -> f64 {
    match sp.size {
        2 => {
            let bits = u16::from_le_bytes([u[0], u[1]]);
            if sp.bf {
                f32::from_bits((bits as u32) << 16) as f64
            } else {
                half_to_f64(bits)
            }
        }
        4 => f32::from_le_bytes([u[0], u[1], u[2], u[3]]) as f64,
        8 => f64::from_le_bytes(u[..8].try_into().unwrap()),
        _ => {
            let mant = u64::from_le_bytes(u[..8].try_into().unwrap());
            let se = u16::from_le_bytes([u[8], u[9]]);
            let sign = if se & 0x8000 != 0 { -1.0 } else { 1.0 };
            let e = (se & 0x7fff) as i32;
            if e == 0x7fff {
                if mant << 1 == 0 { sign * f64::INFINITY } else { f64::NAN }
            } else {
                sign * (mant as f64) * 2f64.powi(e - 16383 - 63)
            }
        }
    }
}

fn float_str(sp: &Spec, v: f64) -> String {
    let sig = match (sp.size, sp.bf) {
        (2, true) => 4,
        (2, false) => 5,
        (4, _) => 9,
        (8, _) => 17,
        _ => 21,
    };
    if v.is_nan() {
        return if v.is_sign_negative() { "-nan".into() } else { "nan".into() };
    }
    if v.is_infinite() {
        return if v < 0.0 { "-inf".into() } else { "inf".into() };
    }
    let s = format!("{:.*e}", sig - 1, v);
    let (m, e) = s.split_once('e').unwrap();
    let e: i32 = e.parse().unwrap();
    format!("{}e{}{:02}", m, if e < 0 { '-' } else { '+' }, e.abs())
}

pub fn float_field_width(sp: &Spec) -> usize {
    let sig = match (sp.size, sp.bf) {
        (2, true) => 4,
        (2, false) => 5,
        (4, _) => 9,
        (8, _) => 17,
        _ => 21,
    };
    sig + 6
}

/// Formats one unit (exactly sp.size bytes, already in host order) as a
/// field including its leading separator.
pub fn item_str(sp: &Spec, u: &[u8]) -> String {
    match sp.kind {
        Kind::Char => {
            let b = u[0];
            let s = match b {
                0 => "\\0".to_string(),
                7 => "\\a".to_string(),
                8 => "\\b".to_string(),
                12 => "\\f".to_string(),
                10 => "\\n".to_string(),
                13 => "\\r".to_string(),
                9 => "\\t".to_string(),
                11 => "\\v".to_string(),
                b'\\' => "\\\\".to_string(),
                32..=126 => (b as char).to_string(),
                _ => format!("\\{:03o}", b),
            };
            format!("{:>4}", s)
        }
        Kind::Named => {
            let b = u[0] & 0x7f;
            let s = match b {
                0..=32 => NAMES[b as usize].to_string(),
                127 => "del".to_string(),
                _ => (b as char).to_string(),
            };
            format!("{:>4}", s)
        }
        Kind::Signed | Kind::Unsigned | Kind::Octal | Kind::Hex => {
            let mut v: u64 = 0;
            for (k, &x) in u[..sp.size].iter().enumerate() {
                v |= (x as u64) << (8 * k);
            }
            let bits = 8 * sp.size as u32;
            match sp.kind {
                Kind::Signed => {
                    let sv = ((v << (64 - bits)) as i64) >> (64 - bits);
                    let w = [0, 4, 6, 0, 11, 0, 0, 0, 20][sp.size];
                    format!(" {:>w$}", sv, w = w)
                }
                Kind::Unsigned => {
                    let w = [0, 3, 5, 0, 10, 0, 0, 0, 20][sp.size];
                    format!(" {:>w$}", v, w = w)
                }
                Kind::Octal => {
                    let w = [0, 3, 6, 0, 11, 0, 0, 0, 22][sp.size];
                    format!(" {:0w$o}", v, w = w)
                }
                _ => format!(" {:0w$x}", v, w = 2 * sp.size),
            }
        }
        Kind::Float => {
            let v = float_value(sp, u);
            format!(" {:>w$}", float_str(sp, v), w = float_field_width(sp))
        }
    }
}

/// Printable check for the z column (C locale).
pub fn ascii_col(bytes: &[u8]) -> String {
    bytes
        .iter()
        .map(|&b| if (32..=126).contains(&b) { b as char } else { '.' })
        .collect()
}
