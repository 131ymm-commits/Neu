mod regex;
use regex::Regex;
use std::io::{self, Read, Write};

const LONG: &[(&str, bool, char)] = &[
    ("auto-reference", false, 'A'),
    ("traditional", false, 'G'),
    ("flag-truncation", true, 'F'),
    ("macro-name", true, 'M'),
    ("format", true, '\u{1}'),
    ("right-side-refs", false, 'R'),
    ("sentence-regexp", true, 'S'),
    ("word-regexp", true, 'W'),
    ("break-file", true, 'b'),
    ("ignore-case", false, 'f'),
    ("gap-size", true, 'g'),
    ("ignore-file", true, 'i'),
    ("only-file", true, 'o'),
    ("references", false, 'r'),
    ("typeset-mode", false, 't'),
    ("width", true, 'w'),
    ("help", false, '\u{2}'),
    ("version", false, '\u{3}'),
];

const SHORT_ARG: &str = "FMSWbgiow";
const SHORT_NOARG: &str = "AGORTfrt";

#[derive(PartialEq, Clone, Copy)]
enum Fmt {
    Plain,
    Roff,
    Tex,
}

struct Opts {
    auto_ref: bool,
    gnu: bool,
    input_ref: bool,
    right_ref: bool,
    fold: bool,
    fmt: Fmt,
    gap: usize,
    width: usize,
    flag: Vec<u8>,
    macro_name: String,
    sent: Option<Vec<u8>>,
    word: Option<Vec<u8>>,
    brk_file: Option<String>,
    ignore_file: Option<String>,
    only_file: Option<String>,
}

fn die(msg: &str) -> ! {
    eprintln!("ptx: {}", msg);
    std::process::exit(1);
}

fn usage_err(msg: &str) -> ! {
    eprintln!("ptx: {}", msg);
    eprintln!("Try 'ptx --help' for more information.");
    std::process::exit(1);
}

fn parse_num(s: &str, what: &str) -> usize {
    match s.parse::<usize>() {
        Ok(v) if !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit()) => v,
        _ => die(&format!("invalid {} width: '{}'", what, s)),
    }
}

fn unescape(s: &str) -> Vec<u8> {
    let b = s.as_bytes();
    let mut out = Vec::new();
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'\\' && i + 1 < b.len() {
            let c = b[i + 1];
            let r = match c {
                b'n' => Some(b'\n'),
                b't' => Some(b'\t'),
                b'r' => Some(b'\r'),
                b'a' => Some(7),
                b'b' => Some(8),
                b'f' => Some(12),
                b'v' => Some(11),
                b'\\' => Some(b'\\'),
                _ => None,
            };
            if let Some(r) = r {
                out.push(r);
                i += 2;
                continue;
            }
        }
        out.push(b[i]);
        i += 1;
    }
    out
}

fn help_text() -> String {
    let mut s = String::new();
    s.push_str("Usage: ptx [OPTION]... [INPUT]...\n  or:  ptx -G [OPTION]... [INPUT [OUTPUT]]\n");
    s.push_str("Output a permuted index, including context, of the words in the input files.\n\n");
    s.push_str("Mandatory arguments to long options are mandatory for short options too.\n");
    s.push_str("  -A, --auto-reference           output automatically generated references\n");
    s.push_str("  -G, --traditional              behave more like System V 'ptx'\n");
    s.push_str("  -F, --flag-truncation=STRING   use STRING for flagging line truncations.\n                                 The default is '/'\n");
    s.push_str("  -M, --macro-name=STRING        macro name to use instead of 'xx'\n");
    s.push_str("  -O, --format=roff              generate output as roff directives\n");
    s.push_str("  -R, --right-side-refs          put references at right, not counted in -w\n");
    s.push_str("  -S, --sentence-regexp=REGEXP   for end of lines or end of sentences\n");
    s.push_str("  -T, --format=tex               generate output as TeX directives\n");
    s.push_str("  -W, --word-regexp=REGEXP       use REGEXP to match each keyword\n");
    s.push_str("  -b, --break-file=FILE          word break characters in this FILE\n");
    s.push_str("  -f, --ignore-case              fold lower case to upper case for sorting\n");
    s.push_str("  -g, --gap-size=NUMBER          gap size in columns between output fields\n");
    s.push_str("  -i, --ignore-file=FILE         read ignore word list from FILE\n");
    s.push_str("  -o, --only-file=FILE           read only word list from this FILE\n");
    s.push_str("  -r, --references               first field of each line is a reference\n");
    s.push_str("  -t, --typeset-mode               - not implemented -\n");
    s.push_str("  -w, --width=NUMBER             output width in columns, reference excluded\n");
    s.push_str("      --help     display this help and exit\n");
    s.push_str("      --version  output version information and exit\n");
    s
}

fn version_text() -> String {
    "ptx (GNU coreutils) 9.7\nCopyright (C) 2025 Free Software Foundation, Inc.\nLicense GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.\nThis is free software: you are free to change and redistribute it.\nThere is NO WARRANTY, to the extent permitted by law.\n\nWritten by Dmitry V. Levin.\n".to_string()
}

enum Action {
    Set(char, Option<String>),
}

fn apply(o: &mut Opts, c: char, v: Option<String>) {
    let v = v.unwrap_or_default();
    match c {
        'A' => o.auto_ref = true,
        'G' => o.gnu = false,
        'F' => o.flag = unescape(&v),
        'M' => o.macro_name = v,
        '\u{1}' => match v.as_str() {
            "roff" => o.fmt = Fmt::Roff,
            "tex" => o.fmt = Fmt::Tex,
            _ => usage_err(&format!("invalid format '{}'", v)),
        },
        'O' => o.fmt = Fmt::Roff,
        'T' => o.fmt = Fmt::Tex,
        'R' => o.right_ref = true,
        'S' => o.sent = Some(unescape(&v)),
        'W' => o.word = Some(unescape(&v)),
        'b' => o.brk_file = Some(v),
        'f' => o.fold = true,
        'g' => o.gap = parse_num(&v, "gap"),
        'i' => o.ignore_file = Some(v),
        'o' => o.only_file = Some(v),
        'r' => o.input_ref = true,
        'w' => o.width = parse_num(&v, "line"),
        't' => {}
        '\u{2}' => {
            print!("{}", help_text());
            std::process::exit(0);
        }
        '\u{3}' => {
            print!("{}", version_text());
            std::process::exit(0);
        }
        _ => {}
    }
}

fn parse_args(args: &[String]) -> (Opts, Vec<String>) {
    let mut o = Opts {
        auto_ref: false,
        gnu: true,
        input_ref: false,
        right_ref: false,
        fold: false,
        fmt: Fmt::Plain,
        gap: 3,
        width: 72,
        flag: b"/".to_vec(),
        macro_name: "xx".into(),
        sent: None,
        word: None,
        brk_file: None,
        ignore_file: None,
        only_file: None,
    };
    let mut pos = Vec::new();
    let mut acts: Vec<Action> = Vec::new();
    let mut i = 0;
    while i < args.len() {
        let a = &args[i];
        i += 1;
        if a == "--" {
            pos.extend(args[i..].iter().cloned());
            break;
        }
        if let Some(body) = a.strip_prefix("--") {
            let (name, val) = match body.find('=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_string())),
                None => (body, None),
            };
            let exact: Vec<&(&str, bool, char)> = LONG.iter().filter(|l| l.0 == name).collect();
            let cands: Vec<&(&str, bool, char)> = if !exact.is_empty() {
                exact
            } else {
                LONG.iter().filter(|l| l.0.starts_with(name)).collect()
            };
            if cands.is_empty() {
                usage_err(&format!("unrecognized option '--{}'", name));
            }
            if cands.len() > 1 && !cands.iter().all(|c| c.2 == cands[0].2) {
                let mut m = format!("option '--{}' is ambiguous; possibilities:", name);
                for c in &cands {
                    m.push_str(&format!(" '--{}'", c.0));
                }
                usage_err(&m);
            }
            let (lname, takes, key) = *cands[0];
            let value = if takes {
                match val {
                    Some(v) => Some(v),
                    None => {
                        if i < args.len() {
                            i += 1;
                            Some(args[i - 1].clone())
                        } else {
                            usage_err(&format!("option '--{}' requires an argument", lname));
                        }
                    }
                }
            } else {
                if val.is_some() {
                    usage_err(&format!("option '--{}' doesn't allow an argument", lname));
                }
                None
            };
            acts.push(Action::Set(key, value));
        } else if a.len() > 1 && a.starts_with('-') {
            let chars: Vec<char> = a[1..].chars().collect();
            let mut j = 0;
            while j < chars.len() {
                let c = chars[j];
                j += 1;
                if SHORT_ARG.contains(c) {
                    let v: String = if j < chars.len() {
                        let r: String = chars[j..].iter().collect();
                        j = chars.len();
                        r
                    } else if i < args.len() {
                        i += 1;
                        args[i - 1].clone()
                    } else {
                        usage_err(&format!("option requires an argument -- {}", c));
                    };
                    acts.push(Action::Set(c, Some(v)));
                } else if SHORT_NOARG.contains(c) {
                    acts.push(Action::Set(c, None));
                } else {
                    usage_err(&format!("invalid option -- {}", c));
                }
            }
        } else {
            pos.push(a.clone());
        }
    }
    for Action::Set(c, v) in acts {
        apply(&mut o, c, v);
    }
    (o, pos)
}

fn read_input(name: &str) -> Vec<u8> {
    let mut buf = Vec::new();
    if name == "-" {
        if let Err(e) = io::stdin().read_to_end(&mut buf) {
            die(&format!("-: {}", strip_os(&e)));
        }
    } else {
        match std::fs::read(name) {
            Ok(b) => buf = b,
            Err(e) => die(&format!("{}: {}", name, strip_os(&e))),
        }
    }
    buf
}

fn strip_os(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

fn read_lines_set(name: &str) -> Vec<Vec<u8>> {
    let b = read_input(name);
    b.split(|&c| c == b'\n').filter(|w| !w.is_empty()).map(|w| w.to_vec()).collect()
}

enum Wm {
    Re(Regex),
    Brk([bool; 256]),
}

impl Wm {
    fn search(&self, t: &[u8], from: usize) -> Option<(usize, usize)> {
        match self {
            Wm::Re(r) => r.search(t, from),
            Wm::Brk(b) => {
                let mut s = from;
                while s < t.len() && b[t[s] as usize] {
                    s += 1;
                }
                if s >= t.len() {
                    return None;
                }
                let mut e = s;
                while e < t.len() && !b[t[e] as usize] {
                    e += 1;
                }
                Some((s, e))
            }
        }
    }
}

fn fold(v: &[u8]) -> Vec<u8> {
    v.to_ascii_uppercase()
}

struct Occ {
    key: Vec<u8>,
    before: Vec<u8>,
    after: Vec<u8>,
    refstr: Option<Vec<u8>>,
}

fn sentence_bounds(text: &[u8], re: &Regex) -> Vec<(usize, usize)> {
    let mut out = Vec::new();
    let mut start = 0;
    let mut from = 0;
    while from <= text.len() {
        let (ms, me) = match re.search(text, from) {
            Some(m) => m,
            None => break,
        };
        if me == ms {
            from = ms + 1;
            continue;
        }
        let mut e = me;
        while e > ms && matches!(text[e - 1], b' ' | b'\t' | b'\n') {
            e -= 1;
        }
        if e > start {
            out.push((start, e));
        }
        start = me;
        from = me;
    }
    if start < text.len() {
        out.push((start, text.len()));
    }
    out
}

fn collect(text: &[u8], file: &str, o: &Opts, sent_re: &Regex, wm: &Wm,
           ignore: &[Vec<u8>], only: &Option<Vec<Vec<u8>>>, out: &mut Vec<Occ>) {
    let line_starts: Vec<usize> = std::iter::once(0)
        .chain(text.iter().enumerate().filter(|(_, c)| **c == b'\n').map(|(i, _)| i + 1))
        .collect();
    let line_of = |p: usize| -> usize { line_starts.partition_point(|&s| s <= p) };
    let ref_end = |p: usize| -> usize {
        let ls = line_starts[line_of(p) - 1];
        let mut e = ls;
        while e < text.len() && !text[e].is_ascii_whitespace() {
            e += 1;
        }
        e
    };
    let norm_key = |w: &[u8]| -> Vec<u8> { if o.fold { fold(w) } else { w.to_vec() } };
    for (ss, se) in sentence_bounds(text, sent_re) {
        let sub = &text[..se];
        let mut from = ss;
        while let Some((ws, we)) = wm.search(sub, from) {
            from = if we > ws { we } else { ws + 1 };
            if we <= ws {
                continue;
            }
            let rend = if o.input_ref { ref_end(ws) } else { 0 };
            if ws < rend {
                continue;
            }
            let w = &text[ws..we];
            let kw = norm_key(w);
            if let Some(l) = only {
                if !l.contains(&kw) {
                    continue;
                }
            }
            if ignore.contains(&kw) {
                continue;
            }
            let cstart = ss.max(rend);
            let line = line_of(ws);
            let refstr = if o.auto_ref {
                let f = if file == "-" { String::new() } else { file.to_string() };
                Some(format!("{}:{}", f, line).into_bytes())
            } else if o.input_ref {
                let ls = line_starts[line - 1];
                let mut e = ls;
                while e < text.len() && !text[e].is_ascii_whitespace() {
                    e += 1;
                }
                Some(text[ls..e].to_vec())
            } else {
                None
            };
            out.push(Occ {
                key: w.to_vec(),
                before: text[cstart..ws].to_vec(),
                after: text[we..se].to_vec(),
                refstr,
            });
        }
    }
}

fn norm_ws(v: &[u8]) -> Vec<u8> {
    v.iter().map(|&c| if matches!(c, b'\t' | b'\n' | b'\r' | 11 | 12) { b' ' } else { c }).collect()
}

fn trim(v: &[u8]) -> &[u8] {
    let s = v.iter().position(|&c| c != b' ').unwrap_or(v.len());
    let e = v.iter().rposition(|&c| c != b' ').map(|p| p + 1).unwrap_or(s);
    &v[s..e.max(s)]
}

fn pad_left(v: &[u8], w: usize) -> Vec<u8> {
    let mut r = vec![b' '; w.saturating_sub(v.len())];
    r.extend_from_slice(v);
    r
}

fn pad_right(v: &[u8], w: usize) -> Vec<u8> {
    let mut r = v.to_vec();
    r.resize(r.len().max(w), b' ');
    r
}

fn dumb_line(o: &Opts, occ: &Occ, refmax: usize, refs: bool) -> Vec<u8> {
    let g = o.gap;
    let auto_left = o.auto_ref && o.right_ref;
    let refs_left = refs && o.right_ref;
    let refs_right = refs && !o.right_ref;
    let kw = norm_ws(&occ.key);
    let flag = &o.flag;
    let wmax = if refs_right { o.width.saturating_sub(refmax + g) } else { o.width };
    let lw = (wmax + 1) / 2;
    let kcol = lw + g;
    let rstart = kcol + kw.len() + g;
    let rw = wmax.saturating_sub(rstart);
    let before = trim(&norm_ws(&occ.before)).to_vec();
    let after = trim(&norm_ws(&occ.after)).to_vec();
    // left side
    let (lshown, lover) = if before.len() > lw {
        let keep = lw.saturating_sub(flag.len());
        let cut = before.len() - keep;
        let mut s = flag[..flag.len().min(lw)].to_vec();
        s.extend_from_slice(&before[cut..]);
        (s, before[..cut].to_vec())
    } else {
        (before.clone(), Vec::new())
    };
    // right side
    let (ashown, aover) = if after.len() > rw {
        let keep = rw.saturating_sub(flag.len());
        let mut s = after[..keep].to_vec();
        s.extend_from_slice(&flag[..flag.len().min(rw)]);
        (s, after[keep..].to_vec())
    } else {
        (after.clone(), Vec::new())
    };
    // wrap-around fill of the unused left area with the cut-off tail
    let mut lfield = lshown.clone();
    if !aover.is_empty() && lshown.len() < lw {
        let sep = if lshown.is_empty() { 0 } else { 1 };
        let avail = lw - lshown.len() - sep;
        let mut tail = if avail > 0 { aover[aover.len().saturating_sub(avail)..].to_vec() } else { Vec::new() };
        if tail.len() < aover.len() && !tail.is_empty() {
            match tail.iter().position(|&c| c == b' ') {
                Some(p) => tail = tail[p + 1..].to_vec(),
                None => tail.clear(),
            }
        }
        let tail = trim(&tail).to_vec();
        if !tail.is_empty() {
            let mut f = tail;
            if !lshown.is_empty() {
                f.push(b' ');
            }
            f.extend_from_slice(&lshown);
            lfield = f;
        }
    }
    let mut rfield = ashown.clone();
    if !lover.is_empty() && ashown.len() < rw {
        let sep = if ashown.is_empty() { 0 } else { 1 };
        let avail = rw - ashown.len() - sep;
        let mut head = lover[..avail.min(lover.len())].to_vec();
        if head.len() < lover.len() && !head.is_empty() {
            match head.iter().rposition(|&c| c == b' ') {
                Some(p) => head.truncate(p),
                None => head.clear(),
            }
        }
        let head = trim(&head).to_vec();
        if !head.is_empty() {
            if !rfield.is_empty() {
                rfield.push(b' ');
            }
            rfield.extend_from_slice(&head);
        }
    }
    let mut line = Vec::new();
    if refs_left {
        let mut r = occ.refstr.clone().unwrap_or_default();
        if auto_left {
            r.push(b':');
        }
        line.extend(pad_right(&r, refmax + if auto_left { 1 } else { 0 }));
        line.extend(vec![b' '; g]);
    }
    line.extend(pad_left(&lfield, lw));
    line.extend(vec![b' '; g]);
    line.extend_from_slice(&kw);
    if !rfield.is_empty() {
        line.extend(vec![b' '; g]);
        line.extend_from_slice(&rfield);
    }
    if refs_right {
        let r = occ.refstr.clone().unwrap_or_default();
        let target = wmax + g;
        if line.len() < target {
            line.resize(target, b' ');
        }
        line.extend_from_slice(&r);
    } else {
        while line.last() == Some(&b' ') {
            line.pop();
        }
    }
    line
}

fn ptx_char_ok(c: u8) -> bool {
    (32..127).contains(&c)
}

fn roff_field(v: &[u8]) -> Vec<u8> {
    let mut r = Vec::new();
    for &c in v {
        if c == b'"' {
            r.extend_from_slice(b"\"\"");
        } else if ptx_char_ok(c) {
            r.push(c);
        } else {
            r.push(b' ');
        }
    }
    r
}

fn tex_field(v: &[u8]) -> Vec<u8> {
    let mut r = Vec::new();
    for &c in v {
        match c {
            b'\\' => r.extend_from_slice(b"\\backslash{}"),
            b'$' | b'%' | b'&' | b'#' | b'_' => {
                r.push(b'\\');
                r.push(c);
            }
            b'{' => r.extend_from_slice(b"$\\{$"),
            b'}' => r.extend_from_slice(b"$\\}$"),
            b'~' => r.extend_from_slice(b"~\\{ }"),
            b'^' => r.extend_from_slice(b"^\\{ }"),
            _ if ptx_char_ok(c) => r.push(c),
            _ => r.push(b' '),
        }
    }
    r
}

fn special_line(o: &Opts, occ: &Occ, refs: bool) -> Vec<u8> {
    let before = trim(&norm_ws(&occ.before)).to_vec();
    let kw = norm_ws(&occ.key);
    let after = trim(&norm_ws(&occ.after)).to_vec();
    let r = occ.refstr.clone().unwrap_or_default();
    let mut line = Vec::new();
    let mac = o.macro_name.as_bytes();
    if o.fmt == Fmt::Roff {
        let mut ka = kw.clone();
        if !after.is_empty() {
            ka.push(b' ');
            ka.extend_from_slice(&after);
        }
        line.push(b'.');
        line.extend_from_slice(mac);
        line.extend_from_slice(b" \"\" \"");
        line.extend(roff_field(&before));
        line.extend_from_slice(b"\" \"");
        line.extend(roff_field(&ka));
        line.extend_from_slice(b"\" \"\" \"");
        line.extend(roff_field(&r));
        line.push(b'"');
    } else {
        line.push(b'\\');
        line.extend_from_slice(mac);
        line.extend_from_slice(b" {}{");
        line.extend(tex_field(&before));
        line.extend_from_slice(b"}{");
        line.extend(tex_field(&kw));
        line.extend_from_slice(b"}{");
        line.extend(tex_field(&after));
        line.extend_from_slice(b"}{}");
        if refs {
            line.push(b'{');
            line.extend(tex_field(&r));
            line.push(b'}');
        }
    }
    line
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (mut o, pos) = parse_args(&args);
    let refs = o.auto_ref || o.input_ref;
    let mut files: Vec<String> = pos.clone();
    let mut outname: Option<String> = None;
    if !o.gnu {
        o.right_ref = true;
        if files.len() > 2 {
            usage_err(&format!("extra operand '{}'", files[2]));
        }
        if files.len() == 2 {
            outname = Some(files.remove(1));
        }
    }
    if files.is_empty() {
        files.push("-".into());
    }
    let word_src: Vec<u8> = match &o.word {
        Some(w) if !w.is_empty() => w.clone(),
        _ => {
            if o.gnu { b"\\w+".to_vec() } else { b"[^ \t\n]+".to_vec() }
        }
    };
    let wm = if o.word.as_ref().map_or(false, |w| !w.is_empty()) || o.brk_file.is_none() {
        Wm::Re(Regex::new(&word_src).unwrap_or_else(|e| die(&e)))
    } else {
        let mut b = [false; 256];
        for &c in &read_input(o.brk_file.as_ref().unwrap()) {
            b[c as usize] = true;
        }
        if !o.gnu {
            for c in [b' ', b'\t', b'\n'] {
                b[c as usize] = true;
            }
        }
        Wm::Brk(b)
    };
    let sent_src: Vec<u8> = match &o.sent {
        Some(s) => s.clone(),
        None => {
            if o.gnu && !o.input_ref && !o.right_ref {
                b"[.?!][]\"')}]*\\($\\|\t\\|  \\)[ \t\n]*".to_vec()
            } else {
                b"\n".to_vec()
            }
        }
    };
    let sent_re = if sent_src.is_empty() {
        Regex::new(b"\x00\x01never").unwrap()
    } else {
        Regex::new(&sent_src).unwrap_or_else(|e| die(&e))
    };
    let ignore = o.ignore_file.as_ref().map(|f| read_lines_set(f)).unwrap_or_default();
    let only = o.only_file.as_ref().map(|f| read_lines_set(f));
    let ignore: Vec<Vec<u8>> = ignore.iter().map(|w| if o.fold { fold(w) } else { w.clone() }).collect();
    let only: Option<Vec<Vec<u8>>> = only.map(|v| v.iter().map(|w| if o.fold { fold(w) } else { w.clone() }).collect());

    let mut occs: Vec<Occ> = Vec::new();
    for f in &files {
        let text = read_input(f);
        collect(&text, f, &o, &sent_re, &wm, &ignore, &only, &mut occs);
    }
    // sort by keyword, then by the text following it
    let mut keyed: Vec<(Vec<u8>, Vec<u8>, usize)> = occs
        .iter()
        .enumerate()
        .map(|(i, x)| {
            let mut rest = x.key.clone();
            rest.extend_from_slice(&x.after);
            if o.fold { (fold(&x.key), fold(&rest), i) } else { (x.key.clone(), rest, i) }
        })
        .collect();
    keyed.sort_by(|a, b| (&a.0, &a.1).cmp(&(&b.0, &b.1)));
    let refmax = occs.iter().filter_map(|x| x.refstr.as_ref().map(|r| r.len())).max().unwrap_or(0);

    let mut out: Box<dyn Write> = match &outname {
        Some(n) => match std::fs::File::create(n) {
            Ok(f) => Box::new(io::BufWriter::new(f)),
            Err(e) => die(&format!("{}: {}", n, strip_os(&e))),
        },
        None => Box::new(io::BufWriter::new(io::stdout())),
    };
    for (_, _, i) in keyed {
        let occ = &occs[i];
        let line = if o.fmt == Fmt::Plain {
            dumb_line(&o, occ, refmax, refs)
        } else {
            special_line(&o, occ, refs)
        };
        out.write_all(&line).ok();
        out.write_all(b"\n").ok();
    }
    out.flush().ok();
}
