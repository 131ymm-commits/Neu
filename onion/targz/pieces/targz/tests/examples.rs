//! Примеры из обещания: программа целиком на настоящих архивах; откуда они — `data/ORIGIN.md`.
use std::fs;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::time::{SystemTime, UNIX_EPOCH};

fn targz(args: &[&str]) -> Output {
    Command::new(env!("CARGO_BIN_EXE_targz")).args(args).output().unwrap()
}

/// Своя папка на каждую проверку; распаковщик создаст её сам.
fn out(name: &str) -> PathBuf {
    std::env::temp_dir().join(format!("targz-{name}-{}", std::process::id()))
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
        let out = out(name);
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
    let path = out("spoiled");
    for (bytes, why) in [(bytes, "не gzip или испорчен: Sum"), (Vec::new(), "пустой файл")] {
        fs::write(&path, bytes).unwrap();
        let refused = targz(&["t", path.to_str().unwrap()]);
        assert_eq!((refused.status.success(), text(&refused.stdout)), (false, ""));
        assert_eq!(text(&refused.stderr), format!("targz: {}: {why}\n", path.display()));
    }
    fs::remove_file(path).unwrap();
}

/// Что лежит в папке — строками, какие пишет `tools/record.py`.
fn listing(root: &Path, start: i64) -> String {
    let (mut rows, mut dirs) = (Vec::new(), vec![root.to_path_buf()]);
    while let Some(dir) = dirs.pop() {
        for path in fs::read_dir(dir).unwrap().map(|entry| entry.unwrap().path()) {
            let about = path.symlink_metadata().unwrap();
            let inside = if about.is_file() { fs::read(&path).unwrap() } else { Vec::new() };
            let sum = inside.iter().fold(0xcbf29ce484222325, |sum, b| (sum ^ *b as u64).wrapping_mul(0x100000001b3));
            // у папки, которой в архиве нет, права и время свои; у ссылок их программа не обещает
            let own = about.is_symlink() || about.mtime() >= start - 1;
            let when = if own { "-".into() } else { format!("{}.{:09}", about.mtime(), about.mtime_nsec()) };
            let mode = about.mode() & if own { 0o170000 } else { 0o170777 };
            let mut name = path.strip_prefix(root).unwrap().as_os_str().as_bytes().to_vec();
            if about.is_symlink() {
                name.extend([b" -> ", path.read_link().unwrap().as_os_str().as_bytes()].concat());
            }
            let name = String::from_utf8(name).unwrap();
            rows.push((name.clone(), format!("{mode:06o} {when} {} {sum:016x} {name}\n", inside.len())));
            if about.is_dir() {
                dirs.push(path);
            }
        }
    }
    rows.sort();
    rows.into_iter().map(|(_, row)| row).collect()
}

#[test]
fn real_archives_as_gnu_tar_unpacks_them() {
    for name in ["github.tar.gz", "npm.tgz", "crates-io.crate", "python.tar.gz", "gnu.tar.gz", "pax.tar.gz"] {
        let (out, start) = (out(&format!("real-{name}")), SystemTime::now().duration_since(UNIX_EPOCH).unwrap());
        // второй раз поверх первого — то же самое
        for _ in 0..2 {
            let done = targz(&["x", &data(name), out.to_str().unwrap()]);
            assert_eq!((done.status.success(), text(&done.stdout), text(&done.stderr)), (true, "", ""), "{name}");
            let want = fs::read_to_string(data(&format!("{name}.txt"))).unwrap();
            assert_eq!(listing(&out, start.as_secs() as i64), want, "{name}");
        }
        fs::remove_dir_all(out).unwrap();
    }
}

#[test]
fn path_that_leads_out_is_skipped_and_said() {
    // несжатый архив: два пустых файла
    let mut archive = Vec::new();
    for name in ["../evil", "good"] {
        let mut block = [0; 512];
        block[..name.len()].copy_from_slice(name.as_bytes());
        let sum: u32 = block.iter().map(|b| *b as u32).sum::<u32>() + 8 * b' ' as u32;
        block[148..156].copy_from_slice(format!("{sum:06o}\0 ").as_bytes());
        archive.extend(block);
    }
    let out = out("skipped");
    fs::create_dir(&out).unwrap();
    fs::write(out.join("a.tar"), archive).unwrap();
    let done = targz(&["x", out.join("a.tar").to_str().unwrap(), out.join("in").to_str().unwrap()]);
    assert_eq!((done.status.success(), text(&done.stdout)), (true, "пропущено записей с путём наружу: 1\n"));
    assert!(out.join("in/good").exists() && !out.join("evil").exists());
    fs::remove_dir_all(out).unwrap();
}

#[test]
fn full_disk_is_said() {
    for args in [vec!["--help"], vec!["--version"], vec!["t", &data("npm.tgz")]] {
        let full = fs::File::options().write(true).open("/dev/full").unwrap();
        let done = Command::new(env!("CARGO_BIN_EXE_targz")).args(args).stdout(full).output().unwrap();
        assert_eq!((done.status.success(), text(&done.stderr)), (false, "targz: No space left on device (os error 28)\n"));
    }
}

#[test]
fn no_more_than_a_gibibyte() {
    assert_eq!(targz::cli::LIMIT, 1024 * 1024 * 1024);
}

#[test]
fn says_what_it_is() {
    assert!(text(&targz(&["--help"]).stdout).contains("targz x АРХИВ ПАПКА"));
    assert_eq!(text(&targz(&["--version"]).stdout), "targz 0.1.0: gzip tarwalk unpack\n");
    assert!(!targz(&["нет"]).status.success());
}
