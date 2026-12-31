//! Примеры из обещания. Ответ в спорных случаях — программы GNU tar 1.35.
use std::fs;
use std::io::ErrorKind;
use std::os::unix::fs::{MetadataExt, PermissionsExt, symlink};
use std::path::PathBuf;
use unpack::{BadUnpack, Done, unpack};

/// Своя пустая папка на каждую проверку; в ней `out` — куда раскладывать.
struct Place(PathBuf);

impl Place {
    fn new(name: &str) -> Self {
        let path = std::env::temp_dir().join(format!("unpack-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&path);
        fs::create_dir_all(path.join("out")).unwrap();
        Place(path)
    }

    fn at(&self, path: &str) -> PathBuf {
        self.0.join(path)
    }

    fn unpack(&self, members: &[Vec<u8>]) -> Result<Done, BadUnpack> {
        unpack(&members.concat(), &self.at("out"))
    }

    /// Время файла: секунды и миллиардные доли.
    fn time(&self, path: &str) -> (i64, i64) {
        let about = self.at(path).metadata().unwrap();
        (about.mtime(), about.mtime_nsec())
    }
}

impl Drop for Place {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn file(name: &str, data: &str) -> Vec<u8> {
    member(b'0', name, "", "0000644", data.as_bytes())
}

fn dir(name: &str) -> Vec<u8> {
    member(b'5', name, "", "0000755", b"")
}

fn soft(name: &str, to: &str) -> Vec<u8> {
    member(b'2', name, to, "0000777", b"")
}

fn hard(name: &str, to: &str) -> Vec<u8> {
    member(b'1', name, to, "0000644", b"")
}

fn member(kind: u8, name: &str, link: &str, mode: &str, data: &[u8]) -> Vec<u8> {
    let mut block = vec![0; 512];
    block[..name.len()].copy_from_slice(name.as_bytes());
    block[100..100 + mode.len()].copy_from_slice(mode.as_bytes());
    block[124..136].copy_from_slice(format!("{:011o}\0", data.len()).as_bytes());
    block[136..148].copy_from_slice(b"14710000000\0");
    block[148..156].fill(b' ');
    block[156] = kind;
    block[157..157 + link.len()].copy_from_slice(link.as_bytes());
    block[257..265].copy_from_slice(b"ustar\x0000");
    let sum: u32 = block.iter().map(|b| *b as u32).sum();
    block[148..156].copy_from_slice(format!("{sum:06o}\0 ").as_bytes());
    block.extend_from_slice(data);
    block.resize(block.len().next_multiple_of(512), 0);
    block
}

#[test]
fn files_dirs_and_links() {
    let place = Place::new("all");
    let archive = [
        member(b'5', "d/", "", "0000555", b""),
        member(b'0', "d/a", "", "0004750", b"text"),
        member(b'2', "soft", "d/a", "0000777", b""),
        member(b'1', "hard", "d/a", "0000750", b""),
    ]
    .concat();
    assert_eq!(unpack(&archive, &place.at("out")).unwrap(), Done { written: 4, skipped: 0 });
    let mode = |path: &str| place.at(path).metadata().unwrap().permissions().mode() & 0o7777;
    assert_eq!(fs::read(place.at("out/soft")).unwrap(), b"text");
    assert_eq!((mode("out/d"), mode("out/d/a")), (0o555, 0o750));
    assert_eq!(place.at("out/d/a").metadata().unwrap().mtime(), 0o14710000000);
    assert_eq!(place.at("out/d").metadata().unwrap().mtime(), 0o14710000000);
    assert_eq!(place.at("out/hard").metadata().unwrap().ino(), place.at("out/d/a").metadata().unwrap().ino());
    fs::set_permissions(place.at("out/d"), fs::Permissions::from_mode(0o755)).unwrap();
}

#[test]
fn nothing_leaves_the_folder() {
    let place = Place::new("safe");
    fs::write(place.at("secret"), "цело").unwrap();
    assert_eq!(place.unpack(&[file("../evil", "!"), file("a/../../evil", "!")]).unwrap(), Done { written: 0, skipped: 2 });
    let outside = |members: &[Vec<u8>]| assert!(matches!(place.unpack(members), Err(BadUnpack::Outside)));
    outside(&[soft("way", ".."), file("way/evil", "!")]);
    outside(&[soft("way", ".."), dir("way/evil")]);
    outside(&[soft("way", ".."), hard("x", "way/secret")]);
    outside(&[hard("x", "../secret")]);
    assert!(!place.at("evil").exists() && !place.at("out/x").exists());
}

#[test]
fn folder_moved_away_by_a_link_is_not_touched() {
    let place = Place::new("moved");
    fs::create_dir(place.at("e")).unwrap();
    let before = (place.time("e"), place.at("e").metadata().unwrap().mode());
    // папку `e` положили через ссылку, а потом ссылку увели наружу, где есть своя `e`
    let members = [dir("d"), soft("s", "d"), member(b'5', "s/e", "", "0000700", b""), soft("s", "..")];
    assert!(matches!(place.unpack(&members), Err(BadUnpack::Outside)));
    assert_eq!((place.time("e"), place.at("e").metadata().unwrap().mode()), before);
}

#[test]
fn links_inside_the_folder_are_followed() {
    let place = Place::new("inside");
    place.unpack(&[dir("d"), soft("s", "d"), file("s/a", "text"), file("/abs", "text"), hard("s/b", "/abs")]).unwrap();
    assert_eq!(fs::read_to_string(place.at("out/d/a")).unwrap(), "text");
    assert_eq!(place.at("out/d/b").metadata().unwrap().ino(), place.at("out/abs").metadata().unwrap().ino());
}

#[test]
fn time_to_the_nanosecond() {
    let place = Place::new("time");
    let dated = |name: &str, mtime: &str| {
        let text = format!("mtime={mtime}\n");
        let len = text.len() + 3; // две цифры длины и пробел
        [member(b'x', "pax", "", "0000644", format!("{len} {text}").as_bytes()), file(name, "")].concat()
    };
    place.unpack(&[dated("a", "1571355425.8947325"), dated("b", "-86400.5"), dated("c", "0.000000")]).unwrap();
    assert_eq!(place.time("out/a"), (1_571_355_425, 894_732_500));
    assert_eq!(place.time("out/b"), (-86_401, 500_000_000));
    assert_eq!(place.time("out/c"), (0, 0));
    // самые далёкие даты: какую из них сумеет хранить диск — его дело, но падать нельзя
    place.unpack(&[dated("d", "9223372036854775807.999999999"), dated("e", "-9223372036854775807.5")]).unwrap();
}

#[test]
fn hard_link_over_an_old_file() {
    let place = Place::new("hard");
    let members = [file("a", "new"), hard("b", "a")];
    fs::write(place.at("out/b"), "old").unwrap();
    // второй раз в ту же папку — то же самое
    for _ in 0..2 {
        place.unpack(&members).unwrap();
        assert_eq!(fs::read_to_string(place.at("out/b")).unwrap(), "new");
        assert_eq!(place.at("out/a").metadata().unwrap().nlink(), 2);
    }
    // ссылка на саму себя файл не теряет, а ссылка на то, чего нет, — отказ, и старое цело
    place.unpack(&[hard("a", "a")]).unwrap();
    assert_eq!(fs::read_to_string(place.at("out/a")).unwrap(), "new");
    assert!(matches!(place.unpack(&[hard("a", "none")]), Err(BadUnpack::Disk(_))));
    assert_eq!(fs::read_to_string(place.at("out/a")).unwrap(), "new");
}

#[test]
fn old_file_is_replaced_not_written_through() {
    let place = Place::new("old");
    fs::write(place.at("secret"), "цело").unwrap();
    for name in ["a", "b", "c"] {
        symlink("../secret", place.at("out").join(name)).unwrap();
    }
    place.unpack(&[file("a", "new"), soft("b", "a"), hard("c", "a")]).unwrap();
    assert_eq!(fs::read_to_string(place.at("secret")).unwrap(), "цело");
    for name in ["out/a", "out/b", "out/c"] {
        assert_eq!(fs::read_to_string(place.at(name)).unwrap(), "new");
    }
}

#[test]
fn file_and_folder_do_not_replace_each_other() {
    let place = Place::new("kinds");
    let refused = |members: &[Vec<u8>], kind: ErrorKind| {
        assert!(matches!(place.unpack(members), Err(BadUnpack::Disk(why)) if why.kind() == kind));
    };
    refused(&[dir("d"), file("d", "!")], ErrorKind::IsADirectory);
    refused(&[dir("d"), soft("s", "d"), dir("s")], ErrorKind::AlreadyExists);
    refused(&[file("a", "text"), dir("a")], ErrorKind::AlreadyExists);
    assert!(place.at("out/d").is_dir() && place.at("out/s").is_symlink() && place.at("out/a").is_file());
}

#[test]
fn devices_are_plain_files_and_links_need_an_address() {
    let place = Place::new("devices");
    for kind in *b"346" {
        place.unpack(&[member(kind, "a", "", "0000640", b"")]).unwrap();
        let about = place.at("out/a").symlink_metadata().unwrap();
        assert!(about.is_file() && about.len() == 0 && about.mode() & 0o777 == 0o640);
    }
    for kind in *b"12" {
        assert!(matches!(place.unpack(&[member(kind, "b", "", "0000644", b"")]), Err(BadUnpack::NoLink)));
    }
}
