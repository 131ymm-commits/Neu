/// Запись не разобрать.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct BadRecord;

/// Все записи по порядку: ключ и значение.
pub fn records(mut data: &[u8]) -> Result<Vec<(&[u8], &[u8])>, BadRecord> {
    let mut found = Vec::new();
    while !data.is_empty() {
        let space = data.iter().position(|b| *b == b' ').ok_or(BadRecord)?;
        let len = decimal(&data[..space])? as usize;
        let line = data.get(space + 1..len).ok_or(BadRecord)?;
        let pair = line.strip_suffix(b"\n").ok_or(BadRecord)?;
        let equals = pair.iter().position(|b| *b == b'=').ok_or(BadRecord)?;
        found.push((&pair[..equals], &pair[equals + 1..]));
        data = &data[len..];
    }
    Ok(found)
}

/// Значение ключа; если ключ записан дважды, верно последнее.
pub fn last<'a>(records: &[(&'a [u8], &'a [u8])], key: &str) -> Option<&'a [u8]> {
    records.iter().rfind(|(k, _)| *k == key.as_bytes()).map(|(_, value)| *value)
}

/// Целое число: только цифры, без знака и пробелов.
pub fn decimal(text: &[u8]) -> Result<u64, BadRecord> {
    let add = |sum: u64, digit: &u8| match digit {
        b'0'..=b'9' => sum.checked_mul(10)?.checked_add((digit - b'0') as u64),
        _ => None,
    };
    if text.is_empty() { Err(BadRecord) } else { text.iter().try_fold(0, add).ok_or(BadRecord) }
}

/// Время «секунды» или «секунды.доли»: целые секунды с округлением вниз и сколько миллиардных сверх них.
/// Знаки дальше девятого отбрасываются.
pub fn time(text: &[u8]) -> Result<(i64, u32), BadRecord> {
    let below_zero = text.starts_with(b"-");
    let mut parts = text[below_zero as usize..].splitn(2, |b| *b == b'.');
    let seconds = i64::try_from(decimal(parts.next().unwrap_or_default())?).map_err(|_| BadRecord)?;
    let part = parts.next().unwrap_or_default();
    if !part.iter().all(u8::is_ascii_digit) {
        return Err(BadRecord);
    }
    let nanos = (0..9).fold(0, |sum, place| sum * 10 + part.get(place).map_or(0, |digit| (digit - b'0') as u32));
    Ok(match (below_zero, nanos) {
        (false, _) => (seconds, nanos),
        (true, 0) => (-seconds, 0),
        (true, _) => (-seconds - 1, 1_000_000_000 - nanos),
    })
}
