use kit::args::*;
use std::process::Command;

/// util-linux getopt is glibc getopt_long; it is given the same options
fn judge(plus: bool, argv: &[String]) -> Result<String, String> {
    let short = format!("{}ab:c::vq:", if plus { "+" } else { "" });
    let o = Command::new("getopt")
        .env("LC_ALL", "C")
        .args(["-n", "p", "-o", &short, "-l", "all,beta:,color::,al-one,verbose,quiet:", "--"])
        .args(argv)
        .output()
        .unwrap();
    let text = |b: Vec<u8>| String::from_utf8(b).unwrap().trim_end().to_string();
    if o.status.success() { Ok(text(o.stdout)) } else { Err(text(o.stderr).lines().next().unwrap()[3..].to_string()) }
}

fn ours(plus: bool, argv: &[String]) -> Result<String, String> {
    let spec = format!("{}a b= c=? v q= all beta= color=? al-one verbose quiet=", if plus { "+ " } else { "" });
    let a = parse(&spec, argv)?;
    let mut s = String::new();
    for (n, v) in &a.opts {
        let dash = if n.len() == 1 { "-" } else { "--" };
        s += &format!(" {dash}{n}");
        // getopt prints an empty '' for a missing optional value
        if v.is_some() || n == "c" || n == "color" {
            s += &format!(" '{}'", v.clone().unwrap_or_default());
        }
    }
    s += " --";
    for o in &a.operands {
        s += &format!(" '{o}'");
    }
    Ok(s.trim_end().to_string())
}

#[test]
fn against_getopt() {
    let words = [
        "-a", "-b", "-bX", "-ab", "-c", "-cZ", "-va", "-z", "-az", "-q", "--", "-", "x", "", "--all", "--al", "--a",
        "--al-one", "--beta", "--beta=1", "--beta=", "--be", "--color", "--col=on", "--verbose=1", "--v", "--quiet",
        "--nope", "--nope=3", "--all=2", "7",
    ];
    let mut cases: Vec<(bool, Vec<String>)> = words.iter().map(|w| (false, vec![w.to_string()])).collect();
    let mut r: u64 = 1;
    for i in 0..250 {
        let mut next = || {
            r = r.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            words[(r >> 33) as usize % words.len()].to_string()
        };
        let n = 2 + i % 3;
        cases.push((i % 5 == 0, (0..n).map(|_| next()).collect()));
    }
    for w in [["x", "-a"], ["-b", "--"], ["--beta", "-a"], ["-c", "v"]] {
        cases.push((true, w.map(String::from).to_vec()));
        cases.push((false, w.map(String::from).to_vec()));
    }
    // glibc prints the canonical long name in the "is ambiguous" list and in value errors
    for (plus, c) in &cases {
        assert_eq!(ours(*plus, c), judge(*plus, c), "{plus} {c:?}");
    }
}

#[test]
fn names_and_accessors() {
    let v: Vec<String> = ["-e1", "--expr=2", "-n", "-x"].map(String::from).to_vec();
    let a = parse("e|expr= n|number x", &v).unwrap();
    assert_eq!(a.all("expr").collect::<Vec<_>>(), ["1", "2"]);
    assert_eq!(a.get("expr"), Some("2"));
    assert!(a.has("number") && a.has("x") && !a.has("n") && !a.has("e"));
    assert_eq!(a.get("number"), None);
}
