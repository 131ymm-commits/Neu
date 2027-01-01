use kit::cfmt::*;
use std::io::Write;
use std::process::{Command, Stdio};

fn python(script: &str, input: String) -> Vec<String> {
    let mut c = Command::new("python3").args(["-c", script]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    let mut w = c.stdin.take().unwrap();
    let t = std::thread::spawn(move || w.write_all(input.as_bytes()).unwrap());
    let o = c.wait_with_output().unwrap();
    t.join().unwrap();
    String::from_utf8(o.stdout).unwrap().lines().map(String::from).collect()
}

fn floats() -> Vec<f64> {
    let mut v = vec![0.0, -0.0, 1.0, -1.5, 0.5, 2.5, 100.0, 0.0001, 0.00001, 9.9999999, 999999.5, 1e6, 1e15, 1e16, 1e17,
        123456789012345678.0, 1.5e-7, 5e-324, 1.7976931348623157e308, f64::INFINITY, f64::NEG_INFINITY, f64::NAN, 0.1, -0.000123456];
    let mut r: u64 = 7;
    for _ in 0..40 {
        r = r.wrapping_mul(6364136223846793005).wrapping_add(1);
        v.push((r >> 40) as f64 * 10f64.powi((r % 30) as i32 - 18));
        v.push(f64::from_bits(r));
    }
    v
}

#[test]
fn floats_against_python() {
    let mut lines = String::new();
    let mut got = Vec::new();
    let mut names = Vec::new();
    for x in floats() {
        for flags in ["", "-", "+", " ", "#", "0", "-0", "+#0"] {
            for (w, p) in [("", ""), ("14", ""), ("", ".0"), ("12", ".3"), ("", ".17")] {
                for c in ["f", "F", "e", "E", "g", "G"] {
                    if c == "f" && x.abs() > 1e30 && x.is_finite() {
                        continue;
                    }
                    if !flags.is_empty() && !matches!(w, "14" | "12") && flags != "#" {
                        continue;
                    }
                    let f = format!("%{flags}{w}{p}{c}");
                    // python zero-pads inf and nan, C does not (see against_printf)
                    if !x.is_finite() && flags.contains('0') {
                        continue;
                    }
                    lines += &format!("{f}\t{}\n", repr(x));
                    got.push(String::from_utf8(format(&f, &[Val::Float(x)]).unwrap()).unwrap());
                    names.push((f, x));
                }
            }
        }
    }
    let want = python("import sys\nfor l in sys.stdin:\n f,x=l[:-1].split('\\t'); print(f % float(x))", lines);
    assert_eq!(want.len(), got.len());
    for i in 0..got.len() {
        assert_eq!(got[i], want[i], "{:?}", names[i]);
    }
}

#[test]
fn repr_and_g_against_python() {
    let v = floats();
    let lines: String = v.iter().map(|x| format!("{:016x}\n", x.to_bits())).collect();
    let want = python(
        "import sys,struct\nfor l in sys.stdin:\n x=struct.unpack('>d',bytes.fromhex(l.strip()))[0]\n print(repr(x)); print('%g' % x); print('%.10g' % x)",
        lines,
    );
    for (i, &x) in v.iter().enumerate() {
        assert_eq!([repr(x), g(x, 6), g(x, 10)], want[3 * i..3 * i + 3]);
    }
}

/// coreutils printf is C printf for integers and strings
#[test]
fn against_printf() {
    let mut formats = Vec::new();
    for flags in ["", "-", "+", " ", "#", "0", "-0", "0+", "#0"] {
        for wp in ["", "1", "7", ".0", ".3", "8.3", "2.5", "*", ".*", "*.*"] {
            for c in ["d", "i", "u", "o", "x", "X", "s", "c", "ld", "llu"] {
                let signed = c.ends_with('d') || c.ends_with('i');
                if (flags.contains('#') && !"oxX".contains(c)) || (!signed && (flags.contains('+') || flags.contains(' '))) {
                    continue;
                }
                if (c == "s" || c == "c") && (flags.contains('0') || (c == "c" && wp.contains('.'))) {
                    continue;
                }
                formats.push((format!("[%{flags}{wp}{c}]%%"), wp.matches('*').count()));
            }
        }
    }
    let values: [i64; 6] = [0, 5, -5, 64, 123456, -9000000000];
    for (k, (f, stars)) in formats.iter().enumerate() {
        let n = values[k % 6];
        let s = ["", "a", "hello world"][k % 3];
        let string = f.contains("s]") || f.contains("c]");
        let widths: Vec<i64> = (0..*stars).map(|j| [6, -6, -1, 2][(k / 6 + j) % 4]).collect();
        let mut args: Vec<String> = widths.iter().map(|w| w.to_string()).collect();
        let mut vals: Vec<Val> = widths.iter().map(|&w| Val::Int(w.into())).collect();
        args.push(if string { s.to_string() } else { n.to_string() });
        vals.push(if string { Val::Str(s.as_bytes()) } else { Val::Int(n.into()) });
        let o = Command::new("/usr/bin/printf").arg(f).args(&args).output().unwrap();
        if o.status.success() && !(f.contains("c]") && s.is_empty()) {
            assert_eq!(String::from_utf8_lossy(&format(f, &vals).unwrap()), String::from_utf8_lossy(&o.stdout), "{f} {args:?}");
        }
    }
}

#[test]
fn odd_arguments() {
    for (fm, x) in [("%08f|", f64::INFINITY), ("%+010.2E|", f64::NEG_INFINITY), ("%-7g|", f64::INFINITY), ("%06G|", f64::INFINITY)] {
        let o = Command::new("/usr/bin/printf").args([fm, &format!("{x}")]).output().unwrap();
        assert_eq!(format(fm, &[Val::Float(x)]).unwrap(), o.stdout, "{fm}");
    }
    let f = |f: &str, a: &[Val]| String::from_utf8(format(f, a).unwrap()).unwrap();
    assert_eq!(f("%d|%s|%c|", &[]), "0|||");
    // what awk and python would do with a value of the other kind
    assert_eq!(f("%d %s %s %.1f %c", &[Val::Float(3.9), Val::Int(-2), Val::Float(2.0), Val::Int(4), Val::Int(65)]), "3 -2 2.0 4.0 A");
    assert_eq!(f("%x", &[Val::Str(b" 255 ")]), "ff");
    assert!(format("%y", &[]).is_err());
    assert!(format("abc%", &[]).is_err());
}
