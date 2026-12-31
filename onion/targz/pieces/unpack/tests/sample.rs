//! Образец — живой: пакет tar, из которого кусок переварен. Тот же архив раскладывают оба, и папки сравниваются.
//! Здесь только то, в чём пакет согласен с программой GNU tar; где не согласен — примеры.
use std::collections::BTreeMap;
use std::fs;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};
use unpack::unpack;

/// Время из архива. Папку, которой в архиве нет, распаковщик создаёт «сейчас»; у такого времени своя метка, иначе между двумя распаковками может смениться секунда.
fn stamp(meta: &fs::Metadata) -> i64 {
    let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() as i64;
    if (now - meta.mtime()).abs() < 3600 { i64::MIN } else { meta.mtime() }
}

/// Всё, что лежит в папке: вид, права, время, содержимое или адрес ссылки, число имён.
fn tree(root: &Path) -> BTreeMap<PathBuf, (u32, i64, Vec<u8>, u64)> {
    let mut seen = BTreeMap::new();
    let mut dirs = vec![root.to_path_buf()];
    while let Some(dir) = dirs.pop() {
        for entry in fs::read_dir(&dir).unwrap() {
            let path = entry.unwrap().path();
            let meta = path.symlink_metadata().unwrap();
            let (time, inside) = if meta.is_symlink() {
                (0, path.read_link().unwrap().as_os_str().as_bytes().to_vec())
            } else if meta.is_dir() {
                dirs.push(path.clone());
                (stamp(&meta), Vec::new())
            } else {
                (stamp(&meta), fs::read(&path).unwrap())
            };
            let names = if meta.is_dir() { 0 } else { meta.nlink() };
            seen.insert(path.strip_prefix(root).unwrap().to_path_buf(), (meta.mode(), time, inside, names));
        }
    }
    seen
}

#[test]
fn same_as_the_original() {
    let mut seed = 77u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    let base = std::env::temp_dir().join(format!("unpack-sample-{}", std::process::id()));
    // каждому виду — свои имена: замену ссылки папкой и жёсткую ссылку на мягкую пакет понимает иначе
    let names = ["a", "b", "./b", "/c", "d/a", "d/e/f", "g/h", "up/x", "s", "../up", "d/../x", "."];
    let dirs = ["d", "d/e", "g/", "../up", "."];
    let soft = ["s", "up", "d/s", "d/a", "../up"];
    let links = ["b", "d", "/c", "g/h", "none", "..", "../..", "/tmp", "up/x"];
    let (mut entries, mut refused) = (0, 0);
    for round in 0..400 {
        let mut builder = tar::Builder::new(Vec::new());
        for n in 0..1 + roll(7) {
            let mut head = tar::Header::new_ustar();
            let kind = b"0005556212"[roll(10) as usize];
            let fresh = format!("d/hard{n}");
            let name = match kind {
                b'1' => &fresh,
                b'2' => soft[roll(soft.len() as u64) as usize],
                b'5' => dirs[roll(dirs.len() as u64) as usize],
                _ => names[roll(names.len() as u64) as usize],
            };
            head.as_old_mut().name[..name.len()].copy_from_slice(name.as_bytes());
            head.set_mtime(1 + roll(3) * 1_000_000_007);
            head.set_mode(0o700 | roll(0o10000) as u32);
            let data = vec![b'0' + roll(10) as u8; roll(700) as usize];
            head.set_entry_type(tar::EntryType::new(kind));
            head.set_size(if kind == b'0' { data.len() as u64 } else { 0 });
            if b"12".contains(&kind) && roll(9) != 0 {
                let link = links[roll(links.len() as u64) as usize];
                head.as_old_mut().linkname[..link.len()].copy_from_slice(link.as_bytes());
            }
            head.set_cksum();
            builder.append(&head, if kind == b'0' { &data[..] } else { &[] }).unwrap();
        }
        let archive = builder.into_inner().unwrap();
        let (a, b) = (base.join(format!("{round}/a/out")), base.join(format!("{round}/b/out")));
        fs::create_dir_all(&a).unwrap();
        fs::create_dir_all(&b).unwrap();
        let ours = unpack(&archive, &a);
        let sample = tar::Archive::new(&archive[..]).unpack(&b);
        assert_eq!(ours.is_ok(), sample.is_ok(), "круг {round}: {ours:?}, оригинал {sample:?}");
        let (ta, tb) = (tree(a.parent().unwrap()), tree(b.parent().unwrap()));
        // после отказа сверяем только то, что снаружи: сами папки пакет создаёт последними, а кусок — сразу
        let strip = |t: BTreeMap<PathBuf, (u32, i64, Vec<u8>, u64)>| -> Vec<_> {
            t.into_iter().filter(|(path, _)| ours.is_ok() || !path.starts_with("out")).filter(|(path, _)| path != Path::new("out")).collect()
        };
        entries += ta.len();
        refused += ours.is_err() as usize;
        assert_eq!(strip(ta), strip(tb), "круг {round}");
    }
    fs::remove_dir_all(&base).unwrap();
    assert!(entries > 1000 && refused > 20, "мало разнообразия: {entries}, отказов {refused}");
}
