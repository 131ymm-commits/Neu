//! Образец — живой: пакет tar, из которого кусок переварен.
use std::io::Read;
use tarwalk::{Kind, walk};

type Seen = (Vec<u8>, Option<Vec<u8>>, u8, Vec<u8>);

/// Записи по порядку и правда ли, что архив дочитан без отказа.
fn sample(archive: &[u8]) -> (Vec<Seen>, bool) {
    let mut seen = Vec::new();
    let mut archive = tar::Archive::new(archive);
    for entry in archive.entries().unwrap() {
        let Ok(mut entry) = entry else { return (seen, false) };
        let mut data = Vec::new();
        if entry.read_to_end(&mut data).is_err() || data.len() as u64 != entry.size() {
            return (seen, false);
        }
        let kind = entry.header().entry_type();
        let path = entry.path_bytes().into_owned();
        // пакет решает это позже, когда уже пишет на диск, и только для заголовков не из POSIX; GNU tar — для любых
        let old_dir = kind.is_file() && path.ends_with(b"/");
        if !kind.is_pax_global_extensions() {
            let link = entry.link_name_bytes().map(|link| link.into_owned());
            seen.push((path, link, if old_dir { b'5' } else { kind.as_byte() }, data));
        }
    }
    (seen, true)
}

fn ours(archive: &[u8]) -> (Vec<Seen>, bool) {
    let mut seen = Vec::new();
    for entry in walk(archive) {
        let Ok(entry) = entry else { return (seen, false) };
        let kind = match entry.kind {
            Kind::File => b'0',
            Kind::HardLink => b'1',
            Kind::Symlink => b'2',
            Kind::Dir => b'5',
            other => panic!("такого в архив не клали: {other:?}"),
        };
        seen.push((entry.path, entry.link, kind, entry.data.to_vec()));
    }
    (seen, true)
}

fn archive(roll: &mut impl FnMut(u64) -> u64) -> Vec<u8> {
    let mut builder = tar::Builder::new(Vec::new());
    for _ in 0..roll(6) {
        let len = if roll(3) == 0 { 90 + roll(200) } else { 1 + roll(30) };
        let mut name = |n: u64| -> String { (0..n).map(|i| if i % 11 == 7 { '/' } else { (b'a' + roll(26) as u8) as char }).collect() };
        let (path, link) = (name(len), name(len / 2 + 1));
        let mut head = if roll(2) == 0 { tar::Header::new_gnu() } else { tar::Header::new_ustar() };
        head.set_mode(0o644);
        head.set_mtime(roll(1 << 30));
        match roll(6) {
            0 => {
                head.set_entry_type(tar::EntryType::Symlink);
                head.set_size(0);
                let _ = builder.append_link(&mut head, &path, &link);
            }
            1 => {
                head.set_entry_type(tar::EntryType::Directory);
                head.set_size(0);
                let _ = builder.append_data(&mut head, &path, std::io::empty());
            }
            2 => {
                let data: Vec<u8> = (0..roll(1500)).map(|_| roll(256) as u8).collect();
                let size = data.len().to_string();
                builder.append_pax_extensions([("path", path.as_bytes()), ("size", size.as_bytes())]).unwrap();
                head.set_size(data.len() as u64);
                let _ = builder.append_data(&mut head, "short", &data[..]);
            }
            _ => {
                let data: Vec<u8> = (0..roll(1500)).map(|_| roll(256) as u8).collect();
                head.set_size(data.len() as u64);
                let _ = builder.append_data(&mut head, &path, &data[..]);
            }
        }
    }
    builder.into_inner().unwrap()
}

#[test]
fn same_as_the_original() {
    let mut seed = 31u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    let (mut entries, mut refused) = (0, 0);
    for _ in 0..1500 {
        let mut bytes = archive(&mut roll);
        match roll(4) {
            0 => bytes.truncate(roll(bytes.len() as u64 + 1) as usize),
            1 => {
                // вида записи и начала суммы не трогаем, нуля в имя не ставим: здесь пакет и GNU tar расходятся, и про них — примеры
                let i = roll(bytes.len() as u64) as usize;
                if ![148, 156].contains(&(i % 512)) {
                    bytes[i] = 1 + roll(255) as u8;
                }
            }
            _ => {}
        }
        let (want, got) = (sample(&bytes), ours(&bytes));
        assert_eq!(got.1, want.1, "отказ у одного, а у другого нет");
        assert_eq!(got.0, want.0);
        entries += got.0.len();
        refused += !got.1 as usize;
    }
    assert!(entries > 2000 && refused > 100, "мало разнообразия: записей {entries}, отказов {refused}");
}
