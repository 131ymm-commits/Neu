/// В поле не число.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct NotNumber;

/// Восьмеричное число: пробелы по краям и всё после нуля не считаются, знак `+` перед цифрами можно.
pub fn octal(field: &[u8]) -> Result<u64, NotNumber> {
    let end = field.iter().position(|b| *b == 0).unwrap_or(field.len());
    let text = std::str::from_utf8(&field[..end]).map_err(|_| NotNumber)?;
    u64::from_str_radix(text.trim(), 8).map_err(|_| NotNumber)
}

/// Число в любой из двух записей: старший бит первого байта говорит, что запись двоичная. В поле не меньше 8 байт.
pub fn number(field: &[u8]) -> Result<u64, NotNumber> {
    if field[0] & 0x80 == 0 {
        return octal(field);
    }
    let mut last = [0; 8];
    last.copy_from_slice(&field[field.len() - 8..]);
    if field.len() == 8 {
        last[0] ^= 0x80;
    }
    Ok(u64::from_be_bytes(last))
}
