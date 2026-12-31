use std::io::{Read, Write};

#[derive(Clone)]
enum Node { Byte(u8), Any, Set(Box<[bool; 256]>), Bol, Eol, Alt(Vec<Vec<Node>>), Rep(Box<Node>, usize, usize) }

fn is_word(b: u8) -> bool { b.is_ascii_alphanumeric() || b == b'_' }

fn parse_alt(p: &[u8], i: &mut usize, depth: usize) -> Result<Vec<Vec<Node>>, String> {
    let mut alts = vec![];
    let mut seq: Vec<Node> = vec![];
    loop {
        if *i >= p.len() { break; }
        if p[*i] == b'\\' && *i + 1 < p.len() && p[*i + 1] == b'|' { *i += 2; alts.push(std::mem::take(&mut seq)); continue; }
        if p[*i] == b'\\' && *i + 1 < p.len() && p[*i + 1] == b')' {
            if depth == 0 { return Err("Unmatched ) or \\)".into()); }
            break;
        }
        let c = p[*i];
        let mut atom: Option<Node>;
        *i += 1;
        match c {
            b'\\' => {
                if *i >= p.len() { return Err("Trailing backslash".into()); }
                let d = p[*i];
                *i += 1;
                atom = Some(match d {
                    b'(' => {
                        let inner = parse_alt(p, i, depth + 1)?;
                        if *i + 1 < p.len() && p[*i] == b'\\' && p[*i + 1] == b')' { *i += 2; } else { return Err("Unmatched ( or \\(".into()); }
                        Node::Alt(inner)
                    }
                    b'w' | b'W' => {
                        let mut s = Box::new([false; 256]);
                        for x in 0..256 { s[x] = is_word(x as u8) == (d == b'w'); }
                        Node::Set(s)
                    }
                    b'n' => Node::Byte(b'\n'),
                    b't' => Node::Byte(b'\t'),
                    _ => Node::Byte(d),
                });
            }
            b'[' => atom = Some(parse_set(p, i)?),
            b'.' => atom = Some(Node::Any),
            b'^' if seq.is_empty() => atom = Some(Node::Bol),
            b'$' if *i >= p.len() || (*i + 1 < p.len() && p[*i] == b'\\' && (p[*i + 1] == b')' || p[*i + 1] == b'|')) => atom = Some(Node::Eol),
            b'*' | b'+' | b'?' if !seq.is_empty() && !matches!(seq.last(), Some(Node::Bol)) => {
                let last = seq.pop().unwrap();
                let (mn, mx) = match c { b'*' => (0, usize::MAX), b'+' => (1, usize::MAX), _ => (0, 1) };
                seq.push(Node::Rep(Box::new(last), mn, mx));
                continue;
            }
            _ => atom = Some(Node::Byte(c)),
        }
        seq.push(atom.take().unwrap());
    }
    alts.push(seq);
    Ok(alts)
}

fn parse_set(p: &[u8], i: &mut usize) -> Result<Node, String> {
    let err = || "Unmatched [, [^, [:, [., or [=".to_string();
    let mut s = Box::new([false; 256]);
    let mut neg = false;
    if *i < p.len() && p[*i] == b'^' { neg = true; *i += 1; }
    let mut first = true;
    loop {
        if *i >= p.len() { return Err(err()); }
        let c = p[*i];
        if c == b']' && !first { *i += 1; break; }
        first = false;
        if c == b'[' && *i + 1 < p.len() && p[*i + 1] == b':' {
            let rest = &p[*i + 2..];
            let end = rest.windows(2).position(|w| w == b":]").ok_or_else(err)?;
            let name = std::str::from_utf8(&rest[..end]).unwrap_or("");
            for x in 0..256u32 {
                let b = x as u8;
                let m = match name {
                    "alpha" => b.is_ascii_alphabetic(), "digit" => b.is_ascii_digit(),
                    "alnum" => b.is_ascii_alphanumeric(), "upper" => b.is_ascii_uppercase(),
                    "lower" => b.is_ascii_lowercase(), "space" => b.is_ascii_whitespace() || b == 11,
                    "blank" => b == b' ' || b == b'\t', "punct" => b.is_ascii_punctuation(),
                    "print" => (32..127).contains(&b), "graph" => (33..127).contains(&b),
                    "cntrl" => b.is_ascii_control(), "xdigit" => b.is_ascii_hexdigit(),
                    _ => false,
                };
                if m { s[x as usize] = true; }
            }
            *i += 2 + end + 2;
            continue;
        }
        *i += 1;
        if *i + 1 < p.len() && p[*i] == b'-' && p[*i + 1] != b']' {
            let hi = p[*i + 1];
            for x in c..=hi { s[x as usize] = true; }
            *i += 2;
        } else {
            s[c as usize] = true;
        }
    }
    if neg { for x in s.iter_mut() { *x = !*x; } }
    Ok(Node::Set(s))
}

fn compile(p: &[u8]) -> Result<Vec<Node>, String> {
    let mut i = 0;
    let alts = parse_alt(p, &mut i, 0)?;
    if i < p.len() { return Err("Unmatched ) or \\)".into()); }
    Ok(vec![Node::Alt(alts)])
}

fn m(nodes: &[Node], pos: usize, t: &[u8], k: &mut dyn FnMut(usize) -> bool) -> bool {
    let Some((first, rest)) = nodes.split_first() else { return k(pos) };
    match first {
        Node::Byte(b) => pos < t.len() && t[pos] == *b && m(rest, pos + 1, t, k),
        Node::Any => pos < t.len() && m(rest, pos + 1, t, k),
        Node::Set(s) => pos < t.len() && s[t[pos] as usize] && m(rest, pos + 1, t, k),
        Node::Bol => pos == 0 && m(rest, pos, t, k),
        Node::Eol => pos == t.len() && m(rest, pos, t, k),
        Node::Alt(alts) => alts.iter().any(|a| m(a, pos, t, &mut |p| m(rest, p, t, k))),
        Node::Rep(n, mn, mx) => rep(n, *mn, *mx, 0, pos, rest, t, k),
    }
}

fn rep(n: &Node, mn: usize, mx: usize, count: usize, pos: usize, rest: &[Node], t: &[u8], k: &mut dyn FnMut(usize) -> bool) -> bool {
    if count < mx {
        let one = std::slice::from_ref(n);
        if m(one, pos, t, &mut |p| {
            if p == pos { count + 1 >= mn && m(rest, p, t, k) } else { rep(n, mn, mx, count + 1, p, rest, t, k) }
        }) { return true; }
    }
    count >= mn && m(rest, pos, t, k)
}

/// first non-empty match at or after `from`
fn find_nonempty(re: &[Node], t: &[u8], from: usize) -> Option<(usize, usize)> {
    let mut s = from;
    while s <= t.len() {
        let mut end = None;
        if m(re, s, t, &mut |p| { end = Some(p); true }) {
            let e = end.unwrap();
            if e > s { return Some((s, e)); }
        }
        s += 1;
    }
    None
}

fn is_ws(b: u8) -> bool { matches!(b, b' ' | b'\t' | b'\n' | 11 | 12 | b'\r') }

fn unescape(s: &str) -> Vec<u8> {
    let b = s.as_bytes();
    let mut out = vec![];
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'\\' && i + 1 < b.len() {
            let c = match b[i + 1] {
                b'a' => 7, b'b' => 8, b'f' => 12, b'n' => b'\n', b'r' => b'\r', b't' => b'\t', b'v' => 11,
                c => { out.push(b'\\'); c }
            };
            out.push(c);
            i += 2;
        } else { out.push(b[i]); i += 1; }
    }
    out
}

fn strerr(e: &std::io::Error) -> String {
    match e.raw_os_error() {
        Some(2) => "No such file or directory".into(),
        Some(13) => "Permission denied".into(),
        Some(21) => "Is a directory".into(),
        _ => {
            let s = e.to_string();
            match s.find(" (os error") { Some(p) => s[..p].to_string(), None => s }
        }
    }
}

fn read_file(name: &str) -> Result<Vec<u8>, String> {
    let mut buf = vec![];
    if name == "-" {
        std::io::stdin().read_to_end(&mut buf).map_err(|e| format!("{}: {}", name, strerr(&e)))?;
    } else {
        let mut f = std::fs::File::open(name).map_err(|e| format!("{}: {}", name, strerr(&e)))?;
        f.read_to_end(&mut buf).map_err(|e| format!("{}: {}", name, strerr(&e)))?;
    }
    Ok(buf)
}

#[derive(PartialEq, Clone, Copy)]
enum Fmt { Plain, Roff, Tex }

struct Cfg {
    gnu: bool, auto_ref: bool, input_ref: bool, right_ref: bool, fold: bool,
    width: i64, gap: i64, flag: Vec<u8>, macro_name: String, fmt: Fmt, fmt_set: bool,
    sent: Option<String>, word: Option<String>,
    brk: Option<Vec<u8>>, ignore: Option<String>, only: Option<String>,
}

fn die(msg: &str) -> ! { eprintln!("ptx: {}", msg); std::process::exit(1) }
fn usage_fail() -> ! { eprintln!("Try 'ptx --help' for more information."); std::process::exit(1) }

fn help_text() -> String {
    let mut s = String::new();
    s += "Usage: ptx [OPTION]... [INPUT]...   (without -G)\n  or:  ptx -G [OPTION]... [INPUT [OUTPUT]]\n";
    s += "Output a permuted index, including context, of the words in the input files.\n\n";
    s += "Mandatory arguments to long options are mandatory for short options too.\n";
    s += "  -A, --auto-reference           output automatically generated references\n";
    s += "  -G, --traditional              behave more like System V 'ptx'\n";
    s += "  -F, --flag-truncation=STRING   use STRING for flagging line truncations.\n                                 The default is '/'\n";
    s += "  -M, --macro-name=STRING        macro name to use instead of 'xx'\n";
    s += "  -O, --format=roff              generate output as roff directives\n";
    s += "  -R, --right-side-refs          put references at right, not counted in -w\n";
    s += "  -S, --sentence-regexp=REGEXP   for end of lines or end of sentences\n";
    s += "  -T, --format=tex               generate output as TeX directives\n";
    s += "  -W, --word-regexp=REGEXP       use REGEXP to match each keyword\n";
    s += "  -b, --break-file=FILE          word break characters in this FILE\n";
    s += "  -f, --ignore-case              fold lower case to upper case for sorting\n";
    s += "  -g, --gap-size=NUMBER          gap size in columns between output fields\n";
    s += "  -i, --ignore-file=FILE         read ignore word list from FILE\n";
    s += "  -o, --only-file=FILE           read only word list from this FILE\n";
    s += "  -r, --references               first field of each line is a reference\n";
    s += "  -t, --typeset-mode               - not implemented -\n";
    s += "  -w, --width=NUMBER             output width in columns, reference excluded\n";
    s += "\n      --help     display this help and exit\n      --version  output version information and exit\n";
    s += "\nGNU coreutils online help: <https://www.gnu.org/software/coreutils/>\nReport any translation bugs to <https://translationproject.org/team/>\nFull documentation <https://www.gnu.org/software/coreutils/ptx>\nor available locally via: info '(coreutils) ptx invocation'\n";
    s
}

fn version_text() -> String {
    "ptx (GNU coreutils) 9.7\nCopyright (C) 2025 Free Software Foundation, Inc.\nLicense GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.\nThis is free software: you are free to change and redistribute it.\nThere is NO WARRANTY, to the extent permitted by law.\n\nWritten by François Pinard.\n".into()
}

const SHORT: &str = "AF:GM:OS:TW:b:fg:i:o:rRtw:";

const LONGS: &[(&str, bool, char)] = &[
    ("auto-reference", false, 'A'), ("break-file", true, 'b'), ("flag-truncation", true, 'F'),
    ("format", true, '\0'), ("gap-size", true, 'g'), ("help", false, '\x01'), ("ignore-case", false, 'f'),
    ("ignore-file", true, 'i'), ("macro-name", true, 'M'), ("only-file", true, 'o'), ("references", false, 'r'),
    ("right-side-refs", false, 'R'), ("sentence-regexp", true, 'S'), ("traditional", false, 'G'),
    ("typeset-mode", false, 't'), ("version", false, '\x02'), ("width", true, 'w'), ("word-regexp", true, 'W'),
];

fn parse_num(v: &str, what: &str) -> i64 {
    let ok = !v.is_empty() && v.bytes().all(|b| b.is_ascii_digit());
    match v.parse::<i64>() {
        Ok(n) if ok && n <= i32::MAX as i64 => n,
        _ => die(&format!("invalid {}: '{}'", what, v)),
    }
}

fn apply(c: char, val: Option<&str>, cfg: &mut Cfg) {
    let v = val.unwrap_or("");
    match c {
        '\x01' => { print!("{}", help_text()); std::process::exit(0) }
        '\x02' => { print!("{}", version_text()); std::process::exit(0) }
        'A' => cfg.auto_ref = true,
        'f' => cfg.fold = true,
        'G' => cfg.gnu = false,
        'R' => cfg.right_ref = true,
        'r' => cfg.input_ref = true,
        't' => {}
        'O' => { cfg.fmt = Fmt::Roff; cfg.fmt_set = true }
        'T' => { cfg.fmt = Fmt::Tex; cfg.fmt_set = true }
        'b' => cfg.brk = Some(v.as_bytes().to_vec()),
        'i' => cfg.ignore = Some(v.to_string()),
        'o' => cfg.only = Some(v.to_string()),
        'M' => cfg.macro_name = v.to_string(),
        'F' => cfg.flag = unescape(v),
        'S' => cfg.sent = Some(v.to_string()),
        'W' => cfg.word = Some(v.to_string()),
        'g' => cfg.gap = parse_num(v, "gap size argument"),
        'w' => cfg.width = parse_num(v, "line width argument"),
        '\0' => match v {
            "roff" => { cfg.fmt = Fmt::Roff; cfg.fmt_set = true }
            "tex" => { cfg.fmt = Fmt::Tex; cfg.fmt_set = true }
            _ => die(&format!("invalid format: '{}'", v)),
        },
        _ => {}
    }
}

fn parse_args(args: Vec<String>, cfg: &mut Cfg) -> Vec<String> {
    let mut ops = vec![];
    let mut i = 0;
    let mut only = false;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if only || a == "-" || !a.starts_with('-') { ops.push(a); continue; }
        if a == "--" { only = true; continue; }
        if let Some(body) = a.strip_prefix("--") {
            let (name, val) = match body.find('=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_string())),
                None => (body, None),
            };
            let exact: Vec<_> = LONGS.iter().filter(|x| x.0 == name).collect();
            let cands: Vec<_> = if exact.is_empty() { LONGS.iter().filter(|x| x.0.starts_with(name)).collect() } else { exact };
            if cands.is_empty() {
                eprintln!("ptx: unrecognized option '{}'", a);
                usage_fail();
            }
            if cands.len() > 1 {
                eprintln!("ptx: option '{}' is ambiguous", a);
                usage_fail();
            }
            let (lname, takes, c) = *cands[0];
            if takes {
                let value = match val {
                    Some(v) => v,
                    None => {
                        if i < args.len() { i += 1; args[i - 1].clone() } else {
                            eprintln!("ptx: option '--{}' requires an argument", lname);
                            usage_fail();
                        }
                    }
                };
                if c == '\0' { apply('\0', Some(&value), cfg) } else { apply(c, Some(&value), cfg) }
            } else {
                if val.is_some() {
                    eprintln!("ptx: option '--{}' doesn't allow an argument", lname);
                    usage_fail();
                }
                apply(c, None, cfg);
            }
        } else {
            let chars: Vec<char> = a[1..].chars().collect();
            let mut j = 0;
            while j < chars.len() {
                let c = chars[j];
                let pos = SHORT.find(c);
                let Some(p) = pos else {
                    eprintln!("ptx: invalid option -- {}", c);
                    usage_fail();
                };
                if SHORT[p + 1..].starts_with(':') {
                    let value: String = if j + 1 < chars.len() {
                        chars[j + 1..].iter().collect()
                    } else if i < args.len() {
                        i += 1;
                        args[i - 1].clone()
                    } else {
                        eprintln!("ptx: option requires an argument -- {}", c);
                        usage_fail();
                    };
                    apply(c, Some(&value), cfg);
                    break;
                } else {
                    apply(c, None, cfg);
                }
                j += 1;
            }
        }
    }
    ops
}

fn word_set(cfg: &Cfg, brk: &Option<[bool; 256]>) -> [bool; 256] {
    let mut s = [false; 256];
    for x in 0..256usize {
        let b = x as u8;
        s[x] = match brk {
            Some(bk) => !bk[x],
            None => if cfg.gnu { is_word(b) } else { !matches!(b, b' ' | b'\t' | b'\n') },
        };
    }
    s
}

fn split_sentences(buf: &[u8], re: &Option<Vec<Node>>) -> Vec<(usize, usize)> {
    let mut out = vec![];
    let Some(re) = re else {
        if !buf.is_empty() { out.push((0, buf.len())); }
        return out;
    };
    let mut cur = 0;
    while let Some((s, e)) = find_nonempty(re, buf, cur) {
        let cut = (s..e).find(|&p| matches!(buf[p], b' ' | b'\t' | b'\n')).unwrap_or(e);
        out.push((cur, cut));
        cur = e;
    }
    if cur < buf.len() { out.push((cur, buf.len())); }
    out
}

fn conv(b: &[u8]) -> Vec<u8> {
    b.iter().map(|&c| if is_ws(c) { b' ' } else { c }).collect()
}

fn roff_esc(b: &[u8]) -> Vec<u8> {
    let mut o = vec![];
    for &c in b {
        if c == b'"' { o.extend_from_slice(b"\"\""); } else if is_ws(c) { o.push(b' '); } else { o.push(c); }
    }
    o
}

fn tex_esc(b: &[u8]) -> Vec<u8> {
    let mut o = vec![];
    for &c in b {
        match c {
            b'\\' => o.extend_from_slice(b"\\backslash{}"),
            b'$' | b'%' | b'&' | b'#' | b'_' => { o.push(b'\\'); o.push(c) }
            b'{' => o.extend_from_slice(b"\\$\\{\\$"),
            b'}' => o.extend_from_slice(b"\\$\\}\\$"),
            b'^' => o.extend_from_slice(b"^\\{ }"),
            b'~' => o.extend_from_slice(b"~\\{ }"),
            c if c.is_ascii_graphic() || c == b' ' => o.push(c),
            _ => o.push(b' '),
        }
    }
    o
}

struct Occ { key: Vec<u8>, kw: Vec<u8>, left: Vec<u8>, right: Vec<u8>, rf: Vec<u8> }

fn spaces(n: i64) -> Vec<u8> { vec![b' '; n.max(0) as usize] }

fn rstrip(mut v: Vec<u8>) -> Vec<u8> {
    while v.last() == Some(&b' ') { v.pop(); }
    v
}

fn trunc_left(b: &[u8], cap: i64, flag: &[u8]) -> Vec<u8> {
    let cap = cap.max(0) as usize;
    if b.len() <= cap { return b.to_vec(); }
    let fl = flag.len();
    if fl > 0 && cap >= fl {
        let mut v = flag.to_vec();
        v.extend_from_slice(&b[b.len() - (cap - fl)..]);
        v
    } else {
        b[b.len() - cap..].to_vec()
    }
}

fn trunc_right(b: &[u8], cap: i64, flag: &[u8]) -> Vec<u8> {
    let cap = cap.max(0) as usize;
    if b.len() <= cap { return b.to_vec(); }
    let fl = flag.len();
    if fl > 0 && cap >= fl {
        let mut v = b[..cap - fl].to_vec();
        v.extend_from_slice(flag);
        v
    } else {
        b[..cap].to_vec()
    }
}

fn main() {
    let args: Vec<String> = std::env::args_os().skip(1).map(|a| a.to_string_lossy().into_owned()).collect();
    let mut cfg = Cfg {
        gnu: true, auto_ref: false, input_ref: false, right_ref: false, fold: false,
        width: 72, gap: 3, flag: b"/".to_vec(), macro_name: "xx".into(), fmt: Fmt::Plain, fmt_set: false,
        sent: None, word: None, brk: None, ignore: None, only: None,
    };
    let operands = parse_args(args, &mut cfg);
    if !cfg.gnu {
        cfg.right_ref = true;
        if !cfg.fmt_set { cfg.fmt = Fmt::Roff; }
    }
    if cfg.width < 0 || cfg.gap < 0 { die("invalid width"); }
    let refs = cfg.auto_ref || cfg.input_ref;

    let sent_src: String = match &cfg.sent {
        Some(s) => s.clone(),
        None => if cfg.input_ref || !cfg.gnu { "\n".into() } else { "[.?!][]\"')}]*\\($\\|\t\\|  \\)[ \t\n]*".into() },
    };
    let sent_re = if sent_src.is_empty() { None } else {
        match compile(sent_src.as_bytes()) { Ok(r) => Some(r), Err(e) => die(&e) }
    };
    let word_re = match &cfg.word {
        Some(w) if !w.is_empty() => match compile(w.as_bytes()) { Ok(r) => Some(r), Err(e) => die(&e) },
        _ => None,
    };
    let brk: Option<[bool; 256]> = if word_re.is_some() { None } else {
        cfg.brk.as_ref().map(|b| {
            let mut s = [false; 256];
            for &c in b { s[c as usize] = true; }
            if !cfg.gnu { s[b' ' as usize] = true; s[b'\t' as usize] = true; s[b'\n' as usize] = true; }
            s
        })
    };
    let wset = word_set(&cfg, &brk);
    let read_list = |name: &Option<String>| -> Option<std::collections::HashSet<Vec<u8>>> {
        name.as_ref().map(|n| {
            let d = read_file(n).unwrap_or_else(|e| die(&e));
            d.split(|&b| b == b'\n').map(|l| if cfg.fold { l.to_ascii_uppercase() } else { l.to_vec() }).collect()
        })
    };
    let ignore = read_list(&cfg.ignore);
    let only = read_list(&cfg.only);

    let (inputs, outname): (Vec<String>, Option<String>) = if cfg.gnu {
        (if operands.is_empty() { vec!["-".into()] } else { operands.clone() }, None)
    } else {
        let inp = operands.first().cloned().unwrap_or("-".into());
        (vec![inp], operands.get(1).cloned())
    };

    let mut status = 0;
    let mut occs: Vec<Occ> = vec![];
    for name in &inputs {
        let buf = match read_file(name) {
            Ok(b) => b,
            Err(e) => { eprintln!("ptx: {}", e); status = 1; continue; }
        };
        let fname: String = if name == "-" { String::new() } else { name.clone() };
        let nl: Vec<usize> = buf.iter().enumerate().filter(|(_, c)| **c == b'\n').map(|(i, _)| i).collect();
        let mut sents = split_sentences(&buf, &sent_re);
        if cfg.input_ref {
            for s in sents.iter_mut() {
                if s.0 == 0 || buf[s.0 - 1] == b'\n' {
                    let mut p = s.0;
                    while p < s.1 && matches!(buf[p], b' ' | b'\t') { p += 1; }
                    while p < s.1 && !is_ws(buf[p]) { p += 1; }
                    s.0 = p;
                }
            }
        }
        for &(ss, se) in &sents {
            let mut spans: Vec<(usize, usize)> = vec![];
            if let Some(re) = &word_re {
                let mut from = ss;
                while from < se {
                    match find_nonempty(re, &buf[..se], from) {
                        Some((a, b)) if a >= ss => { spans.push((a, b)); from = b; }
                        _ => break,
                    }
                }
            } else {
                let mut p = ss;
                while p < se {
                    if wset[buf[p] as usize] {
                        let st = p;
                        while p < se && wset[buf[p] as usize] { p += 1; }
                        spans.push((st, p));
                    } else { p += 1; }
                }
            }
            for (ks, ke) in spans {
                let kw = buf[ks..ke].to_vec();
                let key = if cfg.fold { kw.to_ascii_uppercase() } else { kw.clone() };
                if let Some(ig) = &ignore { if ig.contains(&key) { continue; } }
                if let Some(on) = &only { if !on.contains(&key) { continue; } }
                let idx = nl.partition_point(|&p| p < ks);
                let rf = if cfg.auto_ref {
                    format!("{}:{}", fname, idx + 1).into_bytes()
                } else if cfg.input_ref {
                    let ls = if idx == 0 { 0 } else { nl[idx - 1] + 1 };
                    let mut p = ls;
                    while p < buf.len() && matches!(buf[p], b' ' | b'\t') { p += 1; }
                    let st = p;
                    while p < buf.len() && !is_ws(buf[p]) { p += 1; }
                    buf[st..p].to_vec()
                } else { vec![] };
                occs.push(Occ { key, kw, left: buf[ss..ks].to_vec(), right: buf[ke..se].to_vec(), rf });
            }
        }
    }
    let fold = cfg.fold;
    let norm = |v: &[u8]| -> Vec<u8> { if fold { v.to_ascii_uppercase() } else { v.to_vec() } };
    let mut keyed: Vec<(Vec<u8>, Vec<u8>, Vec<u8>, usize)> = occs.iter().enumerate()
        .map(|(i, o)| (o.key.clone(), norm(&o.right), norm(&o.left), i)).collect();
    keyed.sort();
    let mut out: Vec<u8> = vec![];
    let mk = occs.iter().map(|o| o.kw.len()).max().unwrap_or(0) as i64;
    let mr = occs.iter().map(|o| o.rf.len()).max().unwrap_or(0) as i64;
    let w = cfg.width;
    let g = cfg.gap;
    let macro_name = cfg.macro_name.clone();
    for (_, _, _, i) in keyed {
        let o = &occs[i];
        match cfg.fmt {
            Fmt::Roff => {
                out.extend_from_slice(format!(".{} \"\" \"", macro_name).as_bytes());
                out.extend(roff_esc(&conv(&o.left)));
                out.extend_from_slice(b"\" \"");
                let mut kw = o.kw.clone();
                kw.extend_from_slice(&o.right);
                out.extend(roff_esc(&conv(&kw)));
                out.extend_from_slice(b"\" \"\"");
                if refs { out.extend_from_slice(b" \""); out.extend(roff_esc(&o.rf)); out.push(b'"'); }
                out.push(b'\n');
            }
            Fmt::Tex => {
                out.extend_from_slice(format!("\\{} {{}}{{", macro_name).as_bytes());
                out.extend(tex_esc(&conv(&o.left)));
                out.extend_from_slice(b"}{");
                out.extend(tex_esc(&conv(&o.kw)));
                out.extend_from_slice(b"}{");
                out.extend(tex_esc(&conv(&o.right)));
                out.extend_from_slice(b"}{}");
                if refs { out.push(b'{'); out.extend(tex_esc(&o.rf)); out.push(b'}'); }
                out.push(b'\n');
            }
            Fmt::Plain => {
                let mut prefix: Vec<u8> = vec![];
                let mut wd = w;
                if refs && cfg.right_ref {
                    let mut r = o.rf.clone();
                    r.push(b':');
                    r.resize((mr + 1) as usize, b' ');
                    prefix = r;
                    prefix.extend(spaces(g));
                } else if refs {
                    wd = w - mr - g;
                }
                let h = ((wd + 1) / 2).max(0);
                let kcol = h + g;
                let after_col = kcol + mk + g;
                let rcap = (wd - after_col).max(0);
                let before = trunc_left(&conv(&o.left), h, &cfg.flag);
                let mut line = spaces(h - before.len() as i64);
                line.extend(before);
                line.extend(spaces(g));
                let kw = conv(&o.kw);
                line.extend(&kw);
                line.extend(spaces(mk - kw.len() as i64));
                let after = trunc_right(&conv(&o.right), rcap, &cfg.flag);
                if !after.is_empty() {
                    line.extend(spaces(g));
                    line.extend(after);
                }
                let mut line = rstrip(line);
                let mut full = prefix;
                if refs && !cfg.right_ref {
                    full.extend(line.drain(..));
                    let target = (w - mr).max(0) as usize;
                    let rs = rstrip(full);
                    let mut rs = rs;
                    if rs.len() < target { rs.resize(target, b' '); }
                    rs.extend_from_slice(&o.rf);
                    full = rs;
                } else {
                    full.extend(line);
                    if refs && cfg.right_ref { full = rstrip(full); }
                }
                out.extend(full);
                out.push(b'\n');
            }
        }
    }
    let _ = (w, mr);
    match outname {
        Some(f) => {
            if let Err(e) = std::fs::write(&f, &out) { die(&format!("{}: {}", f, strerr(&e))); }
        }
        None => {
            let so = std::io::stdout();
            let mut lk = so.lock();
            let _ = lk.write_all(&out);
            let _ = lk.flush();
        }
    }
    std::process::exit(status);
}
