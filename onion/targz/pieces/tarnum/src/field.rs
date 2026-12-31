/// В поле не число.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct NotNumber;

/// Восьмеричное число: пробелы впереди не считаются, цифры — до первого нуля или пробела. Цифр нет — ноль.
pub fn octal(field: &[u8]) -> Result<u64, NotNumber> {
    // старые программы, когда соседнее поле переполнялось, оставляли его ноль в начале этого; GNU tar такое читает
    let field = field.strip_prefix(b"\0").unwrap_or(field);
    let blank = |b: &u8| matches!(b, b' ' | b'\t'..=b'\r');
    let start = field.iter().position(|b| !blank(b)).ok_or(NotNumber)?;
    let add = |sum: u64, digit: &u8| match digit {
        b'0'..=b'7' => sum.checked_mul(8)?.checked_add((digit - b'0') as u64),
        _ => None,
    };
    field[start..].iter().take_while(|b| **b != 0 && !blank(b)).try_fold(0, add).ok_or(NotNumber)
}

/// Размер или время: восьмеричное число, а если ему тесно — двоичное со знаком, как его пишет GNU tar.
pub fn number(field: &[u8]) -> Result<i64, NotNumber> {
    // первый байт — отметка, последние восемь — само число, между ними — только знак
    let Some(([mark @ (0x80 | 0xff), between @ ..], last)) = field.split_last_chunk::<8>() else {
        return octal(field)?.try_into().map_err(|_| NotNumber);
    };
    let value = i64::from_be_bytes(*last);
    let sign = if *mark == 0xff { 0xff } else { 0 };
    if between.iter().any(|b| *b != sign) || (value < 0) != (sign == 0xff) {
        return Err(NotNumber);
    }
    Ok(value)
}
