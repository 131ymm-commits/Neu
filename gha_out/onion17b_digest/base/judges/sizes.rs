use kit::sizes::*;
use std::process::Command;

#[test]
fn against_numfmt() {
    let mut values = vec![0u64, 1, 9, 10, 999, 1000, 1001, 1023, 1024, 1025];
    for base in [1000u64, 1024] {
        let mut d = base;
        for _ in 0..5 {
            for m in [1, 2, 10, base - 1, base] {
                let v = d.saturating_mul(m);
                values.extend([v - 1, v, v + 1, v + d / 20, v + d / 20 - 1, v + d / 20 + 1, v + d / 2, v - d / 2, v - d / 2 - 1]);
            }
            values.extend([d * 995 / 100, d * 9949 / 1000, d * 155 / 100, d * 999 + d / 2]);
            d *= base;
        }
    }
    // numfmt works in long double, which is exact only this far
    values.retain(|&v| v < 1 << 52);
    for (unit, uname) in [(Unit::Iec, "iec"), (Unit::IecI, "iec-i"), (Unit::Si, "si")] {
        for (round, rname) in [(Round::Up, "from-zero"), (Round::Down, "towards-zero"), (Round::Nearest, "nearest")] {
            let o = Command::new("numfmt").arg(format!("--to={uname}")).arg(format!("--round={rname}")).args(values.iter().map(u64::to_string)).output().unwrap();
            let want = String::from_utf8(o.stdout).unwrap();
            assert_eq!(want.lines().count(), values.len());
            for (&v, w) in values.iter().zip(want.lines()) {
                let w = if uname == "si" { w.replace('K', "k") } else { w.to_string() };
                assert_eq!(human(v, unit, round), w, "{v} {uname} {rname}");
            }
        }
    }
    assert_eq!(human(u64::MAX, Unit::Iec, Round::Up), "16E");
}

#[test]
fn suffixes_against_head() {
    let head = |s: &str| {
        let o = Command::new("head").args(["-c", s, "/dev/zero"]).output().unwrap();
        o.status.success().then_some(o.stdout.len() as u64)
    };
    for s in ["0", "7", "2b", "3K", "3k", "3KiB", "3KB", "3kB", "2M", "2MB", "2MiB", "", "K1", "1Kx", "1bB", "1X", "1iB", "1Ki", "x"] {
        // head also takes a bare suffix and "m"; those are left out
        assert_eq!(parse(s), head(s), "{s:?}");
    }
    for (i, c) in "KMGTPE".chars().enumerate() {
        assert_eq!(parse(&format!("3{c}")), Some(3 << (10 * (i + 1))));
        assert_eq!(parse(&format!("3{c}B")), Some(3 * 1000u64.pow(i as u32 + 1)));
    }
    assert_eq!(parse("16E"), None);
    assert_eq!(parse("99999999999999999999"), None);
}
