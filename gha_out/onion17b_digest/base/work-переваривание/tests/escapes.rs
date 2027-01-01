use kit::escapes::*;
use std::ffi::OsStr;
use std::os::unix::ffi::OsStrExt;
use std::process::Command;

fn run(program: &str, args: &[&[u8]]) -> std::process::Output {
    Command::new(program).env("LC_ALL", "C.UTF-8").args(args.iter().map(|a| OsStr::from_bytes(a))).output().unwrap()
}

#[test]
fn against_coreutils() {
    let mut inputs: Vec<String> = (b'!'..=b'~').map(|c| format!("<\\{}>", c as char)).collect();
    for tail in [
        "x41", "x4", "xfF1", "x", "xg", "0101", "01012", "0", "00", "08", "101", "1011", "7", "18", "400", "u00e9", "u20ACx",
        "U0001F600", "u00e", "uzzzz", "t\\n", "\\n", "c tail", "",
    ] {
        inputs.push(format!("ab\\{tail}"));
        inputs.push(format!("\\{tail}\\{tail}z"));
    }
    inputs.push("plain é text".into());
    for s in &inputs {
        let b = s.as_bytes();
        let o = run("/usr/bin/echo", &[b"-ne", b]);
        assert_eq!(decode(b, Mode::Echo).0, o.stdout, "echo {s:?}");
        let o = run("/usr/bin/printf", &[b"%b", b]);
        if o.status.success() {
            assert_eq!(decode(b, Mode::PrintfB).0, o.stdout, "%b {s:?}");
        }
        let o = run("/usr/bin/printf", &[b]);
        if o.status.success() && !s.contains('%') {
            assert_eq!(decode(b, Mode::Format).0, o.stdout, "format {s:?}");
        }
    }
}

#[test]
fn cut_flag() {
    for m in [Mode::Echo, Mode::PrintfB, Mode::Format] {
        assert_eq!(decode(br"a\cb", m), (b"a".to_vec(), true));
        assert_eq!(decode(br"a\qb\", m), (br"a\qb\".to_vec(), false));
    }
}
