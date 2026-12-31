use regex::bytes::Regex;
use std::collections::HashSet;
use std::ffi::OsStr;
use std::fs::File;
use std::io::{self, BufWriter, Read, Write};
use std::os::unix::ffi::OsStrExt;
use std::process::exit;

const DEFAULT_SENT: &str = r#"[.?!][\]"')}]*(?:$|\t|  )[ \t\n]*"#;

#[derive(Clone, Copy, PartialEq)]
enum Fmt {
    Dumb,
    Roff,
    Tex,
}

struct Cfg {
    trad: bool,
    ignore_case: bool,
    auto_ref: bool,
    input_ref: bool,
    right_set: bool,
    width: usize,
    gap: usize,
    trunc: Vec<u8>,
    macro_name: Vec<u8>,
    fmt: Fmt,
    word: Option<Vec<u8>>,
    sent: Option<Vec<u8>>,
    break_file: Option<Vec<u8>>,
    ignore_file: Option<Vec<u8>>,
    only_file: Option<Vec<u8>>,
    operands: Vec<Vec<u8>>,
}

fn is_ws(b: u8) -> bool {
    matches!(b, b' ' | b'\t' | b'\n' | 0x0b | 0x0c | b'\r')
}

fn fold(b: u8) -> u8 {
    b.to_ascii_uppercase()
}

fn squash(s: &[u8]) -> Vec<u8> {
    s.iter().map(|&b| if is_ws(b) { b' ' } else { b }).collect()
}

fn os_msg(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

fn try_help() -> ! {
    eprintln!("Try 'ptx --help' for more information.");
    exit(1)
}

fn die(msg: &str) -> ! {
    eprintln!("ptx: {}", msg);
    exit(1)
}

fn usage_error(msg: &str) -> ! {
    eprintln!("ptx: {}", msg);
    try_help()
}

fn unescape(s: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    let mut i = 0;
    while i < s.len() {
        if s[i] == b'\\' && i + 1 < s.len() {
            let c = s[i + 1];
            let r = match c {
                b'n' => Some(b'\n'),
                b't' => Some(b'\t'),
                b'a' => Some(7),
                b'b' => Some(8),
                b'f' => Some(12),
                b'r' => Some(b'\r'),
                b'v' => Some(11),
                b'\\' => Some(b'\\'),
                b'"' => Some(b'"'),
                b'\'' => Some(b'\''),
                _ => None,
            };
            if let Some(r) = r {
                out.push(r);
                i += 2;
                continue;
            }
        }
        out.push(s[i]);
        i += 1;
    }
    out
}

fn parse_num(v: &[u8], what: &str) -> usize {
    let ok = !v.is_empty() && v.iter().all(|b| b.is_ascii_digit());
    if ok {
        if let Ok(n) = std::str::from_utf8(v).unwrap().parse::<usize>() {
            return n;
        }
    }
    die(&format!("invalid {}: '{}'", what, String::from_utf8_lossy(v)))
}

// (long name, short code, takes argument)
const LONGS: &[(&str, u8, bool)] = &[
    ("auto-reference", b'A', false),
    ("break-file", b'b', true),
    ("flag-truncation", b'F', true),
    ("format", b'#', true),
    ("gap-size", b'g', true),
    ("ignore-case", b'f', false),
    ("ignore-file", b'i', true),
    ("macro-name", b'M', true),
    ("only-file", b'o', true),
    ("references", b'r', false),
    ("right-side-refs", b'R', false),
    ("sentence-regexp", b'S', true),
    ("traditional", b'G', false),
    ("typeset-mode", b't', false),
    ("width", b'w', true),
    ("word-regexp", b'W', true),
    ("help", b'h', false),
    ("version", b'v', false),
];

fn short_takes_arg(c: u8) -> Option<bool> {
    match c {
        b'A' | b'f' | b'G' | b'O' | b'T' | b'R' | b'r' | b't' => Some(false),
        b'b' | b'F' | b'g' | b'i' | b'M' | b'o' | b'S' | b'W' | b'w' => Some(true),
        _ => None,
    }
}

fn print_version() -> ! {
    print!(
        "ptx (GNU coreutils) 9.7\n\
Copyright (C) 2025 Free Software Foundation, Inc.\n\
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.\n\
This is free software: you are free to change and redistribute it.\n\
There is NO WARRANTY, to the extent permitted by law.\n\n\
Written by F. Pinard.\n"
    );
    exit(0)
}

fn print_help() -> ! {
    print!(
        "Usage: ptx [OPTION]... [INPUT]...\n  or:  ptx -G [OPTION]... [INPUT [OUTPUT]]\n\
Output a permuted index, including context, of the words in the input files.\n\n\
Mandatory arguments to long options are mandatory for short options too.\n\
  -A, --auto-reference           output automatically generated references\n\
  -G, --traditional              behave more like System V 'ptx'\n\
  -F, --flag-truncation=STRING   use STRING for flagging line truncations.\n\
                                 The default is '/'\n\
  -M, --macro-name=STRING        macro name to use instead of 'xx'\n\
  -O, --format=roff              generate output as roff directives\n\
  -R, --right-side-refs          put references at right, not counted in -w\n\
  -S, --sentence-regexp=REGEXP   for end of lines or end of sentences\n\
  -T, --format=tex               generate output as TeX directives\n\
  -W, --word-regexp=REGEXP       use REGEXP to match each keyword\n\
  -b, --break-file=FILE          word break characters in this FILE\n\
  -f, --ignore-case              fold lower case to upper case for sorting\n\
  -g, --gap-size=NUMBER          gap size in columns between output fields\n\
  -i, --ignore-file=FILE         read ignore word list from FILE\n\
  -o, --only-file=FILE           read only word list from this FILE\n\
  -r, --references               first field of each line is a reference\n\
  -t, --typeset-mode             - not implemented -\n\
  -w, --width=NUMBER             output width in columns, reference excluded\n\
      --help                     display this help and exit\n\
      --version                  output version information and exit\n\n\
GNU coreutils online help: <https://www.gnu.org/software/coreutils/>\n\
Full documentation <https://www.gnu.org/software/coreutils/ptx>\n\
or available locally via: info '(coreutils) ptx invocation'\n"
    );
    exit(0)
}

fn apply(cfg: &mut Cfg, code: u8, val: Option<Vec<u8>>) {
    let v = || val.clone().unwrap_or_default();
    match code {
        b'A' => cfg.auto_ref = true,
        b'f' => cfg.ignore_case = true,
        b'G' => cfg.trad = true,
        b'O' => cfg.fmt = Fmt::Roff,
        b'T' => cfg.fmt = Fmt::Tex,
        b'R' => cfg.right_set = true,
        b'r' => cfg.input_ref = true,
        b't' => {}
        b'b' => cfg.break_file = Some(v()),
        b'F' => cfg.trunc = unescape(&v()),
        b'g' => cfg.gap = parse_num(&v(), "gap size"),
        b'i' => cfg.ignore_file = Some(v()),
        b'o' => cfg.only_file = Some(v()),
        b'M' => cfg.macro_name = v(),
        b'S' => cfg.sent = Some(v()),
        b'W' => cfg.word = Some(v()),
        b'w' => cfg.width = parse_num(&v(), "width"),
        b'#' => {
            let x = v();
            match x.as_slice() {
                b"roff" => cfg.fmt = Fmt::Roff,
                b"tex" => cfg.fmt = Fmt::Tex,
                _ => usage_error(&format!("invalid format '{}'", String::from_utf8_lossy(&x))),
            }
        }
        b'h' => print_help(),
        b'v' => print_version(),
        _ => {}
    }
}

fn parse_args() -> Cfg {
    let mut cfg = Cfg {
        trad: false,
        ignore_case: false,
        auto_ref: false,
        input_ref: false,
        right_set: false,
        width: 72,
        gap: 3,
        trunc: b"/".to_vec(),
        macro_name: b"xx".to_vec(),
        fmt: Fmt::Dumb,
        word: None,
        sent: None,
        break_file: None,
        ignore_file: None,
        only_file: None,
        operands: Vec::new(),
    };
    let argv: Vec<Vec<u8>> = std::env::args_os()
        .skip(1)
        .map(|a| a.as_bytes().to_vec())
        .collect();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut only_ops = false;
    let mut i = 0;
    while i < argv.len() {
        let a = argv[i].clone();
        if only_ops || a.as_slice() == b"-" || a.first() != Some(&b'-') {
            cfg.operands.push(a);
            if posix {
                only_ops = true;
            }
            i += 1;
            continue;
        }
        if a.as_slice() == b"--" {
            only_ops = true;
            i += 1;
            continue;
        }
        if a.starts_with(b"--") {
            let body = &a[2..];
            let (name, val) = match body.iter().position(|&b| b == b'=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                None => (body, None),
            };
            let exact = LONGS.iter().find(|l| l.0.as_bytes() == name);
            let cand: Vec<&(&str, u8, bool)> = match exact {
                Some(l) => vec![l],
                None => LONGS
                    .iter()
                    .filter(|l| l.0.as_bytes().starts_with(name))
                    .collect(),
            };
            let shown = String::from_utf8_lossy(&a).to_string();
            if cand.is_empty() {
                usage_error(&format!("unrecognized option '{}'", shown));
            }
            if cand.len() > 1 {
                usage_error(&format!("option '{}' is ambiguous", shown));
            }
            let &(lname, code, takes) = cand[0];
            let mut val = val;
            if takes {
                if val.is_none() {
                    if i + 1 < argv.len() {
                        i += 1;
                        val = Some(argv[i].clone());
                    } else {
                        usage_error(&format!("option '--{}' requires an argument", lname));
                    }
                }
            } else if val.is_some() {
                usage_error(&format!("option '--{}' doesn't allow an argument", lname));
            }
            apply(&mut cfg, code, val);
            i += 1;
        } else {
            let mut j = 1;
            while j < a.len() {
                let c = a[j];
                match short_takes_arg(c) {
                    None => usage_error(&format!("invalid option -- {}", c as char)),
                    Some(false) => apply(&mut cfg, c, None),
                    Some(true) => {
                        let val = if j + 1 < a.len() {
                            a[j + 1..].to_vec()
                        } else if i + 1 < argv.len() {
                            i += 1;
                            argv[i].clone()
                        } else {
                            usage_error(&format!("option requires an argument -- {}", c as char));
                        };
                        apply(&mut cfg, c, Some(val));
                        break;
                    }
                }
                j += 1;
            }
            i += 1;
        }
    }
    cfg
}

enum SentMode {
    Whole,
    Newline,
    Re(Regex, bool),
}

struct Ctx {
    sent: SentMode,
    word: Regex,
    only: Option<HashSet<Vec<u8>>>,
    ignore: Option<HashSet<Vec<u8>>>,
    ignore_case: bool,
    auto_ref: bool,
    input_ref: bool,
}

struct Occ {
    left: Vec<u8>,
    kw: Vec<u8>,
    right: Vec<u8>,
    reff: Option<Vec<u8>>,
    key: Vec<u8>,
}

fn compile(pat: &[u8]) -> Regex {
    let s = String::from_utf8_lossy(pat).to_string();
    match regex::bytes::RegexBuilder::new(&format!("(?m){}", s)).build() {
        Ok(r) => r,
        Err(e) => die(&format!("{}", e)),
    }
}

fn read_word_list(path: &[u8], fold_it: bool) -> HashSet<Vec<u8>> {
    let content = read_path(path).unwrap_or_else(|e| {
        die(&format!("{}: {}", String::from_utf8_lossy(path), os_msg(&e)))
    });
    content
        .split(|&b| b == b'\n')
        .map(|l| {
            if fold_it {
                l.iter().map(|&b| fold(b)).collect()
            } else {
                l.to_vec()
            }
        })
        .collect()
}

fn read_path(path: &[u8]) -> io::Result<Vec<u8>> {
    let mut buf = Vec::new();
    if path == b"-" {
        io::stdin().read_to_end(&mut buf)?;
    } else {
        let p = std::path::Path::new(OsStr::from_bytes(path));
        File::open(p)?.read_to_end(&mut buf)?;
    }
    Ok(buf)
}

fn build_ctx(cfg: &Cfg) -> Ctx {
    let gnu = !cfg.trad;
    let sent = match &cfg.sent {
        Some(s) if s.is_empty() => SentMode::Whole,
        Some(s) => SentMode::Re(compile(s), false),
        None => {
            if gnu && !cfg.input_ref {
                SentMode::Re(compile(DEFAULT_SENT.as_bytes()), true)
            } else {
                SentMode::Newline
            }
        }
    };
    let word = match &cfg.word {
        Some(w) if !w.is_empty() => compile(w),
        _ => {
            if let Some(bf) = &cfg.break_file {
                let content = read_path(bf).unwrap_or_else(|e| {
                    die(&format!("{}: {}", String::from_utf8_lossy(bf), os_msg(&e)))
                });
                let mut set: HashSet<u8> = content.iter().copied().collect();
                if !gnu {
                    set.insert(b' ');
                    set.insert(b'\t');
                    set.insert(b'\n');
                }
                let mut pat = String::from("(?-u)[");
                if set.is_empty() {
                    pat.push_str("\\x00-\\xff");
                } else {
                    pat.push_str("^");
                    let mut v: Vec<u8> = set.into_iter().collect();
                    v.sort();
                    for b in v {
                        pat.push_str(&format!("\\x{:02x}", b));
                    }
                }
                pat.push_str("]+");
                compile(pat.as_bytes())
            } else if gnu {
                compile(b"(?-u)\\w+")
            } else {
                compile(b"(?-u)[^ \\t\\n]+")
            }
        }
    };
    let only = cfg
        .only_file
        .as_ref()
        .map(|p| read_word_list(p, cfg.ignore_case));
    let ignore = cfg
        .ignore_file
        .as_ref()
        .map(|p| read_word_list(p, cfg.ignore_case));
    Ctx {
        sent,
        word,
        only,
        ignore,
        ignore_case: cfg.ignore_case,
        auto_ref: cfg.auto_ref,
        input_ref: cfg.input_ref,
    }
}

fn gather(text: &[u8], name: &[u8], ctx: &Ctx, occs: &mut Vec<Occ>) {
    let len = text.len();
    let mut sents: Vec<(usize, usize)> = Vec::new();
    match &ctx.sent {
        SentMode::Whole => sents.push((0, len)),
        SentMode::Newline => {
            let mut s = 0;
            for (i, &b) in text.iter().enumerate() {
                if b == b'\n' {
                    sents.push((s, i));
                    s = i + 1;
                }
            }
            if s < len {
                sents.push((s, len));
            }
        }
        SentMode::Re(re, is_def) => {
            let mut prev = 0;
            for m in re.find_iter(text) {
                if m.start() == m.end() {
                    continue;
                }
                let e = if *is_def { m.start() + 1 } else { m.start() };
                sents.push((prev, e));
                prev = m.end();
            }
            sents.push((prev, len));
        }
    }
    // line counting state for automatic references
    let mut lpos = 0usize;
    let mut lno = 0usize;
    for (s, e) in sents {
        if s >= e {
            continue;
        }
        let mut ws = s;
        let mut refb: Option<Vec<u8>> = None;
        if ctx.input_ref && (s == 0 || text[s - 1] == b'\n') {
            let mut k = s;
            while k < e && !is_ws(text[k]) {
                k += 1;
            }
            refb = Some(text[s..k].to_vec());
            ws = k;
        }
        for m in ctx.word.find_iter(&text[ws..e]) {
            let ks = ws + m.start();
            let ke = ws + m.end();
            if ks == ke {
                continue;
            }
            let kw = &text[ks..ke];
            let folded: Vec<u8> = if ctx.ignore_case {
                kw.iter().map(|&b| fold(b)).collect()
            } else {
                kw.to_vec()
            };
            if let Some(o) = &ctx.only {
                if !o.contains(&folded) {
                    continue;
                }
            }
            if let Some(ig) = &ctx.ignore {
                if ig.contains(&folded) {
                    continue;
                }
            }
            let reff = if ctx.auto_ref {
                while lpos < ks {
                    if text[lpos] == b'\n' {
                        lno += 1;
                    }
                    lpos += 1;
                }
                let mut r = name.to_vec();
                r.extend_from_slice(format!(":{}", lno + 1).as_bytes());
                Some(r)
            } else {
                refb.clone()
            };
            let right = &text[ke..e];
            let mut key = kw.to_vec();
            key.extend_from_slice(right);
            if ctx.ignore_case {
                key = key.iter().map(|&b| fold(b)).collect();
            }
            occs.push(Occ {
                left: text[s..ks].to_vec(),
                kw: kw.to_vec(),
                right: right.to_vec(),
                reff,
                key,
            });
        }
    }
}

fn spaces(out: &mut Vec<u8>, n: usize) {
    out.extend(std::iter::repeat(b' ').take(n));
}

fn tex_escape(out: &mut Vec<u8>, s: &[u8]) {
    for &b in s {
        match b {
            b'\\' => out.extend_from_slice(b"\\backslash{}"),
            b'$' | b'%' | b'&' | b'#' | b'_' => {
                out.push(b'\\');
                out.push(b);
            }
            b'{' => out.extend_from_slice(b"\\$\\{\\$"),
            b'}' => out.extend_from_slice(b"\\$\\}\\$"),
            b'^' => out.extend_from_slice(b"^\\{ \\}"),
            b'~' => out.extend_from_slice(b"~\\{ \\}"),
            _ if b < 0x20 || b >= 0x7f => out.push(b' '),
            _ => out.push(b),
        }
    }
}

fn roff_escape(out: &mut Vec<u8>, s: &[u8]) {
    for &b in s {
        match b {
            b'"' => out.extend_from_slice(b"\"\""),
            _ if is_ws(b) || b < 0x20 || b == 0x7f => out.push(b' '),
            _ => out.push(b),
        }
    }
}

fn emit(occs: &[Occ], cfg: &Cfg, right_ref: bool, w: &mut dyn Write) -> io::Result<()> {
    let has_ref = cfg.auto_ref || cfg.input_ref;
    let refw = if has_ref {
        occs.iter()
            .map(|o| o.reff.as_ref().map_or(0, |r| r.len()))
            .max()
            .unwrap_or(0)
    } else {
        0
    };
    let weff = if cfg.fmt == Fmt::Dumb && has_ref && !right_ref {
        cfg.width.saturating_sub(refw + cfg.gap)
    } else {
        cfg.width
    };
    let a = (weff + 1) / 2;
    let f = &cfg.trunc;
    let mut out: Vec<u8> = Vec::new();
    for o in occs {
        let empty = Vec::new();
        let reff = o.reff.as_ref().unwrap_or(&empty);
        match cfg.fmt {
            Fmt::Roff => {
                out.push(b'.');
                out.extend_from_slice(&cfg.macro_name);
                out.extend_from_slice(b" \"\" \"");
                roff_escape(&mut out, &squash_keep(&o.left));
                out.extend_from_slice(b"\" \"");
                let mut kr = squash_keep(&o.kw);
                kr.extend_from_slice(&squash_keep(&o.right));
                roff_escape(&mut out, &kr);
                out.extend_from_slice(b"\" \"\" \"");
                roff_escape(&mut out, reff);
                out.extend_from_slice(b"\"");
            }
            Fmt::Tex => {
                out.push(b'\\');
                out.extend_from_slice(&cfg.macro_name);
                out.extend_from_slice(b" {}{");
                tex_escape(&mut out, &o.left);
                out.extend_from_slice(b"}{");
                tex_escape(&mut out, &o.kw);
                out.extend_from_slice(b"}{");
                tex_escape(&mut out, &o.right);
                out.extend_from_slice(b"}{}");
                if has_ref {
                    out.push(b'{');
                    tex_escape(&mut out, reff);
                    out.push(b'}');
                }
            }
            Fmt::Dumb => {
                let lc0 = squash(&o.left);
                let lc: Vec<u8> = lc0.iter().skip_while(|&&b| b == b' ').copied().collect();
                let rc0 = squash(&o.right);
                let rc: Vec<u8> = rc0[..rc0.iter().rposition(|&b| b != b' ').map_or(0, |p| p + 1)].to_vec();
                let kw = squash(&o.kw);
                let mut line: Vec<u8> = Vec::new();
                if lc.len() <= a {
                    spaces(&mut line, a - lc.len());
                    line.extend_from_slice(&lc);
                } else if !f.is_empty() && a >= f.len() {
                    line.extend_from_slice(f);
                    line.extend_from_slice(&lc[lc.len() - (a - f.len())..]);
                } else {
                    line.extend_from_slice(&lc[lc.len() - a..]);
                }
                spaces(&mut line, cfg.gap);
                line.extend_from_slice(&kw);
                let used = (a + cfg.gap + kw.len()) as isize;
                let avail = weff as isize - used;
                if !rc.is_empty() {
                    if avail <= 0 {
                        line.extend_from_slice(f);
                    } else if rc.len() as isize <= avail {
                        line.extend_from_slice(&rc);
                    } else {
                        let av = avail as usize;
                        if av >= f.len() {
                            line.extend_from_slice(&rc[..av - f.len()]);
                            line.extend_from_slice(f);
                        } else {
                            line.extend_from_slice(&rc[..av]);
                        }
                    }
                }
                if has_ref {
                    if right_ref {
                        let mut pre = reff.clone();
                        if cfg.auto_ref {
                            pre.push(b':');
                        }
                        let mut p2 = pre;
                        let pl = p2.len();
                        spaces(&mut p2, refw.saturating_sub(pl));
                        spaces(&mut p2, cfg.gap);
                        p2.extend_from_slice(&line);
                        line = p2;
                    } else {
                        let target = weff + cfg.gap;
                        if line.len() < target {
                            let ll = line.len();
                            spaces(&mut line, target - ll);
                        }
                        line.extend_from_slice(reff);
                    }
                }
                out.extend_from_slice(&line);
            }
        }
        out.push(b'\n');
        if out.len() > 1 << 16 {
            w.write_all(&out)?;
            out.clear();
        }
    }
    w.write_all(&out)
}

fn squash_keep(s: &[u8]) -> Vec<u8> {
    squash(s)
}

fn main() {
    let cfg = parse_args();
    let mut inputs: Vec<Vec<u8>> = Vec::new();
    let mut output: Option<Vec<u8>> = None;
    if cfg.trad {
        if cfg.operands.len() > 2 {
            usage_error(&format!(
                "extra operand '{}'",
                String::from_utf8_lossy(&cfg.operands[2])
            ));
        }
        if let Some(i) = cfg.operands.first() {
            inputs.push(i.clone());
        }
        if cfg.operands.len() == 2 {
            output = Some(cfg.operands[1].clone());
        }
    } else {
        inputs = cfg.operands.clone();
    }
    if inputs.is_empty() {
        inputs.push(b"-".to_vec());
    }
    let right_ref = cfg.right_set || cfg.trad;
    let ctx = build_ctx(&cfg);
    let mut occs: Vec<Occ> = Vec::new();
    let mut status = 0;
    for name in &inputs {
        match read_path(name) {
            Ok(text) => {
                let nm: Vec<u8> = if name.as_slice() == b"-" {
                    Vec::new()
                } else {
                    name.clone()
                };
                gather(&text, &nm, &ctx, &mut occs);
            }
            Err(e) => {
                eprintln!("ptx: {}: {}", String::from_utf8_lossy(name), os_msg(&e));
                status = 1;
            }
        }
    }
    occs.sort_by(|a, b| a.key.cmp(&b.key));
    let sink: Box<dyn Write> = match &output {
        Some(p) => match File::create(OsStr::from_bytes(p)) {
            Ok(f) => Box::new(f),
            Err(e) => die(&format!("{}: {}", String::from_utf8_lossy(p), os_msg(&e))),
        },
        None => Box::new(io::stdout()),
    };
    let mut w = BufWriter::new(sink);
    if emit(&occs, &cfg, right_ref, &mut w).is_err() {
        exit(1);
    }
    if w.flush().is_err() {
        exit(1);
    }
    exit(status);
}
