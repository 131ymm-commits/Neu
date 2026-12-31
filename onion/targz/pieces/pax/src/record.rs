/// Запись не разобрать.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct BadRecord;

/// Все записи по порядку: ключ и значение.
pub fn records(mut data: &[u8]) -> Result<Vec<(&[u8], &[u8])>, BadRecord> {
    let mut found = Vec::new();
    while !data.is_empty() {
        let space = data.iter().position(|b| *b == b' ').ok_or(BadRecord)?;
        let len = std::str::from_utf8(&data[..space]).ok().and_then(|n| n.parse::<usize>().ok()).ok_or(BadRecord)?;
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
