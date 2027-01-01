use kit::ranges::*;
use std::process::Command;

const LINE: &str = "abcdefghijklmnop";

fn render(r: &Ranges) -> String {
    let parts: Vec<&str> = r.iter().filter(|p| p.0 <= LINE.len()).map(|(a, b)| &LINE[a - 1..b.min(LINE.len())]).collect();
    parts.join(":") + "\n"
}

#[test]
fn against_cut() {
    let items = ["1", "2", "3", "5", "9", "16", "20", "1-", "7-", "-1", "-4", "2-4", "4-6", "5-5", "3-12", "10-11", "0", "-", "4-2", "x", "", "+3", "1-2-3", "99999999999999999999"];
    let mut lists: Vec<String> = items.iter().map(|s| s.to_string()).collect();
    for a in items {
        for b in &items[..16] {
            lists.push(format!("{a},{b}"));
        }
    }
    lists.extend(["1,3,5", "7-,2-3,3-4", "1 3", "-2,3-4,5-", "2-9,3,4-5"].map(String::from));
    let dir = std::env::temp_dir().join(format!("kit_ranges_{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(dir.join("f"), format!("{LINE}\n")).unwrap();
    for (i, l) in lists.iter().enumerate() {
        let comp = i % 2 == 1;
        let mut c = Command::new("cut");
        c.arg(format!("-b{l}")).arg("--output-delimiter=:").arg(dir.join("f"));
        if comp {
            c.arg("--complement");
        }
        let o = c.output().unwrap();
        match parse(l) {
            Err(_) => assert!(!o.status.success(), "cut accepts {l:?}"),
            Ok(r) => {
                assert!(o.status.success(), "cut rejects {l:?}");
                let shown = if comp { r.complement() } else { r.clone() };
                assert_eq!(render(&shown), String::from_utf8_lossy(&o.stdout), "{l:?} {comp}");
                for n in 1..=LINE.len() {
                    assert_eq!(r.contains(n), r.iter().any(|p| (p.0..=p.1).contains(&n)), "{l:?} {n}");
                    assert_eq!(r.contains(n), !r.complement().contains(n), "{l:?} {n}");
                }
            }
        }
    }
    std::fs::remove_dir_all(dir).unwrap();
}
