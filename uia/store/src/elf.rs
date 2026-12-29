//! Строение программы. Ещё до её первой команды загрузчик читает заголовок и таблицы и правит в файле адреса; где всё
//! это лежит, записано в нём самом (ELF, 64 бита). Отсюда среда знает, что поднять к самому первому запуску, когда
//! учиться ещё не на чем. Файл чужой, поэтому ни одному числу в нём не верим: всякое чтение проверяется, а ошибка
//! догадки стоит только времени.
use crate::store::PAGE;

fn u64_at(x: &[u8], at: usize) -> Option<u64> { Some(u64::from_le_bytes(x.get(at..at.checked_add(8)?)?.try_into().ok()?)) }
fn u32_at(x: &[u8], at: usize) -> Option<u32> { Some(u32::from_le_bytes(x.get(at..at.checked_add(4)?)?.try_into().ok()?)) }

struct Part { kind: u32, off: u64, at: u64, len: u64 }

/// Страницы файла, которые прочтёт загрузчик, в порядке надобности. `read(с, сколько)` отдаёт байты файла; `None` — это
/// не программа для 64 бит или она испорчена.
pub fn first_pages(size: u64, read: impl Fn(u64, u64) -> Option<Vec<u8>>) -> Option<Vec<u32>> {
    let get = |off: u64, len: u64| if off.checked_add(len)? <= size { read(off, len) } else { None };
    let head = get(0, 64)?;
    if head[..6] != *b"\x7fELF\x02\x01" { return None }
    let (from, each, many) = (u64_at(&head, 32)?, 56u64, u16::from_le_bytes([head[56], head[57]]) as u64);
    let table = get(from, each * many)?;
    let parts: Vec<Part> = (0..many as usize).map(|k| {
        let t = &table[k * 56..];
        Some(Part { kind: u32_at(t, 0)?, off: u64_at(t, 8)?, at: u64_at(t, 16)?, len: u64_at(t, 32)? })
    }).collect::<Option<_>>()?;
    // адрес в памяти → место в файле
    let place = |at: u64| parts.iter().find(|p| p.kind == 1 && at >= p.at && at - p.at < p.len).and_then(|p| p.off.checked_add(at - p.at));
    let (mut out, mut seen) = (Vec::new(), std::collections::HashSet::new());
    let mut touch = |off: u64, len: u64| {
        for b in off / PAGE as u64..off.saturating_add(len).min(size).div_ceil(PAGE as u64) { if seen.insert(b as u32) { out.push(b as u32) } }
    };
    touch(0, 64);
    touch(from, each * many);
    for p in parts.iter().filter(|p| p.kind == 2 || p.kind == 3) { touch(p.off, p.len) }
    let entries = match parts.iter().find(|p| p.kind == 2) { Some(p) => get(p.off, p.len)?, None => vec![] };
    let entry = |tag: u64| entries.chunks_exact(16).find(|e| u64_at(e, 0) == Some(tag)).and_then(|e| u64_at(e, 8));
    // имена и таблицы имён, потом поправки: сама таблица и всё, что она правит
    for (start, len) in [(5, 10)] { if let (Some(o), Some(n)) = (entry(start).and_then(place), entry(len)) { touch(o, n) } }
    for tag in [6, 0x6fff_fef5, 0x6fff_fff0, 0x6fff_fffe] { if let Some(o) = entry(tag).and_then(place) { touch(o, 1) } }
    for (start, len) in [(7, 8), (23, 2)] {
        let (Some(o), Some(n)) = (entry(start).and_then(place), entry(len)) else { continue };
        for (k, part) in get(o, n)?.chunks(PAGE * 3).enumerate() {
            touch(o + (k * PAGE * 3) as u64, part.len() as u64);
            for r in part.chunks_exact(24) { if let Some(o) = place(u64_at(r, 0)?) { touch(o, 8) } }
        }
    }
    if let (Some(o), Some(n)) = (entry(36).and_then(place), entry(35)) {
        touch(o, n);
        let mut at = 0u64;
        for r in get(o, n)?.chunks_exact(8) {
            let v = u64_at(r, 0)?;
            if v & 1 == 0 { if let Some(o) = place(v) { touch(o, 8) } at = v.wrapping_add(8); continue }
            for k in 0..63 { if v >> (k + 1) & 1 == 1 && let Some(o) = place(at.wrapping_add(k * 8)) { touch(o, 8) } }
            at = at.wrapping_add(63 * 8);
        }
    }
    for p in parts.iter().filter(|p| p.kind == 7) { touch(p.off, p.len) }
    if let (Some(o), Some(n)) = (entry(25).and_then(place), entry(27)) { touch(o, n) }
    if let Some(o) = place(u64_at(&head, 24)?) { touch(o, 1) }
    Some(out)
}
