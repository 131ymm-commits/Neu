//! Примеры из обещания.
use std::fs;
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
}

impl Drop for Place {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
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
    let up = member(b'0', "../evil", "", "0000644", b"!");
    assert_eq!(unpack(&up, &place.at("out")).unwrap(), Done { written: 0, skipped: 1 });
    let through = [member(b'2', "way", "..", "0000777", b""), member(b'0', "way/evil", "", "0000644", b"!")].concat();
    assert!(matches!(unpack(&through, &place.at("out")), Err(BadUnpack::Outside)));
    let hard = [member(b'2', "up", "..", "0000777", b""), member(b'1', "x", "up", "0000644", b"")].concat();
    assert!(matches!(unpack(&hard, &place.at("out")), Err(BadUnpack::Outside)));
    assert!(!place.at("evil").exists());
}

#[test]
fn old_file_is_replaced_not_written_through() {
    let place = Place::new("old");
    fs::write(place.at("secret"), "цело").unwrap();
    symlink("../secret", place.at("out/a")).unwrap();
    unpack(&member(b'0', "a", "", "0000644", b"new"), &place.at("out")).unwrap();
    assert_eq!(fs::read_to_string(place.at("secret")).unwrap(), "цело");
    assert_eq!(fs::read_to_string(place.at("out/a")).unwrap(), "new");
}
