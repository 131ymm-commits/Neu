use std::ffi::OsStr;
use std::fs::File;
use std::io::{self, BufRead, BufReader, Write};
use std::os::unix::ffi::OsStrExt;
use std::process::exit;

#[derive(Clone, Copy, PartialEq)]
enum Mode {
    Undef,
    Bytes,
    Chars,
    Fields,
}

struct Opts {
    mode: Mode,
    ranges: Vec<(u64, u64)>,
    delim: u8,
    delim_specified: bool,
    out_delim: Option<Vec<u8>>,
    complement: bool,
    only_delim: bool,
    zero: bool,
}

const HINT: &str = "Try 'cut --help' for more information.";

const LONGS: &[(&str, bool, char)] = &[
    ("bytes", true, 'b'),
    ("characters", true, 'c'),
    ("delimiter", true, 'd'),
    ("fields", true, 'f'),
    ("complement", false, 'C'),
    ("only-delimited", false, 's'),
    ("output-delimiter", true, 'O'),
    ("zero-terminated", false, 'z'),
    ("help", false, 'H'),
    ("version", false, 'V'),
];

const HELP: &str = "Usage: cut OPTION... [FILE]...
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
";

const VERSION: &str = "cut (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David M. Ihnat, David MacKenzie, and Jim Meyering.
";

fn lossy(b: &[u8]) -> String {
    String::from_utf8_lossy(b).into_owned()
}

fn fatal(msg: &str) -> ! {
    eprintln!("cut: {}", msg);
    eprintln!("{}", HINT);
    exit(1)
}

fn strerror(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

/// Parse a run of ASCII digits as u64; overflow is reported as "too large".
fn parse_num(digits: &[u8], fields: bool) -> u64 {
    let mut v: u64 = 0;
    for &d in digits {
        match v.checked_mul(10).and_then(|x| x.checked_add((d - b'0') as u64)) {
            Some(x) => v = x,
            None => {
                let what = if fields {
                    "field number"
                } else {
                    "byte/character offset"
                };
                fatal(&format!("{} {} is too large", what, lossy(digits)));
            }
        }
    }
    v
}

/// Parse a LIST (as given to -b, -c or -f) into sorted, merged ranges.
fn parse_list(s: &[u8], fields: bool) -> Vec<(u64, u64)> {
    let mut ranges: Vec<(u64, u64)> = Vec::new();
    let n = s.len();
    let mut p = 0usize;
    let zero_msg = if fields {
        "fields are numbered from 1"
    } else {
        "byte/character positions are numbered from 1"
    };
    loop {
        let elem_start = p;
        let d1s = p;
        while p < n && s[p].is_ascii_digit() {
            p += 1;
        }
        let d1 = &s[d1s..p];
        let (lo, hi);
        if p < n && s[p] == b'-' {
            p += 1;
            let d2s = p;
            while p < n && s[p].is_ascii_digit() {
                p += 1;
            }
            let d2 = &s[d2s..p];
            if d1.is_empty() && d2.is_empty() {
                fatal("invalid range with no endpoint: -");
            }
            lo = if d1.is_empty() { 1 } else { parse_num(d1, fields) };
            hi = if d2.is_empty() {
                u64::MAX
            } else {
                parse_num(d2, fields)
            };
            if lo == 0 {
                fatal(zero_msg);
            }
            if hi < lo {
                fatal("invalid decreasing range");
            }
        } else {
            if d1.is_empty() {
                fatal(zero_msg);
            }
            lo = parse_num(d1, fields);
            hi = lo;
            if lo == 0 {
                fatal(zero_msg);
            }
        }
        if p < n && s[p] != b',' {
            let elem = lossy(&s[elem_start..]);
            if fields {
                fatal(&format!("invalid field value '{}'", elem));
            } else {
                fatal(&format!("invalid byte/character position '{}'", elem));
            }
        }
        ranges.push((lo, hi));
        if p >= n {
            break;
        }
        p += 1; // skip ','
    }
    ranges.sort();
    let mut merged: Vec<(u64, u64)> = Vec::new();
    for (lo, hi) in ranges {
        if let Some(last) = merged.last_mut() {
            if lo <= last.1 {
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

fn in_ranges(ranges: &[(u64, u64)], x: u64) -> bool {
    let idx = ranges.partition_point(|r| r.0 <= x);
    idx > 0 && ranges[idx - 1].1 >= x
}

fn apply(code: char, arg: Vec<u8>, o: &mut Opts, out_seen: &mut bool) {
    match code {
        'b' | 'c' | 'f' => {
            if o.mode != Mode::Undef {
                fatal("only one type of list may be specified");
            }
            o.mode = match code {
                'b' => Mode::Bytes,
                'c' => Mode::Chars,
                _ => Mode::Fields,
            };
            o.ranges = parse_list(&arg, code == 'f');
        }
        'd' => {
            if arg.len() > 1 {
                fatal("the delimiter must be a single character");
            }
            o.delim = arg.first().copied().unwrap_or(0);
            o.delim_specified = true;
        }
        'O' => {
            if *out_seen && o.out_delim.as_deref() != Some(arg.as_slice()) {
                fatal("multiple output delimiters specified");
            }
            *out_seen = true;
            o.out_delim = Some(arg);
        }
        'n' => {}
        's' => o.only_delim = true,
        'z' => o.zero = true,
        'C' => o.complement = true,
        'H' => {
            print!("{}", HELP);
            exit(0);
        }
        'V' => {
            print!("{}", VERSION);
            exit(0);
        }
        _ => {}
    }
}

fn parse_args(args: Vec<Vec<u8>>) -> (Opts, Vec<Vec<u8>>) {
    let mut o = Opts {
        mode: Mode::Undef,
        ranges: Vec::new(),
        delim: b'\t',
        delim_specified: false,
        out_delim: None,
        complement: false,
        only_delim: false,
        zero: false,
    };
    let mut out_seen = false;
    let mut files: Vec<Vec<u8>> = Vec::new();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut i = 0usize;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if a == b"--" {
            files.extend_from_slice(&args[i..]);
            break;
        }
        if a.starts_with(b"--") {
            let body = &a[2..];
            let (name, val) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                None => (body, None),
            };
            let name_s = lossy(name);
            let mut cands: Vec<&(&str, bool, char)> =
                LONGS.iter().filter(|l| l.0 == name_s).collect();
            if cands.is_empty() {
                cands = LONGS.iter().filter(|l| l.0.starts_with(&name_s)).collect();
            }
            if cands.is_empty() {
                fatal(&format!("unrecognized option '{}'", lossy(&a)));
            }
            if cands.len() > 1 {
                let list: String = cands.iter().map(|c| format!(" '--{}'", c.0)).collect();
                fatal(&format!(
                    "option '{}' is ambiguous; possibilities:{}",
                    lossy(&a),
                    list
                ));
            }
            let (lname, has_arg, code) = *cands[0];
            let arg = if has_arg {
                match val {
                    Some(v) => v,
                    None => {
                        if i < args.len() {
                            i += 1;
                            args[i - 1].clone()
                        } else {
                            fatal(&format!("option '--{}' requires an argument", lname));
                        }
                    }
                }
            } else {
                if val.is_some() {
                    fatal(&format!("option '--{}' doesn't allow an argument", lname));
                }
                Vec::new()
            };
            apply(code, arg, &mut o, &mut out_seen);
        } else if a.len() > 1 && a[0] == b'-' {
            let mut j = 1usize;
            while j < a.len() {
                let c = a[j];
                j += 1;
                match c {
                    b'b' | b'c' | b'd' | b'f' => {
                        let arg = if j < a.len() {
                            a[j..].to_vec()
                        } else if i < args.len() {
                            i += 1;
                            args[i - 1].clone()
                        } else {
                            fatal(&format!("option requires an argument -- '{}'", c as char));
                        };
                        apply(c as char, arg, &mut o, &mut out_seen);
                        break;
                    }
                    b'n' | b's' | b'z' => apply(c as char, Vec::new(), &mut o, &mut out_seen),
                    _ => {
                        let ch = String::from_utf8_lossy(&[c]).into_owned();
                        fatal(&format!("invalid option -- '{}'", ch));
                    }
                }
            }
        } else {
            if posix {
                files.extend_from_slice(&args[i - 1..]);
                break;
            }
            files.push(a);
        }
    }
    (o, files)
}

enum RErr {
    Read(io::Error),
    Write(io::Error),
}

fn write_fail(e: io::Error) -> ! {
    eprintln!("cut: write error: {}", strerror(&e));
    exit(1)
}

fn cut_bytes(line: &[u8], o: &Opts, w: &mut impl Write) -> io::Result<()> {
    let mut printed = false;
    let mut last: u64 = 0;
    for (idx, &b) in line.iter().enumerate() {
        let pos = idx as u64 + 1;
        if in_ranges(&o.ranges, pos) != o.complement {
            if printed && last + 1 != pos {
                if let Some(d) = &o.out_delim {
                    w.write_all(d)?;
                }
            }
            w.write_all(&[b])?;
            last = pos;
            printed = true;
        }
    }
    Ok(())
}

fn cut_fields(line: &[u8], o: &Opts, w: &mut impl Write) -> io::Result<()> {
    if !line.contains(&o.delim) {
        if !o.only_delim {
            w.write_all(line)?;
        }
        return Ok(());
    }
    let default_delim = [o.delim];
    let od: &[u8] = match &o.out_delim {
        Some(d) => d,
        None => &default_delim,
    };
    let mut printed = false;
    for (k, field) in line.split(|&c| c == o.delim).enumerate() {
        let pos = k as u64 + 1;
        if in_ranges(&o.ranges, pos) != o.complement {
            if printed {
                w.write_all(od)?;
            }
            w.write_all(field)?;
            printed = true;
        }
    }
    Ok(())
}

fn term(o: &Opts) -> u8 {
    if o.zero { 0 } else { b'\n' }
}

fn cut_reader<R: BufRead>(r: &mut R, o: &Opts, w: &mut impl Write) -> Result<(), RErr> {
    let t = term(o);
    let mut buf: Vec<u8> = Vec::new();
    loop {
        buf.clear();
        let n = r.read_until(t, &mut buf).map_err(RErr::Read)?;
        if n == 0 {
            break;
        }
        if buf.last() == Some(&t) {
            buf.pop();
        }
        let res = match o.mode {
            Mode::Fields => cut_fields(&buf, o, w),
            _ => cut_bytes(&buf, o, w),
        };
        res.map_err(RErr::Write)?;
        w.write_all(&[t]).map_err(RErr::Write)?;
    }
    Ok(())
}

fn main() {
    let args: Vec<Vec<u8>> = std::env::args_os().skip(1).map(|a| {
        std::os::unix::ffi::OsStringExt::into_vec(a)
    }).collect();
    let (o, files) = parse_args(args);
    if o.mode == Mode::Undef {
        fatal("you must specify a list of bytes, characters, or fields");
    }
    if o.delim_specified && o.mode != Mode::Fields {
        fatal("an input delimiter may be specified only when operating on fields");
    }
    if o.only_delim && o.mode != Mode::Fields {
        fatal("suppressing non-delimited lines makes sense\n\tonly when operating on fields");
    }

    let stdout = io::stdout();
    let mut w = io::BufWriter::with_capacity(64 * 1024, stdout.lock());
    let names: Vec<Vec<u8>> = if files.is_empty() {
        vec![b"-".to_vec()]
    } else {
        files
    };
    let mut status = 0;
    for name in names {
        let res = if name == b"-" {
            let stdin = io::stdin();
            let mut r = BufReader::with_capacity(64 * 1024, stdin.lock());
            cut_reader(&mut r, &o, &mut w)
        } else {
            match File::open(OsStr::from_bytes(&name)) {
                Ok(f) => {
                    let mut r = BufReader::with_capacity(64 * 1024, f);
                    cut_reader(&mut r, &o, &mut w)
                }
                Err(e) => {
                    eprintln!("cut: {}: {}", lossy(&name), strerror(&e));
                    status = 1;
                    continue;
                }
            }
        };
        match res {
            Ok(()) => {}
            Err(RErr::Write(e)) => write_fail(e),
            Err(RErr::Read(e)) => {
                eprintln!("cut: {}: {}", lossy(&name), strerror(&e));
                status = 1;
            }
        }
    }
    if let Err(e) = w.flush() {
        write_fail(e);
    }
    exit(status);
}
