use std::env;
use std::ffi::OsString;
use std::fs::File;
use std::io::{self, BufRead, BufReader, BufWriter, Write};
use std::os::unix::ffi::OsStringExt;
use std::process::exit;

const PROG: &str = "cut";

const HELP: &str = "Usage: cut OPTION... [FILE]...
Print selected parts of lines from each FILE to standard output.

  -b, --bytes=LIST        select only these bytes
  -c, --characters=LIST   select only these characters
  -d, --delimiter=DELIM   use DELIM instead of TAB for field delimiter
  -f, --fields=LIST       select only these fields;  also print any line
                            that contains no delimiter character, unless
                            the -s option is specified
  -n                      (ignored)
  -s, --only-delimited    do not print lines not containing delimiters
      --output-delimiter=STRING  use STRING as the output delimiter
                            the default is to use the input delimiter
  -z, --zero-terminated    line delimiter is NUL, not newline
      --help     display this help and exit
      --version  output version information and exit

Use one, and only one of -b, -c or -f.  Each LIST is made up of one
range, or many ranges separated by commas.  Selected input is written
in the same order that it is read, and is written exactly once.
Each range is one of:

  N     N'th byte, character or field, counted from 1
  N-    from N'th byte, character or field, to end of line
  N-M   from N'th to M'th (included) byte, character or field
  -M    from first to M'th (included) byte, character or field

With no FILE, or when FILE is -, read standard input.

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Report any translation bugs to <https://translationproject.org/team/>
Full documentation <https://www.gnu.org/software/coreutils/cut>
or available locally via: info '(coreutils) cut invocation'
";

const VERSION: &str = "cut (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David M. Ihnat and David MacKenzie.
";

unsafe extern "C" {
    fn signal(signum: i32, handler: usize) -> usize;
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    Bytes,
    Chars,
    Fields,
}

/// Print a fatal error followed by the "Try --help" hint, exit 1.
fn usage_error(msg: &str) -> ! {
    eprintln!("{}: {}", PROG, msg);
    eprintln!("Try '{} --help' for more information.", PROG);
    exit(1)
}

fn quote(s: &[u8]) -> String {
    format!("'{}'", String::from_utf8_lossy(s))
}

fn parse_num(s: &[u8], mode: Mode, whole: &[u8]) -> u64 {
    if s.is_empty() || !s.iter().all(|c| c.is_ascii_digit()) {
        let _ = mode;
        usage_error(&format!(
            "invalid byte/character position {}",
            quote(whole)
        ));
    }
    s.iter().fold(0u64, |acc, &c| {
        acc.saturating_mul(10).saturating_add((c - b'0') as u64)
    })
}

fn zero_error(mode: Mode) -> ! {
    if mode == Mode::Fields {
        usage_error("fields are numbered from 1")
    } else {
        usage_error("byte/character positions are numbered from 1")
    }
}

/// Parse a LIST into a sorted, merged vector of inclusive (lo, hi) ranges.
fn parse_list(spec: &[u8], mode: Mode) -> Vec<(u64, u64)> {
    let mut ranges: Vec<(u64, u64)> = Vec::new();
    for elem in spec.split(|&c| c == b',') {
        if elem.is_empty() {
            zero_error(mode);
        }
        let (lo, hi) = if elem[0] == b'-' {
            if elem.len() == 1 {
                usage_error("invalid range with no endpoint: -");
            }
            let hi = parse_num(&elem[1..], mode, elem);
            if hi == 0 {
                zero_error(mode);
            }
            (1, hi)
        } else {
            match elem.iter().position(|&c| c == b'-') {
                None => {
                    let lo = parse_num(elem, mode, elem);
                    if lo == 0 {
                        zero_error(mode);
                    }
                    (lo, lo)
                }
                Some(p) => {
                    let lo = parse_num(&elem[..p], mode, elem);
                    if lo == 0 {
                        zero_error(mode);
                    }
                    let rest = &elem[p + 1..];
                    let hi = if rest.is_empty() {
                        u64::MAX
                    } else {
                        if !rest.iter().all(|c| c.is_ascii_digit()) {
                            usage_error("invalid byte or character range");
                        }
                        let h = parse_num(rest, mode, elem);
                        if h == 0 {
                            zero_error(mode);
                        }
                        if h < lo {
                            usage_error("invalid decreasing range");
                        }
                        h
                    };
                    (lo, hi)
                }
            }
        };
        ranges.push((lo, hi));
    }
    ranges.sort();
    let mut merged: Vec<(u64, u64)> = Vec::new();
    for (lo, hi) in ranges {
        if let Some(last) = merged.last_mut() {
            if lo <= last.1.saturating_add(1) {
                if hi > last.1 {
                    last.1 = hi;
                }
                continue;
            }
        }
        merged.push((lo, hi));
    }
    merged
}

/// Complement of merged ranges over 1..=MAX.
fn complement(ranges: &[(u64, u64)]) -> Vec<(u64, u64)> {
    let mut out = Vec::new();
    let mut next: u64 = 1;
    for &(lo, hi) in ranges {
        if lo > next {
            out.push((next, lo - 1));
        }
        if hi == u64::MAX {
            return out;
        }
        next = hi + 1;
    }
    out.push((next, u64::MAX));
    out
}

struct Config {
    mode: Mode,
    ranges: Vec<(u64, u64)>, // effective (already complemented if requested)
    delim: u8,
    out_delim: Option<Vec<u8>>,
    suppress: bool,
    eol: u8,
}

fn cut_chars(line: &[u8], cfg: &Config, out: &mut Vec<u8>) {
    let len = line.len() as u64;
    let mut printed = false;
    for &(lo, hi) in &cfg.ranges {
        if lo > len {
            break;
        }
        let end = hi.min(len);
        if printed {
            if let Some(d) = &cfg.out_delim {
                out.extend_from_slice(d);
            }
        }
        out.extend_from_slice(&line[(lo - 1) as usize..end as usize]);
        printed = true;
    }
}

fn cut_fields(line: &[u8], has_delim: bool, cfg: &Config, out: &mut Vec<u8>) {
    if !has_delim {
        if !cfg.suppress {
            out.extend_from_slice(line);
            out.push(cfg.eol);
        }
        return;
    }
    let mut ptr = 0usize;
    let mut k: u64 = 0;
    let mut printed = false;
    for field in line.split(|&c| c == cfg.delim) {
        k += 1;
        while ptr < cfg.ranges.len() && cfg.ranges[ptr].1 < k {
            ptr += 1;
        }
        if ptr == cfg.ranges.len() {
            break;
        }
        if cfg.ranges[ptr].0 <= k {
            if printed {
                match &cfg.out_delim {
                    Some(d) => out.extend_from_slice(d),
                    None => out.push(cfg.delim),
                }
            }
            out.extend_from_slice(field);
            printed = true;
        }
    }
    out.push(cfg.eol);
}

/// Process one input stream. Returns Err(message) on read failure.
fn process<R: BufRead, W: Write>(
    mut input: R,
    out: &mut W,
    cfg: &Config,
) -> Result<(), Failure> {
    let mut buf: Vec<u8> = Vec::with_capacity(8192);
    let mut res: Vec<u8> = Vec::with_capacity(8192);
    loop {
        buf.clear();
        let n = match input.read_until(cfg.eol, &mut buf) {
            Ok(n) => n,
            Err(e) => return Err(Failure::Read(e)),
        };
        if n == 0 {
            break;
        }
        let has_eol = buf.last() == Some(&cfg.eol);
        let line: &[u8] = if has_eol { &buf[..buf.len() - 1] } else { &buf[..] };
        res.clear();
        match cfg.mode {
            Mode::Fields => {
                let has_delim = line.contains(&cfg.delim);
                cut_fields(line, has_delim, cfg, &mut res);
            }
            _ => {
                cut_chars(line, cfg, &mut res);
                res.push(cfg.eol);
            }
        }
        if let Err(e) = out.write_all(&res) {
            return Err(Failure::Write(e));
        }
    }
    Ok(())
}

enum Failure {
    Read(io::Error),
    Write(io::Error),
}

fn strerror(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

fn main() {
    unsafe {
        signal(13, 0); // SIGPIPE -> SIG_DFL, like GNU tools
    }
    let args: Vec<Vec<u8>> = env::args_os().skip(1).map(OsStringExt::into_vec).collect();
    let posix = env::var_os("POSIXLY_CORRECT").is_some();

    let longs: [(&str, bool); 10] = [
        ("bytes", true),
        ("characters", true),
        ("delimiter", true),
        ("fields", true),
        ("only-delimited", false),
        ("output-delimiter", true),
        ("complement", false),
        ("zero-terminated", false),
        ("help", false),
        ("version", false),
    ];

    let mut mode: Option<Mode> = None;
    let mut ranges: Vec<(u64, u64)> = Vec::new();
    let mut delim: u8 = b'\t';
    let mut delim_specified = false;
    let mut out_delim: Option<Vec<u8>> = None;
    let mut suppress = false;
    let mut zero = false;
    let mut want_complement = false;
    let mut operands: Vec<Vec<u8>> = Vec::new();

    // Apply one option; `name` is the short letter or long option name.
    let mut apply = |name: &str, value: Option<Vec<u8>>| match name {
        "b" | "c" | "f" | "bytes" | "characters" | "fields" => {
            let (m, v) = match name {
                "b" | "bytes" => (Mode::Bytes, value.unwrap_or_default()),
                "c" | "characters" => (Mode::Chars, value.unwrap_or_default()),
                _ => (Mode::Fields, value.unwrap_or_default()),
            };
            if mode.is_some() {
                usage_error("only one list may be specified");
            }
            mode = Some(m);
            ranges = parse_list(&v, m);
        }
        "d" | "delimiter" => {
            let v = value.unwrap_or_default();
            if v.len() > 1 {
                usage_error("the delimiter must be a single character");
            }
            delim = v.first().copied().unwrap_or(0);
            delim_specified = true;
        }
        "n" => {}
        "s" | "only-delimited" => suppress = true,
        "z" | "zero-terminated" => zero = true,
        "complement" => want_complement = true,
        "output-delimiter" => {
            let v = value.unwrap_or_default();
            if let Some(prev) = &out_delim {
                if *prev != v {
                    usage_error("multiple output delimiters specified");
                }
            }
            out_delim = Some(v);
        }
        "help" => {
            print!("{}", HELP);
            exit(0);
        }
        "version" => {
            print!("{}", VERSION);
            exit(0);
        }
        _ => unreachable!(),
    };

    let mut i = 0;
    let mut only_operands = false;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if only_operands || a.len() < 2 || a[0] != b'-' {
            operands.push(a);
            if posix {
                only_operands = true;
            }
            continue;
        }
        if a == b"--" {
            only_operands = true;
            continue;
        }
        if a[1] == b'-' {
            // long option
            let body = &a[2..];
            let (name_part, eq_val): (&[u8], Option<Vec<u8>>) =
                match body.iter().position(|&c| c == b'=') {
                    Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                    None => (body, None),
                };
            let name = String::from_utf8_lossy(name_part).to_string();
            let full = String::from_utf8_lossy(&a).to_string();
            let exact = longs.iter().position(|(n, _)| *n == name);
            let idx = match exact {
                Some(x) => x,
                None => {
                    let cands: Vec<usize> = longs
                        .iter()
                        .enumerate()
                        .filter(|(_, (n, _))| n.starts_with(name.as_str()))
                        .map(|(x, _)| x)
                        .collect();
                    match cands.len() {
                        0 => usage_error(&format!("unrecognized option '{}'", full)),
                        1 => cands[0],
                        _ => {
                            let mut m = format!("option '--{}' is ambiguous; possibilities:", name);
                            for c in &cands {
                                m.push_str(&format!(" '--{}'", longs[*c].0));
                            }
                            usage_error(&m);
                        }
                    }
                }
            };
            let (lname, takes_arg) = longs[idx];
            let value = if takes_arg {
                match eq_val {
                    Some(v) => Some(v),
                    None => {
                        if i < args.len() {
                            i += 1;
                            Some(args[i - 1].clone())
                        } else {
                            usage_error(&format!("option '--{}' requires an argument", lname));
                        }
                    }
                }
            } else {
                if eq_val.is_some() {
                    usage_error(&format!("option '--{}' doesn't allow an argument", lname));
                }
                None
            };
            apply(lname, value);
        } else {
            // short option cluster
            let mut j = 1;
            while j < a.len() {
                let c = a[j];
                j += 1;
                let cs = (c as char).to_string();
                match c {
                    b'b' | b'c' | b'd' | b'f' => {
                        let value = if j < a.len() {
                            let v = a[j..].to_vec();
                            j = a.len();
                            v
                        } else if i < args.len() {
                            i += 1;
                            args[i - 1].clone()
                        } else {
                            usage_error(&format!("option requires an argument -- '{}'", cs));
                        };
                        apply(&cs, Some(value));
                    }
                    b'n' | b's' | b'z' => apply(&cs, None),
                    _ => usage_error(&format!(
                        "invalid option -- '{}'",
                        String::from_utf8_lossy(&[c])
                    )),
                }
            }
        }
    }
    let _ = want_complement;

    let mode = match mode {
        Some(m) => m,
        None => usage_error("you must specify a list of bytes, characters, or fields"),
    };
    if delim_specified && mode != Mode::Fields {
        usage_error("an input delimiter may be specified only when operating on fields");
    }
    if suppress && mode != Mode::Fields {
        usage_error("suppressing non-delimited lines makes sense\n\tonly when operating on fields");
    }

    let effective = if want_complement {
        complement(&ranges)
    } else {
        ranges
    };
    let eol = if zero { 0u8 } else { b'\n' };
    let cfg = Config {
        mode,
        ranges: effective,
        delim,
        out_delim,
        suppress,
        eol,
    };

    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(64 * 1024, stdout.lock());
    let mut status = 0;

    if operands.is_empty() {
        operands.push(b"-".to_vec());
    }
    for op in &operands {
        let name = String::from_utf8_lossy(op).to_string();
        let r = if op == b"-" {
            let stdin = io::stdin();
            let lock = stdin.lock();
            process(BufReader::with_capacity(64 * 1024, lock), &mut out, &cfg)
        } else {
            let path = OsString::from_vec(op.clone());
            match File::open(&path) {
                Ok(f) => process(BufReader::with_capacity(64 * 1024, f), &mut out, &cfg),
                Err(e) => {
                    eprintln!("{}: {}: {}", PROG, name, strerror(&e));
                    status = 1;
                    continue;
                }
            }
        };
        match r {
            Ok(()) => {}
            Err(Failure::Write(e)) => {
                eprintln!("{}: write error: {}", PROG, strerror(&e));
                exit(1);
            }
            Err(Failure::Read(e)) => {
                eprintln!("{}: {}: {}", PROG, name, strerror(&e));
                status = 1;
            }
        }
    }
    if out.flush().is_err() {
        eprintln!("{}: write error", PROG);
        exit(1);
    }
    exit(status);
}
