use regex::bytes::Regex;
use std::io::{self, Read, Write};

const PROG: &str = "ptx";

struct Opt {
    auto_ref: bool,
    input_ref: bool,
    right_ref: bool,
    ignore_case: bool,
    trad: bool,
    gap: usize,
    width: usize,
    flag: Vec<u8>,
    macro_name: String,
    fmt: u8, // 0 dumb, 1 roff, 2 tex
    word: Option<String>,
    sent: Option<String>,
    break_file: Option<String>,
    ignore_file: Option<String>,
    only_file: Option<String>,
}

fn die(msg: &str) -> ! {
    eprintln!("{}: {}", PROG, msg);
    std::process::exit(1);
}

fn usage_err(msg: Option<String>) -> ! {
    if let Some(m) = msg {
        eprintln!("{}: {}", PROG, m);
    }
    eprintln!("Try '{} --help' for more information.", PROG);
    std::process::exit(1);
}

const HELP: &str = "Usage: ptx [OPTION]... [INPUT]...
  or:  ptx -G [OPTION]... [INPUT [OUTPUT]]
Output a permuted index, including context, of the words in the input files.

Mandatory arguments to long options are mandatory for short options too.
  -A, --auto-reference           output automatically generated references
  -G, --traditional              behave more like System V 'ptx'
  -F, --flag-truncation=STRING   use STRING for flagging line truncations.
                                 The default is '/'
  -M, --macro-name=STRING        macro name to use instead of 'xx'
  -O, --format=roff              generate output as roff directives
  -R, --right-side-refs          put references at right, not counted in -w
  -S, --sentence-regexp=REGEXP   for end of lines or end of sentences
  -T, --format=tex               generate output as TeX directives
  -W, --word-regexp=REGEXP       use REGEXP to match each keyword
  -b, --break-file=FILE          word break characters in this FILE
  -f, --ignore-case              fold lower case to upper case for sorting
  -g, --gap-size=NUMBER          gap size in columns between output fields
  -i, --ignore-file=FILE         read ignore word list from FILE
  -o, --only-file=FILE           read only word list from this FILE
  -r, --references               first field of each line is a reference
  -t, --typeset-mode               - not implemented -
  -w, --width=NUMBER             output width in columns, reference excluded
      --help     display this help and exit
      --version  output version information and exit

With no FILE, or when FILE is -, read standard input.

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Full documentation <https://www.gnu.org/software/coreutils/ptx>
or available locally via: info '(coreutils) ptx invocation'
";

const VERSION: &str = "ptx (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by François Pinard.
";

// Long options: name, takes_arg (0 none, 1 required), short-equivalent code
const LONGS: &[(&str, u8, char)] = &[
    ("auto-reference", 0, 'A'),
    ("traditional", 0, 'G'),
    ("flag-truncation", 1, 'F'),
    ("macro-name", 1, 'M'),
    ("format", 1, 'Y'),
    ("right-side-refs", 0, 'R'),
    ("sentence-regexp", 1, 'S'),
    ("word-regexp", 1, 'W'),
    ("break-file", 1, 'b'),
    ("ignore-file", 1, 'i'),
    ("only-file", 1, 'o'),
    ("references", 0, 'r'),
    ("width", 1, 'w'),
    ("gap-size", 1, 'g'),
    ("ignore-case", 0, 'f'),
    ("help", 0, 'h'),
    ("version", 0, 'v'),
];

fn parse_num(s: &str) -> Option<usize> {
    let t = s.trim_start_matches(|c: char| matches!(c, ' ' | '\t' | '\n' | '\r' | '\x0b' | '\x0c'));
    let t = t.strip_prefix('+').unwrap_or(t);
    if t.is_empty() || !t.bytes().all(|c| c.is_ascii_digit()) {
        return None;
    }
    t.parse::<usize>().ok()
}

/// Convert C-style escapes used in option arguments.
fn unescape(s: &str) -> String {
    let mut out = String::new();
    let mut it = s.chars().peekable();
    while let Some(c) = it.next() {
        if c == '\\' {
            match it.peek().copied() {
                Some('n') => { it.next(); out.push('\n'); }
                Some('t') => { it.next(); out.push('\t'); }
                Some('f') => { it.next(); out.push('\x0c'); }
                Some('v') => { it.next(); out.push('\x0b'); }
                Some('r') => { it.next(); out.push('\r'); }
                Some('a') => { it.next(); out.push('\x07'); }
                _ => out.push('\\'),
            }
        } else {
            out.push(c);
        }
    }
    out
}

/// Translate an Emacs-syntax regular expression into Rust regex syntax.
fn emacs_to_rust(p: &str) -> String {
    let mut out = String::new();
    let cs: Vec<char> = p.chars().collect();
    let mut i = 0;
    while i < cs.len() {
        let c = cs[i];
        if c == '\\' && i + 1 < cs.len() {
            let d = cs[i + 1];
            i += 2;
            match d {
                '(' => out.push('('),
                ')' => out.push(')'),
                '|' => out.push('|'),
                'w' => out.push_str("\\w"),
                'W' => out.push_str("\\W"),
                '<' | '>' | 'b' => out.push_str("\\b"),
                '`' => out.push_str("\\A"),
                '\'' => out.push_str("\\z"),
                'n' => out.push('\n'),
                't' => out.push('\t'),
                _ => {
                    if d.is_ascii_alphanumeric() {
                        out.push(d);
                    } else {
                        out.push_str(&regex::escape(&d.to_string()));
                    }
                }
            }
            continue;
        }
        match c {
            '(' | ')' | '|' | '{' | '}' => {
                out.push('\\');
                out.push(c);
            }
            _ => out.push(c),
        }
        i += 1;
    }
    out
}

fn compile(pat: &str) -> Regex {
    match Regex::new(&format!("(?-u){}", pat)) {
        Ok(r) => r,
        Err(e) => die(&format!("invalid regular expression: {}", e)),
    }
}

fn read_input(name: &str) -> Vec<u8> {
    let mut data = Vec::new();
    if name == "-" {
        if let Err(e) = io::stdin().read_to_end(&mut data) {
            die(&format!("read error: {}", strip_os(&e)));
        }
    } else {
        match std::fs::read(name) {
            Ok(d) => data = d,
            Err(e) => die(&format!("'{}': {}", name, strip_os(&e))),
        }
    }
    data
}

fn strip_os(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

fn read_lines_set(name: &str) -> Vec<Vec<u8>> {
    let d = read_input(name);
    d.split(|&c| c == b'\n')
        .filter(|l| !l.is_empty())
        .map(|l| l.to_vec())
        .collect()
}

fn norm(b: &[u8]) -> Vec<u8> {
    b.iter()
        .map(|&c| if matches!(c, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c) { b' ' } else { c })
        .collect()
}

fn trim_end(mut v: Vec<u8>) -> Vec<u8> {
    while v.last() == Some(&b' ') {
        v.pop();
    }
    v
}

fn escape(b: &[u8], fmt: u8) -> Vec<u8> {
    let mut out = Vec::new();
    for &c in b {
        if fmt == 1 {
            if c == b'"' {
                out.extend_from_slice(b"\"\"");
            } else if (0x20..0x7f).contains(&c) {
                out.push(c);
            } else {
                out.push(b' ');
            }
        } else {
            match c {
                b'\\' => out.extend_from_slice(b"\\backslash{}"),
                b'$' | b'%' | b'&' | b'#' | b'_' => {
                    out.push(b'\\');
                    out.push(c);
                }
                b'{' => out.extend_from_slice(b"$\\{$"),
                b'}' => out.extend_from_slice(b"$\\}$"),
                b'^' => out.extend_from_slice(b"^\\{ }"),
                b'~' => out.extend_from_slice(b"~\\{ }"),
                0x20..=0x7e => out.push(c),
                _ => out.push(b' '),
            }
        }
    }
    out
}

struct Occ {
    file: usize,
    ks: usize,
    ke: usize,
    s: usize,
    e: usize,
    rf: Vec<u8>,
    line: usize,
}

fn parse_args(args: Vec<String>, o: &mut Opt, ops: &mut Vec<String>) {
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut i = 0;
    let mut only_ops = false;
    let set = |o: &mut Opt, code: char, arg: Option<String>| match code {
        'A' => o.auto_ref = true,
        'G' => o.trad = true,
        'F' => o.flag = unescape(&arg.unwrap()).into_bytes(),
        'M' => o.macro_name = arg.unwrap(),
        'Y' => {
            let a = arg.unwrap();
            if a == "roff" { o.fmt = 1 } else if a == "tex" { o.fmt = 2 } else {
                usage_err(Some(format!("invalid format: '{}'", a)))
            }
        }
        'R' => o.right_ref = true,
        'S' => o.sent = Some(unescape(&arg.unwrap())),
        'W' => o.word = Some(unescape(&arg.unwrap())),
        'b' => o.break_file = arg,
        'i' => o.ignore_file = arg,
        'o' => o.only_file = arg,
        'r' => o.input_ref = true,
        'w' => match parse_num(&arg.clone().unwrap()) {
            Some(n) => o.width = n,
            None => die(&format!("invalid line width: '{}'", arg.unwrap())),
        },
        'g' => match parse_num(&arg.clone().unwrap()) {
            Some(n) => o.gap = n,
            None => die(&format!("invalid gap width: '{}'", arg.unwrap())),
        },
        'f' => o.ignore_case = true,
        'O' => o.fmt = 1,
        'T' => o.fmt = 2,
        _ => {}
    };
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if only_ops || a == "-" || !a.starts_with('-') {
            if posix && !only_ops && !a.starts_with('-') {
                only_ops = true;
            }
            ops.push(a);
            continue;
        }
        if a == "--" {
            only_ops = true;
            continue;
        }
        if let Some(body) = a.strip_prefix("--") {
            let (name, val) = match body.find('=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_string())),
                None => (body, None),
            };
            let cands: Vec<&(&str, u8, char)> = LONGS.iter().filter(|l| l.0.starts_with(name)).collect();
            let exact = LONGS.iter().find(|l| l.0 == name);
            let entry = match exact {
                Some(e) => *e,
                None => {
                    if cands.len() == 1 {
                        *cands[0]
                    } else if cands.is_empty() {
                        usage_err(Some(format!("unrecognized option '--{}'", name)))
                    } else {
                        let poss: String = cands.iter().map(|c| format!(" '--{}'", c.0)).collect();
                        usage_err(Some(format!("option '--{}' is ambiguous; possibilities:{}", name, poss)))
                    }
                }
            };
            match entry.2 {
                'h' => {
                    print!("{}", HELP);
                    std::process::exit(0);
                }
                'v' => {
                    print!("{}", VERSION);
                    std::process::exit(0);
                }
                _ => {}
            }
            if entry.1 == 0 {
                if val.is_some() {
                    usage_err(Some(format!("option '--{}' doesn't allow an argument", entry.0)));
                }
                set(o, entry.2, None);
            } else {
                let v = match val {
                    Some(v) => v,
                    None => {
                        if i < args.len() {
                            i += 1;
                            args[i - 1].clone()
                        } else {
                            usage_err(Some(format!("option '--{}' requires an argument", entry.0)));
                        }
                    }
                };
                set(o, entry.2, Some(v));
            }
            continue;
        }
        // short cluster
        let chars: Vec<char> = a[1..].chars().collect();
        let mut k = 0;
        while k < chars.len() {
            let c = chars[k];
            k += 1;
            if "bgiosSFMWw".contains(c) {
                let v: String = if k < chars.len() {
                    let r: String = chars[k..].iter().collect();
                    k = chars.len();
                    r
                } else if i < args.len() {
                    i += 1;
                    args[i - 1].clone()
                } else {
                    usage_err(Some(format!("option requires an argument -- {}", c)));
                };
                set(o, c, Some(v));
            } else if "AGRrfOTt".contains(c) {
                match c {
                    'h' => {}
                    't' => {}
                    _ => set(o, c, None),
                }
            } else {
                usage_err(Some(format!("invalid option -- {}", c)));
            }
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut o = Opt {
        auto_ref: false,
        input_ref: false,
        right_ref: false,
        ignore_case: false,
        trad: false,
        gap: 3,
        width: 72,
        flag: b"/".to_vec(),
        macro_name: "xx".to_string(),
        fmt: 0,
        word: None,
        sent: None,
        break_file: None,
        ignore_file: None,
        only_file: None,
    };
    let mut ops = Vec::new();
    parse_args(args, &mut o, &mut ops);
    if o.trad {
        o.right_ref = true;
    }
    let mut out_file: Option<String> = None;
    if o.trad {
        match ops.len() {
            0 => ops.push("-".into()),
            1 => {}
            2 => {
                out_file = Some(ops[1].clone());
                ops.truncate(1);
            }
            _ => usage_err(Some(format!("extra operand '{}'", ops[2]))),
        }
    } else if ops.is_empty() {
        ops.push("-".into());
    }

    // Word regex
    let trad_break = b" \t\n".to_vec();
    let word_re = if let Some(w) = o.word.clone().filter(|w| !w.is_empty()) {
        compile(&emacs_to_rust(&w))
    } else if let Some(bf) = o.break_file.clone() {
        let mut set = read_input(&bf);
        if o.trad {
            set.extend_from_slice(&trad_break);
        }
        compile(&brk_pattern(&set))
    } else if o.trad {
        compile(&brk_pattern(&trad_break))
    } else {
        compile("\\w+")
    };

    // Sentence regex
    let (sent_re, default_sent) = match o.sent.clone() {
        Some(s) if s.is_empty() => (None, false),
        Some(s) => (Some(compile(&emacs_to_rust(&s))), false),
        None => {
            if o.input_ref || o.trad {
                (Some(compile("\n")), false)
            } else {
                (Some(compile("(?m)[.?!][\\]\"')}]*(?:$|\t|  )[ \t\n]*")), true)
            }
        }
    };

    let ignore: Option<Vec<Vec<u8>>> = o.ignore_file.clone().map(|f| read_lines_set(&f));
    let only: Option<Vec<Vec<u8>>> = o.only_file.clone().map(|f| read_lines_set(&f));
    let fold = |v: &[u8]| -> Vec<u8> {
        if o.ignore_case { v.to_ascii_uppercase() } else { v.to_vec() }
    };
    let ignore_f: Option<Vec<Vec<u8>>> = ignore.map(|v| v.iter().map(|w| fold(w)).collect());
    let only_f: Option<Vec<Vec<u8>>> = only.map(|v| v.iter().map(|w| fold(w)).collect());

    let mut files: Vec<(String, Vec<u8>)> = Vec::new();
    for f in &ops {
        files.push((f.clone(), read_input(f)));
    }

    let mut occs: Vec<Occ> = Vec::new();
    for (fi, (name, data)) in files.iter().enumerate() {
        let _ = name;
        let len = data.len();
        let (mut lc_pos, mut lc_count) = (0usize, 0usize);
        let mut sents: Vec<(usize, usize)> = Vec::new();
        let mut start = 0;
        if let Some(re) = &sent_re {
            for m in re.find_iter(data) {
                if m.start() == m.end() || m.start() < start {
                    continue;
                }
                let e = if default_sent {
                    let mut e = m.start() + 1;
                    while e < len && b"]\"')}".contains(&data[e]) {
                        e += 1;
                    }
                    e
                } else {
                    m.start()
                };
                sents.push((start, e));
                start = m.end();
            }
        }
        sents.push((start, len));
        for (s0, e) in sents {
            let mut s = s0;
            let mut rf = Vec::new();
            if o.input_ref {
                let mut k = s;
                while k < e && !data[k].is_ascii_whitespace() {
                    k += 1;
                }
                rf = data[s..k].to_vec();
                s = k;
                while s < e && data[s].is_ascii_whitespace() {
                    s += 1;
                }
            }
            for m in word_re.find_iter(&data[s..e]) {
                if m.start() == m.end() {
                    continue;
                }
                let ks = s + m.start();
                let ke = s + m.end();
                let kw = fold(&data[ks..ke]);
                if let Some(ig) = &ignore_f {
                    if ig.contains(&kw) {
                        continue;
                    }
                }
                if let Some(on) = &only_f {
                    if !on.contains(&kw) {
                        continue;
                    }
                }
                let line = if o.auto_ref {
                    lc_count += data[lc_pos..ks].iter().filter(|&&c| c == b'\n').count();
                    lc_pos = ks;
                    1 + lc_count
                } else {
                    0
                };
                occs.push(Occ { file: fi, ks, ke, s: s0, e, rf: rf.clone(), line });
            }
        }
    }

    // Reference strings
    let refs_on = o.auto_ref || o.input_ref;
    let refstr = |oc: &Occ| -> Vec<u8> {
        if o.auto_ref {
            let fname = if files[oc.file].0 == "-" { "" } else { files[oc.file].0.as_str() };
            let mut r = format!("{}:{}", fname, oc.line).into_bytes();
            if !o.right_ref {
                r.push(b':');
            }
            r
        } else {
            oc.rf.clone()
        }
    };
    let refs: Vec<Vec<u8>> = occs.iter().map(|oc| if refs_on { refstr(oc) } else { Vec::new() }).collect();
    let refmax = refs.iter().map(|r| r.len()).max().unwrap_or(0);

    // Sort
    let keyf = |oc: &Occ| -> Vec<u8> {
        let d = &files[oc.file].1;
        fold(&d[oc.ks..oc.ke])
    };
    let mut order: Vec<usize> = (0..occs.len()).collect();
    let keys: Vec<Vec<u8>> = occs.iter().map(|oc| keyf(oc)).collect();
    order.sort_by(|&a, &b| keys[a].cmp(&keys[b]).then(a.cmp(&b)));

    let mut out: Vec<u8> = Vec::new();
    for &idx in &order {
        let oc = &occs[idx];
        let data = &files[oc.file].1;
        let r = &refs[idx];
        let line = if o.fmt == 0 {
            dumb(&o, data, oc, r, refmax, refs_on)
        } else {
            tex_roff(&o, data, oc, r, refs_on)
        };
        out.extend_from_slice(&line);
        out.push(b'\n');
    }

    match out_file {
        Some(f) => {
            if let Err(e) = std::fs::write(&f, &out) {
                die(&format!("'{}': {}", f, strip_os(&e)));
            }
        }
        None => {
            let so = io::stdout();
            let mut l = so.lock();
            let _ = l.write_all(&out);
            let _ = l.flush();
        }
    }
    std::process::exit(0);
}

fn brk_pattern(set: &[u8]) -> String {
    if set.is_empty() {
        return "[\\x00-\\xff]+".to_string();
    }
    let mut p = String::from("[^");
    for &b in set {
        p.push_str(&format!("\\x{:02x}", b));
    }
    p.push_str("]+");
    p
}

fn tex_roff(o: &Opt, data: &[u8], oc: &Occ, r: &[u8], refs_on: bool) -> Vec<u8> {
    let before = trim_end(norm(&data[oc.s..oc.ks]));
    let kw = norm(&data[oc.ks..oc.ke]);
    let after = trim_end(norm(&data[oc.ke..oc.e]));
    let mut line = Vec::new();
    let m = o.macro_name.as_bytes();
    if o.fmt == 1 {
        line.extend_from_slice(b".");
        line.extend_from_slice(m);
        line.extend_from_slice(b" \"\" \"");
        line.extend(escape(&before, 1));
        line.extend_from_slice(b"\" \"");
        let mut ka = kw.clone();
        ka.extend_from_slice(&after);
        line.extend(escape(&ka, 1));
        line.extend_from_slice(b"\" \"\"");
        if refs_on {
            line.extend_from_slice(b" \"");
            line.extend(escape(r, 1));
            line.push(b'"');
        }
    } else {
        line.extend_from_slice(b"\\");
        line.extend_from_slice(m);
        line.extend_from_slice(b" {}{");
        line.extend(escape(&before, 2));
        line.extend_from_slice(b"}{");
        line.extend(escape(&kw, 2));
        line.extend_from_slice(b"}{");
        line.extend(escape(&after, 2));
        line.extend_from_slice(b"}{}");
        if refs_on {
            line.push(b'{');
            line.extend(escape(r, 2));
            line.push(b'}');
        }
    }
    line
}

fn dumb(o: &Opt, data: &[u8], oc: &Occ, r: &[u8], refmax: usize, refs_on: bool) -> Vec<u8> {
    let g = o.gap;
    let kw = norm(&data[oc.ks..oc.ke]);
    let klen = kw.len();
    let mut weff = o.width;
    if refs_on && !o.right_ref && refmax > 0 {
        weff = weff.saturating_sub(refmax + g);
    }
    let lw = weff - weff / 2;
    let after_w = weff.saturating_sub(lw + g + klen);
    let fl = o.flag.len();
    let sent = norm(&data[oc.s..oc.e]);
    let before_full = trim_end(norm(&data[oc.s..oc.ks]));
    let after_full = trim_end(norm(&data[oc.ke..oc.e]));
    let bl = before_full.len();
    let al = after_full.len();
    let mut before_trunc = false;
    let left: Vec<u8>;
    if bl > lw {
        before_trunc = true;
        let keep = lw.saturating_sub(fl);
        let mut v = o.flag.clone();
        v.extend_from_slice(&before_full[bl - keep..]);
        left = v;
    } else {
        let spare = lw - bl;
        let mut tail = Vec::new();
        if al > after_w && spare > 0 {
            let tl = spare - if bl > 0 { 1 } else { 0 };
            let tl = tl.min(sent.len());
            tail = sent[sent.len() - tl..].to_vec();
        }
        let mut v = tail.clone();
        if !tail.is_empty() && bl > 0 {
            v.push(b' ');
        }
        v.extend_from_slice(&before_full);
        left = v;
    }
    let mut after: Vec<u8>;
    if al > after_w {
        let keep = after_w.saturating_sub(fl);
        after = after_full[..keep].to_vec();
        after.extend_from_slice(&o.flag);
    } else {
        after = after_full.clone();
        let spare_r = after_w - al;
        if before_trunc && spare_r > 1 {
            let hl = (spare_r - 1).min(sent.len());
            after.push(b' ');
            after.extend_from_slice(&sent[..hl]);
        }
    }
    let mut line = Vec::new();
    for _ in left.len()..lw {
        line.push(b' ');
    }
    line.extend_from_slice(&left);
    for _ in 0..g {
        line.push(b' ');
    }
    line.extend_from_slice(&kw);
    line.extend_from_slice(&after);
    if refs_on && refmax > 0 {
        if o.right_ref {
            let target = o.width;
            while line.len() < target {
                line.push(b' ');
            }
            for _ in 0..g {
                line.push(b' ');
            }
            line.extend_from_slice(r);
        } else {
            let mut v = r.to_vec();
            while v.len() < refmax {
                v.push(b' ');
            }
            for _ in 0..g {
                v.push(b' ');
            }
            v.extend_from_slice(&line);
            line = v;
        }
    }
    line
}
