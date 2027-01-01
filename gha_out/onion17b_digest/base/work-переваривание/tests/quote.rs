use kit::quote::*;
use std::ffi::OsStr;
use std::os::unix::ffi::OsStrExt;
use std::process::Command;

fn run(program: &str, args: &[&str], name: &[u8], dir: &std::path::Path) -> String {
    let o = Command::new(program).env("LC_ALL", "C.UTF-8").args(args).arg(OsStr::from_bytes(name)).current_dir(dir).output().unwrap();
    String::from_utf8(o.stdout).unwrap()
}

#[test]
fn against_ls_and_printf() {
    let dir = std::env::temp_dir().join(format!("kit_quote_{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let mut names: Vec<Vec<u8>> = Vec::new();
    for b in (1u8..128).filter(|&b| b != b'/') {
        let ch = b as char;
        for n in [format!("{ch}"), format!("{ch}b"), format!("a{ch}"), format!("a'{ch}"), format!("{ch}'")] {
            if n != "." && n != ".." {
                names.push(n.into_bytes());
            }
        }
    }
    let parts: [&[u8]; 14] = [b"a", b" ", b"'", b"\n", b"\x01", b"\xff", "é".as_bytes(), "’".as_bytes(), b"\\", b"\"", b"{", b"#", "\u{85}".as_bytes(), b"\x7f"];
    let mut r: u64 = 3;
    for i in 0..200 {
        let mut n = Vec::new();
        for _ in 0..1 + i % 5 {
            r = r.wrapping_mul(6364136223846793005).wrapping_add(1);
            n.extend_from_slice(parts[(r >> 40) as usize % parts.len()]);
        }
        names.push(n);
    }
    // one printf and one ls per style take all names at once
    for n in &names {
        std::fs::write(dir.join(OsStr::from_bytes(n)), "").unwrap();
    }
    names.sort();
    names.dedup();
    let args: Vec<&OsStr> = names.iter().map(|n| OsStr::from_bytes(n)).collect();
    let o = Command::new("/usr/bin/printf").env("LC_ALL", "C.UTF-8").arg("%q\\n").args(&args).output().unwrap();
    let got: String = names.iter().map(|n| needed(n) + "\n").collect();
    for (a, b) in got.lines().zip(String::from_utf8(o.stdout).unwrap().lines()) {
        assert_eq!(a, b);
    }
    for (style, f) in [("shell-escape-always", always as fn(&[u8]) -> String), ("c", c), ("locale", locale)] {
        let o = Command::new("ls")
            .env("LC_ALL", "C.UTF-8")
            .args(["-1dU", &format!("--quoting-style={style}"), "--"])
            .args(&args)
            .current_dir(&dir)
            .output()
            .unwrap();
        let want = String::from_utf8(o.stdout).unwrap();
        assert_eq!(want.lines().count(), names.len(), "{style}");
        for (n, w) in names.iter().zip(want.lines()) {
            assert_eq!(f(n), w, "{style} {n:?}");
        }
    }
    assert_eq!(run("/usr/bin/printf", &["%q"], b"", &dir), needed(b""));
    std::fs::remove_dir_all(dir).unwrap();
}
