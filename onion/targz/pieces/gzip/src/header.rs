use crate::member::BadGzip;
use crc32::crc32;

const HEADER_SUM: u8 = 1 << 1;
const EXTRA: u8 = 1 << 2;
const NAME: u8 = 1 << 3;
const COMMENT: u8 = 1 << 4;
const RESERVED: u8 = 0b1110_0000;

/// Имя и примечание длиннее этого оригинал не принимает.
const LONGEST_TEXT: usize = 65535;

/// Длина заголовка, с которого начинается `data`.
pub(crate) fn header_len(data: &[u8]) -> Result<usize, BadGzip> {
    let fixed = data.get(..10).ok_or(BadGzip::Short)?;
    let flags = fixed[3];
    if fixed[..3] != [0x1f, 0x8b, 8] || flags & RESERVED != 0 {
        return Err(BadGzip::Header);
    }
    let mut at = 10;
    if flags & EXTRA != 0 {
        at += 2 + number(data, at)? as usize;
    }
    if flags & NAME != 0 {
        at += text_len(data, at)?;
    }
    if flags & COMMENT != 0 {
        at += text_len(data, at)?;
    }
    if flags & HEADER_SUM != 0 {
        if number(data, at)? != crc32(&data[..at]) as u16 {
            return Err(BadGzip::Sum);
        }
        at += 2;
    }
    if at > data.len() {
        return Err(BadGzip::Short);
    }
    Ok(at)
}

fn number(data: &[u8], at: usize) -> Result<u16, BadGzip> {
    let pair = data.get(at..at + 2).ok_or(BadGzip::Short)?;
    Ok(u16::from_le_bytes([pair[0], pair[1]]))
}

/// Длина строки, которая кончается нулём, вместе с нулём.
fn text_len(data: &[u8], at: usize) -> Result<usize, BadGzip> {
    let rest = data.get(at..).ok_or(BadGzip::Short)?;
    match rest.iter().position(|b| *b == 0) {
        Some(len) if len <= LONGEST_TEXT => Ok(len + 1),
        None if rest.len() <= LONGEST_TEXT => Err(BadGzip::Short),
        _ => Err(BadGzip::Header),
    }
}
