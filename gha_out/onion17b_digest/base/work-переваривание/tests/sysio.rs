use kit::sysio::*;
use std::io::{Read, Write};
use std::process::{Command, Stdio};

/// run in a child process, which `Out` may end
#[test]
fn child() {
    let Ok(mode) = std::env::var("KIT_SYSIO") else { return };
    let mut o = Out::new("cat");
    match mode.as_str() {
        "cat" => {
            for name in std::env::var("KIT_NAMES").unwrap().split(',') {
                match read_input(name) {
                    Ok(d) => o.write_all(&d).unwrap(),
                    Err(e) => o.warn(&e),
                }
            }
            o.finish()
        }
        "many" => loop {
            writeln!(o, "y").unwrap();
        },
        "status" => {
            o.status = 3;
            o.warn("x");
            write!(o, "kept").unwrap();
            o.finish()
        }
        _ => {
            // point stdout at a full device only now: the test harness needs it before
            unsafe extern "C" {
                fn dup2(from: i32, to: i32) -> i32;
            }
            let full = std::fs::File::options().write(true).open("/dev/full").unwrap();
            assert_eq!(unsafe { dup2(std::os::fd::AsRawFd::as_raw_fd(&full), 1) }, 1);
            write!(o, "data").unwrap();
            o.finish()
        }
    }
}

fn me(mode: &str, names: &str) -> Command {
    let mut c = Command::new(std::env::current_exe().unwrap());
    c.args(["child", "--exact", "--nocapture", "-q"]).env("KIT_SYSIO", mode).env("KIT_NAMES", names);
    c
}

#[test]
fn against_cat() {
    let dir = std::env::temp_dir().join(format!("kit_sysio_{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(dir.join("f"), "one\ntwo").unwrap();
    let names = ["f", "nonex", ".", "-", "f/x", "f"];
    let run = |mut c: Command| {
        let mut child = c.current_dir(&dir).env("LC_ALL", "C").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(b"<in>").unwrap();
        child.wait_with_output().unwrap()
    };
    let mut cat = Command::new("cat");
    cat.args(names);
    let want = run(cat);
    let got = run(me("cat", &names.join(",")));
    let text = String::from_utf8(got.stdout).unwrap();
    // the test harness writes its own heading first
    assert!(text.ends_with(std::str::from_utf8(&want.stdout).unwrap()), "{text:?}");
    assert_eq!(String::from_utf8_lossy(&got.stderr), String::from_utf8_lossy(&want.stderr));
    assert_eq!(got.status.code(), want.status.code());
    std::fs::remove_dir_all(dir).unwrap();
}

#[test]
fn write_failures() {
    let mut c = me("many", "").stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
    let mut out = c.stdout.take().unwrap();
    out.read_exact(&mut [0; 100]).unwrap();
    drop(out);
    let o = c.wait_with_output().unwrap();
    assert_eq!((o.status.code(), &o.stderr[..]), (Some(0), &b""[..]));

    let full = std::fs::File::options().write(true).open("/dev/full").unwrap();
    let want = Command::new("cat").env("LC_ALL", "C").arg("/etc/hostname").arg("/etc/passwd").stdout(full.try_clone().unwrap()).output().unwrap();
    let got = me("full", "").output().unwrap();
    let err = String::from_utf8_lossy(&got.stderr).to_string();
    assert!(err.contains(String::from_utf8_lossy(&want.stderr).as_ref()), "{err}");
    assert_eq!(got.status.code(), want.status.code());

    let got = me("status", "").output().unwrap();
    assert_eq!(got.status.code(), Some(3));
    assert_eq!(got.stderr, b"cat: x\n");
    assert!(got.stdout.ends_with(b"kept"));
}

#[test]
fn splitting_like_wc_and_head() {
    for data in ["", "a", "a\n", "\n\n", "a\n\nb", "x;y;"] {
        for sep in [b'\n', b';'] {
            let o = Command::new("perl")
                .args(["-e", "$/ = chr shift; binmode STDIN; my $d = shift; open my $h, '<', \\$d; while (<$h>) { chomp; print \"[$_]\" }"])
                .args([sep.to_string().as_str(), data])
                .output()
                .unwrap();
            let got: String = lines(data.as_bytes(), sep).map(|l| format!("[{}]", std::str::from_utf8(l).unwrap())).collect();
            assert_eq!(got.as_bytes(), o.stdout, "{data:?}");
        }
    }
}
