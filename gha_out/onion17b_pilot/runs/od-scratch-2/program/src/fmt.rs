use crate::{Opts, Spec};

pub fn addr(radix: u8, v: u64) -> String {
    match radix {
        b'o' => format!("{:07o}", v),
        b'd' => format!("{:07}", v),
        b'x' => format!("{:06x}", v),
        _ => String::new(),
    }
}

const NAMES: [&str; 33] = [
    "nul", "soh", "stx", "etx", "eot", "enq", "ack", "bel", "bs", "ht", "nl", "vt", "ff", "cr",
    "so", "si", "dle", "dc1", "dc2", "dc3", "dc4", "nak", "syn", "etb", "can", "em", "sub", "esc",
    "fs", "gs", "rs", "us", "sp",
];

fn char_rep(b: u8) -> String {
    match b {
        0 => "\\0".into(),
        7 => "\\a".into(),
        8 => "\\b".into(),
        12 => "\\f".into(),
        10 => "\\n".into(),
        13 => "\\r".into(),
        9 => "\\t".into(),
        11 => "\\v".into(),
        0x20..=0x7e => (b as char).to_string(),
        _ => format!("\\{:03o}", b),
    }
}

fn int_width(ty: u8, size: usize) -> usize {
    let idx = match size { 1 => 0, 2 => 1, 4 => 2, _ => 3 };
    match ty {
        b'o' => [3, 6, 11, 22][idx],
        b'x' => 2 * size,
        b'u' => [3, 5, 10, 20][idx],
        _ => [4, 6, 11, 20][idx],
    }
}

fn float_prec(size: usize) -> usize {
    match size { 2 => 4, 4 => 8, 8 => 16, _ => 19 }
}

fn fmt_float(v: f64, prec: usize) -> String {
    if v.is_nan() {
        return "nan".into();
    }
    if v.is_infinite() {
        return if v < 0.0 { "-inf".into() } else { "inf".into() };
    }
    let s = format!("{:.*e}", prec, v);
    let (m, e) = s.split_once('e').unwrap();
    let ev: i32 = e.parse().unwrap();
    format!("{}e{}{:02}", m, if ev < 0 { '-' } else { '+' }, ev.abs())
}

// b: little-endian bytes of length `size`
fn decode_float(b: &[u8], size: usize) -> f64 {
    match size {
        2 => {
            let bits = u16::from_le_bytes([b[0], b[1]]) as i32;
            let sign = if bits & 0x8000 != 0 { -1.0 } else { 1.0 };
            let exp = (bits >> 10) & 0x1f;
            let mant = (bits & 0x3ff) as f64;
            let v = if exp == 0 {
                mant * 2f64.powi(-24)
            } else if exp == 31 {
                if mant == 0.0 { f64::INFINITY } else { f64::NAN }
            } else {
                (1.0 + mant / 1024.0) * 2f64.powi(exp - 15)
            };
            sign * v
        }
        4 => f32::from_le_bytes([b[0], b[1], b[2], b[3]]) as f64,
        8 => f64::from_le_bytes(b[..8].try_into().unwrap()),
        _ => {
            let mant = u64::from_le_bytes(b[..8].try_into().unwrap());
            let se = u16::from_le_bytes([b[8], b[9]]);
            let sign = if se & 0x8000 != 0 { -1.0 } else { 1.0 };
            let exp = (se & 0x7fff) as i32;
            if exp == 0 && mant == 0 {
                return sign * 0.0;
            }
            if exp == 0x7fff {
                return if mant << 1 == 0 { sign * f64::INFINITY } else { f64::NAN };
            }
            sign * (mant as f64) * 2f64.powi(exp - 16383 - 63)
        }
    }
}

// Format one unit (already little-endian, zero padded) without separator.
fn fmt_unit(sp: &Spec, b: &[u8]) -> String {
    let size = sp.size;
    match sp.ty {
        b'a' => {
            let v = b[0] & 0x7f;
            let name = match v {
                0..=32 => NAMES[v as usize].to_string(),
                127 => "del".to_string(),
                _ => (v as char).to_string(),
            };
            format!("{:>4}", name)
        }
        b'c' => format!("{:>4}", char_rep(b[0])),
        b'f' => {
            let prec = float_prec(size);
            let s = fmt_float(decode_float(b, size), prec);
            format!("{:>w$}", s, w = prec + 7)
        }
        t => {
            let mut v = 0u64;
            for i in (0..size).rev() {
                v = (v << 8) | b[i] as u64;
            }
            let w = int_width(t, size);
            match t {
                b'o' => format!("{:0w$o}", v, w = w),
                b'x' => format!("{:0w$x}", v, w = w),
                b'u' => format!("{:>w$}", v, w = w),
                _ => {
                    let bits = size * 8;
                    let s = if bits < 64 {
                        (((v << (64 - bits)) as i64) >> (64 - bits)) as i64
                    } else {
                        v as i64
                    };
                    format!("{:>w$}", s, w = w)
                }
            }
        }
    }
}

fn field_width(sp: &Spec) -> usize {
    match sp.ty {
        b'a' | b'c' => 4,
        b'f' => float_prec(sp.size) + 7 + 1,
        _ => int_width(sp.ty, sp.size) + 1,
    }
}

fn line_for_spec(out: &mut Vec<u8>, o: &Opts, sp: &Spec, chunk: &[u8], nunits: usize) {
    let mut cells = String::new();
    let mut printed = 0;
    let mut i = 0;
    while i < chunk.len() {
        let mut buf = vec![0u8; sp.size];
        let n = (chunk.len() - i).min(sp.size);
        buf[..n].copy_from_slice(&chunk[i..i + n]);
        if o.big {
            buf.reverse();
        }
        let s = fmt_unit(sp, &buf);
        if matches!(sp.ty, b'a' | b'c') {
            cells.push_str(&s);
        } else {
            cells.push(' ');
            cells.push_str(&s);
        }
        printed += 1;
        i += sp.size;
    }
    let _ = o;
    let fw = field_width(sp);
    if sp.ascii {
        for _ in printed..nunits {
            cells.push_str(&" ".repeat(fw));
        }
    }
    out.extend_from_slice(cells.as_bytes());
    if sp.ascii {
        out.extend_from_slice(b"  >");
        for &b in chunk {
            out.push(if (0x20..=0x7e).contains(&b) { b } else { b'.' });
        }
        out.push(b'<');
    }
    out.push(b'\n');
}

fn lcm(a: usize, b: usize) -> usize {
    let (mut x, mut y) = (a, b);
    while y != 0 {
        let t = x % y;
        x = y;
        y = t;
    }
    a / x * b
}

pub fn line_width(o: &Opts) -> usize {
    let mut l = 1;
    for sp in &o.specs {
        l = lcm(l, sp.size);
    }
    let w = o.width.unwrap_or(16) as usize;
    if w == 0 { l } else if w % l != 0 { w.max(l) / l * l } else { w }
}

fn offset_str(o: &Opts, off: u64) -> String {
    let a = addr(o.radix, off);
    match o.label {
        Some(l) => format!("{} ({})", a, addr(o.radix, off.wrapping_add(l))),
        None => a,
    }
}

pub fn dump(out: &mut Vec<u8>, data: &[u8], start: u64, o: &Opts) {
    let w = line_width(o);
    let mut prev: Option<&[u8]> = None;
    let mut star = false;
    let mut pos = 0usize;
    while pos < data.len() {
        let end = (pos + w).min(data.len());
        let chunk = &data[pos..end];
        if !o.dup && prev == Some(chunk) {
            if !star {
                out.extend_from_slice(b"*\n");
                star = true;
            }
            pos = end;
            continue;
        }
        star = false;
        prev = Some(chunk);
        let off = start + pos as u64;
        let a = offset_str(o, off);
        for (k, sp) in o.specs.iter().enumerate() {
            if k == 0 {
                out.extend_from_slice(a.as_bytes());
            } else {
                out.extend_from_slice(" ".repeat(a.len()).as_bytes());
            }
            let nunits = w / sp.size;
            line_for_spec(out, o, sp, chunk, nunits);
        }
        pos = end;
    }
    if o.radix != b'n' || o.label.is_some() {
        out.extend_from_slice(offset_str(o, start + data.len() as u64).as_bytes());
        out.push(b'\n');
    }
}

pub fn strings(out: &mut Vec<u8>, data: &[u8], start: u64, min: usize, radix: u8) {
    let mut run_start = 0usize;
    let mut i = 0usize;
    while i < data.len() {
        let b = data[i];
        if b == 0 {
            if i - run_start >= min && i > run_start {
                let a = addr(radix, start + run_start as u64);
                if !a.is_empty() {
                    out.extend_from_slice(a.as_bytes());
                    out.push(b' ');
                }
                out.extend_from_slice(&data[run_start..i]);
                out.push(b'\n');
            }
            run_start = i + 1;
        } else if !(0x20..=0x7e).contains(&b) {
            run_start = i + 1;
        }
        i += 1;
    }
}
