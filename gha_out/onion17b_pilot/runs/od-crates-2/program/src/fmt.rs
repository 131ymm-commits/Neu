// Output formatting of single items (GNU od semantics, C locale).

#[derive(Clone, Debug)]
pub struct Fmt {
    pub kind: char,
    pub size: usize,
    pub text: bool,
    pub bf16: bool,
}

const NAMES: &[&str] = &[
    "nul", "soh", "stx", "etx", "eot", "enq", "ack", "bel", "bs", "ht", "nl", "vt", "ff", "cr", "so",
    "si", "dle", "dc1", "dc2", "dc3", "dc4", "nak", "syn", "etb", "can", "em", "sub", "esc", "fs",
    "gs", "rs", "us", "sp",
];

pub fn float_prec(f: &Fmt) -> usize {
    match f.size {
        2 => if f.bf16 { 3 } else { 4 },
        4 => 8,
        8 => 16,
        _ => 20,
    }
}

// Width of one item (without separator).
pub fn item_width(f: &Fmt) -> usize {
    match f.kind {
        'a' | 'c' => 4,
        'o' => (8 * f.size + 2) / 3,
        'x' => 2 * f.size,
        'u' => [0, 3, 5, 0, 10, 0, 0, 0, 20][f.size],
        'd' => [0, 4, 6, 0, 11, 0, 0, 0, 20][f.size],
        _ => float_prec(f) + 7,
    }
}

pub fn item_sep(f: &Fmt) -> &'static str {
    if matches!(f.kind, 'a' | 'c') { "" } else { " " }
}

fn uint_of(b: &[u8], be: bool) -> u64 {
    let mut v: u64 = 0;
    if be {
        for &x in b {
            v = (v << 8) | x as u64;
        }
    } else {
        for &x in b.iter().rev() {
            v = (v << 8) | x as u64;
        }
    }
    v
}

// C-style "%.*e".
fn c_exp(v: f64, prec: usize) -> String {
    if v.is_nan() {
        return if v.is_sign_negative() { "-nan".into() } else { "nan".into() };
    }
    if v.is_infinite() {
        return if v < 0.0 { "-inf".into() } else { "inf".into() };
    }
    let s = format!("{:.*e}", prec, v);
    let (m, e) = s.split_once('e').unwrap();
    let e: i32 = e.parse().unwrap();
    format!("{}e{}{:02}", m, if e < 0 { '-' } else { '+' }, e.abs())
}

fn half_to_f64(bits: u16) -> f64 {
    let s = if bits & 0x8000 != 0 { -1.0 } else { 1.0 };
    let e = ((bits >> 10) & 0x1f) as i32;
    let m = (bits & 0x3ff) as f64;
    if e == 0 {
        s * m * 2f64.powi(-24)
    } else if e == 31 {
        if m == 0.0 { s * f64::INFINITY } else { f64::NAN }
    } else {
        s * (1.0 + m / 1024.0) * 2f64.powi(e - 15)
    }
}

// Format one item of exactly f.size bytes (unpadded to item width only where
// the format itself needs it; the caller pads).
pub fn format_item(f: &Fmt, b: &[u8], be: bool) -> String {
    let w = item_width(f);
    match f.kind {
        'a' => {
            let c = (uint_of(b, be) & 0x7f) as u8;
            let s = if (c as usize) < NAMES.len() {
                NAMES[c as usize].to_string()
            } else if c == 127 {
                "del".to_string()
            } else {
                (c as char).to_string()
            };
            format!("{:>w$}", s, w = w)
        }
        'c' => {
            let c = b[0];
            let s = match c {
                0 => "\\0".to_string(),
                7 => "\\a".to_string(),
                8 => "\\b".to_string(),
                12 => "\\f".to_string(),
                10 => "\\n".to_string(),
                13 => "\\r".to_string(),
                9 => "\\t".to_string(),
                11 => "\\v".to_string(),
                32..=126 => (c as char).to_string(),
                _ => format!("\\{:03o}", c),
            };
            format!("{:>w$}", s, w = w)
        }
        'o' => format!("{:0w$o}", uint_of(b, be), w = w),
        'x' => format!("{:0w$x}", uint_of(b, be), w = w),
        'u' => format!("{:>w$}", uint_of(b, be), w = w),
        'd' => {
            let u = uint_of(b, be);
            let bits = 8 * f.size as u32;
            let v = if bits == 64 {
                u as i64
            } else {
                let sh = 64 - bits;
                ((u << sh) as i64) >> sh
            };
            format!("{:>w$}", v, w = w)
        }
        _ => {
            let v: f64 = match f.size {
                2 => {
                    let bits = uint_of(b, be) as u16;
                    if f.bf16 {
                        f32::from_bits((bits as u32) << 16) as f64
                    } else {
                        half_to_f64(bits)
                    }
                }
                4 => f32::from_bits(uint_of(b, be) as u32) as f64,
                8 => f64::from_bits(uint_of(b, be)),
                _ => {
                    // x87 extended precision (16 bytes, little endian)
                    let le: Vec<u8> = if be { b.iter().rev().cloned().collect() } else { b.to_vec() };
                    let mant = u64::from_le_bytes(le[0..8].try_into().unwrap());
                    let se = u16::from_le_bytes([le[8], le[9]]);
                    let neg = se & 0x8000 != 0;
                    let ex = (se & 0x7fff) as i32;
                    let mag = if ex == 0x7fff {
                        if mant << 1 == 0 { f64::INFINITY } else { f64::NAN }
                    } else if mant == 0 {
                        0.0
                    } else {
                        (mant as f64) * 2f64.powi(ex - 16383 - 63)
                    };
                    if neg { -mag } else { mag }
                }
            };
            format!("{:>w$}", c_exp(v, float_prec(f)), w = w)
        }
    }
}
