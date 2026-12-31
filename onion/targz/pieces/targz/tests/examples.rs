//! Примеры из обещания: программа целиком на архивах, которые сделали настоящие GNU tar и gzip.
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::{Command, Output};

fn targz(args: &[&str]) -> Output {
    Command::new(env!("CARGO_BIN_EXE_targz")).args(args).output().unwrap()
}

fn data(name: &str) -> String {
    format!("{}/tests/data/{name}", env!("CARGO_MANIFEST_DIR"))
}

fn text(bytes: &[u8]) -> &str {
    std::str::from_utf8(bytes).unwrap()
}

#[test]
fn lists_what_is_inside() {
    let seen = targz(&["t", &data("gnu.tar.gz")]);
    assert!(seen.status.success());
    let long = format!("docs/{}.txt", "длинное-имя-".repeat(8));
    assert_eq!(text(&seen.stdout), format!("hello.txt\ndocs/\ndocs/link\ndocs/numbers.txt\n{long}\n"));
    assert_eq!(targz(&["t", &data("pax.tar.gz")]).stdout, seen.stdout);
}

#[test]
fn unpacks_archives_of_both_kinds() {
    for name in ["gnu.tar.gz", "pax.tar.gz"] {
        let out: PathBuf = std::env::temp_dir().join(format!("targz-{name}-{}", std::process::id()));
        let done = targz(&["x", &data(name), out.to_str().unwrap()]);
        assert!(done.status.success(), "{}", text(&done.stderr));
        assert_eq!(fs::read_to_string(out.join("docs/link")).unwrap(), "привет\n");
        let numbers: String = (1..=4000).map(|n| format!("{n}\n")).collect();
        assert_eq!(fs::read_to_string(out.join("docs/numbers.txt")).unwrap(), numbers);
        assert_eq!(out.join("hello.txt").metadata().unwrap().permissions().mode() & 0o7777, 0o640);
        assert_eq!(fs::read_dir(out.join("docs")).unwrap().count(), 3);
        fs::remove_dir_all(out).unwrap();
    }
}

#[test]
fn spoiled_archive_is_refused() {
    let mut bytes = fs::read(data("gnu.tar.gz")).unwrap();
    let last = bytes.len() - 5;
    bytes[last] ^= 1;
    let path = std::env::temp_dir().join(format!("targz-spoiled-{}", std::process::id()));
    fs::write(&path, bytes).unwrap();
    let refused = targz(&["t", path.to_str().unwrap()]);
    fs::remove_file(path).unwrap();
    assert!(!refused.status.success() && refused.stdout.is_empty());
    assert!(text(&refused.stderr).starts_with("targz: "));
}

#[test]
fn says_what_it_is() {
    assert!(text(&targz(&["--help"]).stdout).contains("targz x АРХИВ ПАПКА"));
    assert_eq!(text(&targz(&["--version"]).stdout), "targz 0.1.0: gzip tarwalk unpack\n");
    assert!(!targz(&["нет"]).status.success());
}
