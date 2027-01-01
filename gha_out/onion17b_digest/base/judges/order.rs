use kit::order::*;
use std::cmp::Ordering;
use std::io::Write;
use std::process::{Command, Stdio};

fn check(flag: &str, f: fn(&[u8], &[u8]) -> Ordering, fixed: &[&str], parts: &[&str]) {
    let mut items: Vec<String> = fixed.iter().map(|s| s.to_string()).collect();
    let mut r: u64 = 17;
    for i in 0..2500 {
        let mut s = String::new();
        for _ in 0..1 + i % 6 {
            r = r.wrapping_mul(6364136223846793005).wrapping_add(1);
            s += parts[(r >> 40) as usize % parts.len()];
        }
        items.push(s);
    }
    let mut c = Command::new("sort").env("LC_ALL", "C").args(["-s", flag]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    let mut w = c.stdin.take().unwrap();
    let input = items.join("\n") + "\n";
    let t = std::thread::spawn(move || w.write_all(input.as_bytes()).unwrap());
    let o = c.wait_with_output().unwrap();
    t.join().unwrap();
    let want = String::from_utf8(o.stdout).unwrap();
    items.sort_by(|a, b| f(a.as_bytes(), b.as_bytes()));
    for (i, (a, b)) in items.iter().zip(want.lines()).enumerate() {
        assert_eq!(a, b, "{flag} item {i}");
    }
}

#[test]
fn numbers() {
    let fixed = ["", "0", "-0", "0.0", "-", ".5", "-.5", "x", "007", "7.000", "123456789012345678901234567890", "123456789012345678901234567891"];
    check("-n", numeric, &fixed, &["0", "1", "5", "9", "00", ".", "-", " ", "\t", "+", "e", "x"]);
}

#[test]
fn human_sizes() {
    let fixed = ["", "0", "0K", "1", "1023", "1K", "1k", "1m", "1M", "2G", "-1K", "-1M", "-5", "1T", "1P", "1E", "1.5K", "x", "K"];
    check("-h", human, &fixed, &["0", "1", "5", "9", ".", "-", " ", "K", "k", "M", "m", "G", "g", "x"]);
}

#[test]
fn versions() {
    let fixed = ["", ".", "..", ".a", ".9", "a", "a~", "a~1", "a1", "a01", "a.txt", "a.tar.gz", "a-1.tar.gz", "a-1.10.tar.gz", "a.b~", "a.1", "abc", "a+", "1.0", "1.0~rc1"];
    check("-V", version, &fixed, &["a", "b", "Z", "0", "1", "9", "10", "00", ".", "~", "-", "+", "_", ".tar", ".z"]);
}
