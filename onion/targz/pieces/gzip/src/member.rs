use crate::header::header_len;
use crc32::Crc32;
use inflate::{BadDeflate, inflate};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BadGzip {
    /// Данные кончились раньше времени.
    Short,
    /// Это не заголовок gzip.
    Header,
    /// Сумма или длина не сошлась.
    Sum,
    /// Внутри испорченный DEFLATE или распакованное больше разрешённого.
    Body(BadDeflate),
}

/// Распаковать все части подряд; больше `limit` байт не выдавать.
pub fn gunzip(data: &[u8], limit: usize) -> Result<Vec<u8>, BadGzip> {
    let mut out = Vec::new();
    let mut rest = data;
    loop {
        rest = &rest[header_len(rest)?..];
        let part = inflate(rest, limit - out.len()).map_err(|why| match why {
            BadDeflate::Short => BadGzip::Short,
            other => BadGzip::Body(other),
        })?;
        let tail = rest[part.used..].get(..8).ok_or(BadGzip::Short)?;
        let mut crc = Crc32::new();
        crc.update(&part.bytes);
        if tail[..4] != crc.sum().to_le_bytes() || tail[4..] != crc.amount().to_le_bytes() {
            return Err(BadGzip::Sum);
        }
        out.extend(part.bytes);
        rest = &rest[part.used + 8..];
        // нулями дополняют до целого блока; программа gzip их не считает
        if rest.iter().all(|b| *b == 0) {
            return Ok(out);
        }
    }
}
