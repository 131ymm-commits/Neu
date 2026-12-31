// cut: a re-implementation of GNU coreutils 9.7 `cut` (C locale).
use std::io::{self, BufRead, BufReader, Write};
use std::os::unix::ffi::OsStrExt;
use std::process;

unsafe extern "C" {
    fn signal(sig: i32, handler: usize) -> usize;
}

const PROG: &str = "cut";
const HELP_TRY: &str = "Try 'cut --help' for more information.";

const HELP_TEXT: &str = "Usage: cut OPTION... [FILE]...
Print selected parts of lines from each FILE to standard output.

With no FILE, or when FILE is -, read standard input.

Mandatory arguments to long options are mandatory for short options too.
  -b, --bytes=LIST        select only these bytes
  -c, --characters=LIST   select only these characters
  -d, --delimiter=DELIM   use DELIM instead of TAB for field delimiter
  -f, --fields=LIST       select only these fields;  also print any line
                            that contains no delimiter character, unless
                            the -s option is specified
  -n                      (ignored)
      --complement        complement the set of selected bytes, characters
                            or fields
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

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Full documentation <https://www.gnu.org/software/coreutils/cut>
or available locally via: info '(coreutils) cut invocation'
";

const VERSION_TEXT: &str = "cut (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David M. Ihnat, David MacKenzie, and Jim Meyering.
";

#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    Undefined,
    Bytes,
    Chars,
    Fields,
}

const OPEN_END: u64 = u64::MAX;

fn die(msg: &str) -> ! {
    let stderr = io::stderr();
    let mut e = stderr.lock();
    let _ = writeln!(e, "{}: {}", PROG, msg);
    let _ = writeln!(e, "{}", HELP_TRY);
    process::exit(1);
}

fn strerr(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

fn quote(s: &[u8]) -> String {
    format!("'{}'", String::from_utf8_lossy(s))
}

struct Opts {
    mode: Mode,
    list_spec_seen: bool,
    ranges: Vec<(u64, u64)>,
    delim_specified: bool,
    delim: u8,
    output_delim: Option<Vec<u8>>,
    suppress: bool,
    complement: bool,
    zero: bool,
}

// Parse a single number token. Empty token means 0 (missing).
fn parse_num(tok: &[u8], mode: Mode) -> u64 {
    let mut v: u64 = 0;
    let mut overflow = false;
    for &c in tok {
        if !c.is_ascii_digit() {
            let what = if mode == Mode::Fields {
                format!("invalid field value {}", quote(tok))
            } else {
                format!("invalid byte/character position {}", quote(tok))
            };
            die(&what);
        }
        match v.checked_mul(10).and_then(|x| x.checked_add((c - b'0') as u64)) {
            Some(x) => v = x,
            None => overflow = true,
        }
    }
    if overflow {
        if mode == Mode::Fields {
            return OPEN_END - 1;
        }
        die(&format!(
            "byte/character offset {} is too large",
            quote(tok)
        ));
    }
    v
}

fn parse_list(spec: &[u8], mode: Mode) -> Vec<(u64, u64)> {
    let mut out = Vec::new();
    let zero_msg = if mode == Mode::Fields {
        "fields are numbered from 1"
    } else {
        "byte/character positions are numbered from 1"
    };
    for elem in spec.split(|&c| c == b',') {
        if let Some(d) = elem.iter().position(|&c| c == b'-') {
            let a = &elem[..d];
            let b = &elem[d + 1..];
            if a.is_empty() && b.is_empty() {
                die("invalid range with no endpoint: -");
            }
            if b.contains(&b'-') {
                die(if mode == Mode::Fields {
                    "invalid field range"
                } else {
                    "invalid byte or character range"
                });
            }
            let start = if a.is_empty() { 1 } else { parse_num(a, mode) };
            let end = if b.is_empty() { OPEN_END } else { parse_num(b, mode) };
            if start == 0 {
                die(zero_msg);
            }
            if end != OPEN_END && end == 0 {
                die(zero_msg);
            }
            if end < start {
                die("invalid decreasing range");
            }
            out.push((start, end));
        } else {
            let n = parse_num(elem, mode);
            if n == 0 {
                die(zero_msg);
            }
            out.push((n, n));
        }
    }
    out
}

// Sort, merge overlapping/adjacent ranges; apply complement.
fn normalize(mut r: Vec<(u64, u64)>, complement: bool) -> Vec<(u64, u64)> {
    r.sort();
    let mut merged: Vec<(u64, u64)> = Vec::new();
    for (s, e) in r {
        if let Some(last) = merged.last_mut() {
            if last.1 == OPEN_END || s <= last.1.saturating_add(1) {
                if e > last.1 {
                    last.1 = e;
                }
                continue;
            }
        }
        merged.push((s, e));
    }
    if !complement {
        return merged;
    }
    let mut gaps = Vec::new();
    let mut cur: u64 = 1;
    let mut done = false;
    for (s, e) in merged {
        if s > cur {
            gaps.push((cur, s - 1));
        }
        if e == OPEN_END {
            done = true;
            break;
        }
        cur = e + 1;
    }
    if !done {
        gaps.push((cur, OPEN_END));
    }
    gaps
}

#[inline]
fn is_sel(sel: &[(u64, u64)], idx: &mut usize, k: u64) -> bool {
    while *idx < sel.len() && sel[*idx].1 < k {
        *idx += 1;
    }
    *idx < sel.len() && sel[*idx].0 <= k
}

struct Cutter {
    mode: Mode,
    sel: Vec<(u64, u64)>,
    delim: u8,
    output_delim: Option<Vec<u8>>,
    suppress: bool,
    line_delim: u8,
}

impl Cutter {
    fn cut_line(&self, line: &[u8], out: &mut Vec<u8>) {
        match self.mode {
            Mode::Fields => self.cut_fields(line, out),
            _ => self.cut_bytes(line, out),
        }
        out.push(self.line_delim);
    }

    fn cut_bytes(&self, line: &[u8], out: &mut Vec<u8>) {
        let len = line.len() as u64;
        let mut first = true;
        for &(s, e) in &self.sel {
            if s > len {
                break;
            }
            let hi = if e < len { e } else { len };
            if !first {
                if let Some(d) = &self.output_delim {
                    out.extend_from_slice(d);
                }
            }
            first = false;
            out.extend_from_slice(&line[(s - 1) as usize..hi as usize]);
        }
    }

    fn cut_fields(&self, line: &[u8], out: &mut Vec<u8>) {
        let d = self.delim;
        if !line.contains(&d) {
            if !self.suppress {
                out.extend_from_slice(line);
            }
            return;
        }
        let odelim: Vec<u8> = match &self.output_delim {
            Some(s) => s.clone(),
            None => vec![d],
        };
        let mut idx = 0usize;
        let mut k: u64 = 0;
        let mut first = true;
        for field in line.split(|&c| c == d) {
            k += 1;
            if is_sel(&self.sel, &mut idx, k) {
                if !first {
                    out.extend_from_slice(&odelim);
                }
                first = false;
                out.extend_from_slice(field);
            }
        }
    }
}

// Err((is_write, error)): is_write tells whether the failure was on the output.
fn process<R: BufRead>(rd: &mut R, c: &Cutter, out: &mut Vec<u8>, w: &mut dyn Write) -> Result<(), (bool, io::Error)> {
    let mut buf: Vec<u8> = Vec::new();
    loop {
        buf.clear();
        let n = rd.read_until(c.line_delim, &mut buf).map_err(|e| (false, e))?;
        if n == 0 {
            break;
        }
        if buf.last() == Some(&c.line_delim) {
            buf.pop();
        }
        out.clear();
        c.cut_line(&buf, out);
        w.write_all(out).map_err(|e| (true, e))?;
    }
    Ok(())
}

fn main() {
    // Restore default SIGPIPE so that closed pipes terminate quietly, as GNU does.
    unsafe {
        signal(13, 0);
    }
    let args: Vec<Vec<u8>> = {
        use std::os::unix::ffi::OsStringExt;
        std::env::args_os().skip(1).map(|a| a.into_vec()).collect()
    };
    let posixly = std::env::var_os("POSIXLY_CORRECT").is_some();

    let mut o = Opts {
        mode: Mode::Undefined,
        list_spec_seen: false,
        ranges: Vec::new(),
        delim_specified: false,
        delim: b'\t',
        output_delim: None,
        suppress: false,
        complement: false,
        zero: false,
    };
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let long_opts: [(&str, u8); 10] = [
        ("bytes", 1),
        ("characters", 1),
        ("delimiter", 1),
        ("fields", 1),
        ("only-delimited", 0),
        ("output-delimiter", 1),
        ("complement", 0),
        ("zero-terminated", 0),
        ("help", 0),
        ("version", 0),
    ];

    let mut i = 0;
    let mut only_operands = false;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if only_operands || a.len() < 2 || a[0] != b'-' {
            if posixly {
                only_operands = true;
            }
            operands.push(a);
            continue;
        }
        if a == b"--" {
            only_operands = true;
            continue;
        }
        // Option name and optional attached argument.
        let mut opt_name: String;
        let mut opt_arg: Option<Vec<u8>>;
        let mut short_cluster: Option<Vec<u8>> = None;
        if a.starts_with(b"--") {
            let body = &a[2..];
            let (name, val) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                None => (body, None),
            };
            let name = String::from_utf8_lossy(name).to_string();
            let full = String::from_utf8_lossy(&a).to_string();
            let matches: Vec<usize> = if let Some(p) = long_opts.iter().position(|(n, _)| *n == name) {
                vec![p]
            } else {
                long_opts
                    .iter()
                    .enumerate()
                    .filter(|(_, (n, _))| n.starts_with(name.as_str()))
                    .map(|(p, _)| p)
                    .collect()
            };
            if matches.is_empty() {
                die_plain(&format!("unrecognized option '{}'", full));
            }
            if matches.len() > 1 {
                let mut m = format!("option '{}' is ambiguous; possibilities:", full);
                for &p in &matches {
                    m.push_str(&format!(" '--{}'", long_opts[p].0));
                }
                die_plain(&m);
            }
            let (lname, has_arg) = long_opts[matches[0]];
            opt_name = lname.to_string();
            if has_arg == 0 && val.is_some() {
                die_plain(&format!("option '--{}' doesn't allow an argument", lname));
            }
            if has_arg == 1 && val.is_none() {
                if i >= args.len() {
                    die_plain(&format!("option '--{}' requires an argument", lname));
                }
                opt_arg = Some(args[i].clone());
                i += 1;
            } else {
                opt_arg = val;
            }
        } else {
            // short options cluster
            short_cluster = Some(a[1..].to_vec());
            opt_name = String::new();
            opt_arg = None;
        }

        if let Some(cl) = short_cluster {
            let mut j = 0;
            while j < cl.len() {
                let c = cl[j];
                j += 1;
                let takes = matches!(c, b'b' | b'c' | b'd' | b'f');
                let known = takes || matches!(c, b'n' | b's' | b'z');
                if !known {
                    die_plain(&format!("invalid option -- '{}'", c as char));
                }
                let arg = if takes {
                    if j < cl.len() {
                        let v = cl[j..].to_vec();
                        j = cl.len();
                        Some(v)
                    } else if i < args.len() {
                        i += 1;
                        Some(args[i - 1].clone())
                    } else {
                        die_plain(&format!("option requires an argument -- '{}'", c as char));
                    }
                } else {
                    None
                };
                apply(&mut o, c, arg);
            }
            continue;
        }
        let code = match opt_name.as_str() {
            "bytes" => b'b',
            "characters" => b'c',
            "delimiter" => b'd',
            "fields" => b'f',
            "only-delimited" => b's',
            "output-delimiter" => b'O',
            "complement" => b'C',
            "zero-terminated" => b'z',
            "help" => b'h',
            "version" => b'V',
            _ => b'?',
        };
        opt_name.clear();
        if code == b'h' {
            print_and_exit(HELP_TEXT);
        }
        if code == b'V' {
            print_and_exit(VERSION_TEXT);
        }
        apply(&mut o, code, opt_arg.take());
    }

    if o.mode == Mode::Undefined {
        die("you must specify a list of bytes, characters, or fields");
    }
    if o.delim_specified && o.mode != Mode::Fields {
        die("an input delimiter may be specified only when operating on fields");
    }
    if o.suppress && o.mode != Mode::Fields {
        die("suppressing non-delimited lines makes sense\n\tonly when operating on fields");
    }

    let sel = normalize(std::mem::take(&mut o.ranges), o.complement);
    let cutter = Cutter {
        mode: o.mode,
        sel,
        delim: o.delim,
        output_delim: o.output_delim.clone(),
        suppress: o.suppress,
        line_delim: if o.zero { 0 } else { b'\n' },
    };

    if operands.is_empty() {
        operands.push(b"-".to_vec());
    }

    let stdout = io::stdout();
    let mut w = io::BufWriter::with_capacity(1 << 16, stdout.lock());
    let mut ok = true;
    let mut out = Vec::new();
    for name in &operands {
        let res: Result<(), (bool, io::Error)>;
        if name == b"-" {
            let stdin = io::stdin();
            let mut rd = BufReader::with_capacity(1 << 16, stdin.lock());
            res = process(&mut rd, &cutter, &mut out, &mut w);
        } else {
            let path = String::from_utf8_lossy(name).to_string();
            match std::fs::File::open(std::ffi::OsStr::from_bytes(name)) {
                Ok(f) => {
                    let mut rd = BufReader::with_capacity(1 << 16, f);
                    res = process(&mut rd, &cutter, &mut out, &mut w);
                }
                Err(e) => {
                    eprintln!("{}: {}: {}", PROG, path, strerr(&e));
                    ok = false;
                    continue;
                }
            }
        }
        if let Err((is_write, e)) = res {
            if is_write {
                eprintln!("{}: write error: {}", PROG, strerr(&e));
                process::exit(1);
            }
            eprintln!("{}: {}: {}", PROG, String::from_utf8_lossy(name), strerr(&e));
            ok = false;
        }
    }
    if let Err(e) = w.flush() {
        eprintln!("{}: write error: {}", PROG, strerr(&e));
        process::exit(1);
    }
    process::exit(if ok { 0 } else { 1 });
}

fn die_plain(msg: &str) -> ! {
    eprintln!("{}: {}", PROG, msg);
    eprintln!("{}", HELP_TRY);
    process::exit(1);
}

fn print_and_exit(text: &str) -> ! {
    let stdout = io::stdout();
    let mut l = stdout.lock();
    let _ = l.write_all(text.as_bytes());
    let _ = l.flush();
    process::exit(0);
}

fn apply(o: &mut Opts, c: u8, arg: Option<Vec<u8>>) {
    match c {
        b'b' | b'c' | b'f' => {
            let mode = match c {
                b'b' => Mode::Bytes,
                b'c' => Mode::Chars,
                _ => Mode::Fields,
            };
            if o.mode != Mode::Undefined {
                die("only one list may be specified");
            }
            o.mode = mode;
            o.list_spec_seen = true;
            let spec = arg.unwrap_or_default();
            o.ranges = parse_list(&spec, mode);
        }
        b'd' => {
            let a = arg.unwrap_or_default();
            if a.len() > 1 {
                die("the delimiter must be a single character");
            }
            o.delim = if a.is_empty() { 0 } else { a[0] };
            o.delim_specified = true;
        }
        b'n' => {}
        b's' => o.suppress = true,
        b'z' => o.zero = true,
        b'C' => o.complement = true,
        b'O' => {
            if o.output_delim.is_some() {
                die("multiple output delimiters specified");
            }
            o.output_delim = Some(arg.unwrap_or_default());
        }
        _ => {}
    }
}
