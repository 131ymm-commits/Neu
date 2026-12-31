use std::ffi::OsString;
use std::fs::File;
use std::io::{self, BufRead, BufReader, Write};
use std::os::unix::ffi::OsStringExt;
use std::process::exit;

const PROG: &str = "paste";

const HELP: &str = "Usage: paste [OPTION]... [FILE]...
Write lines consisting of the sequentially corresponding lines from
each FILE, separated by TABs, to standard output.

With no FILE, or when FILE is -, read standard input.

Mandatory arguments to long options are mandatory for short options too.
  -d, --delimiters=LIST   reuse characters from LIST instead of TABs
  -s, --serial            paste one file at a time instead of in parallel
  -z, --zero-terminated   line delimiter is NUL, not newline
      --help     display this help and exit
      --version  output version information and exit

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Report any translation bugs to <https://translationproject.org/team/>
Full documentation <https://www.gnu.org/software/coreutils/paste>
or available locally via: info '(coreutils) paste invocation'
";

const VERSION: &str = "paste (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David M. Ihnat, David MacKenzie, and Jim Meyering.
";

fn fail(msg: &[u8]) -> ! {
    let mut e = io::stderr().lock();
    let _ = e.write_all(PROG.as_bytes());
    let _ = e.write_all(b": ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
    exit(1);
}

fn usage_error(msg: &[u8]) -> ! {
    let mut e = io::stderr().lock();
    let _ = e.write_all(PROG.as_bytes());
    let _ = e.write_all(b": ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\nTry 'paste --help' for more information.\n");
    exit(1);
}

fn strerror(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

/// Convert escape sequences of the delimiter list, as GNU paste does.
fn collapse_escapes(raw: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    let mut i = 0;
    while i < raw.len() {
        if raw[i] == b'\\' {
            if i + 1 >= raw.len() {
                let mut m = b"delimiter list ends with an unescaped backslash: ".to_vec();
                m.extend_from_slice(raw);
                fail(&m);
            }
            i += 1;
            match raw[i] {
                b'0' => out.push(0),
                b'\\' => out.push(b'\\'),
                b'n' => out.push(b'\n'),
                b't' => out.push(b'\t'),
                c => {
                    out.push(b'\\');
                    out.push(c);
                }
            }
        } else {
            out.push(raw[i]);
        }
        i += 1;
    }
    out
}

enum Input {
    Stdin,
    File(BufReader<File>),
    Done,
}

/// Read one item (up to `delim`, delimiter removed). Returns None at end of input.
fn read_item(src: &mut Input, delim: u8, buf: &mut Vec<u8>, name: &[u8], failed: &mut bool) -> Option<()> {
    buf.clear();
    let r = match src {
        Input::Done => return None,
        Input::Stdin => io::stdin().lock().read_until(delim, buf),
        Input::File(f) => f.read_until(delim, buf),
    };
    match r {
        Ok(0) => {
            *src = Input::Done;
            None
        }
        Ok(_) => {
            if buf.last() == Some(&delim) {
                buf.pop();
            }
            Some(())
        }
        Err(e) => {
            let mut m = name.to_vec();
            m.extend_from_slice(b": ");
            m.extend_from_slice(strerror(&e).as_bytes());
            fail_soft(&m);
            *failed = true;
            *src = Input::Done;
            None
        }
    }
}

fn fail_soft(msg: &[u8]) {
    let mut e = io::stderr().lock();
    let _ = e.write_all(PROG.as_bytes());
    let _ = e.write_all(b": ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
}

fn write_err(e: io::Error) -> ! {
    let _ = e;
    fail(b"write error");
}

fn main() {
    let mut args: Vec<OsString> = std::env::args_os().skip(1).collect();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();

    let mut serial = false;
    let mut zero = false;
    let mut delims: Vec<u8> = b"\t".to_vec();
    let mut operands: Vec<Vec<u8>> = Vec::new();

    let longs: [(&str, u8); 5] = [
        ("serial", b's'),
        ("delimiters", b'd'),
        ("zero-terminated", b'z'),
        ("help", b'h'),
        ("version", b'v'),
    ];
    // (short option, takes argument)

    let mut idx = 0;
    while idx < args.len() {
        let arg = std::mem::take(&mut args[idx]).into_vec();
        idx += 1;
        let apply = |c: u8, optarg: Option<Vec<u8>>,
                     serial: &mut bool, zero: &mut bool, delims: &mut Vec<u8>| {
            match c {
                b's' => *serial = true,
                b'z' => *zero = true,
                b'd' => {
                    let raw = optarg.unwrap_or_default();
                    *delims = collapse_escapes(&raw);
                }
                b'h' => {
                    print_and_exit(HELP);
                }
                b'v' => {
                    print_and_exit(VERSION);
                }
                _ => {}
            }
        };
        if arg == b"--" {
            while idx < args.len() {
                operands.push(std::mem::take(&mut args[idx]).into_vec());
                idx += 1;
            }
            break;
        }
        if arg.starts_with(b"--") {
            let body = &arg[2..];
            let (name, val) = match body.iter().position(|&b| b == b'=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                None => (body, None),
            };
            let exact = longs.iter().find(|(n, _)| n.as_bytes() == name);
            let found = match exact {
                Some(x) => Some(*x),
                None => {
                    let cands: Vec<_> = longs
                        .iter()
                        .filter(|(n, _)| n.as_bytes().starts_with(name))
                        .copied()
                        .collect();
                    if cands.len() == 1 && !name.is_empty() {
                        Some(cands[0])
                    } else {
                        None
                    }
                }
            };
            let (lname, c) = match found {
                Some(x) => x,
                None => {
                    let mut m = b"unrecognized option '--".to_vec();
                    m.extend_from_slice(body);
                    m.push(b'\'');
                    usage_error(&m);
                }
            };
            let needs = c == b'd';
            let none_arg = matches!(c, b's' | b'z' | b'h' | b'v');
            if none_arg && val.is_some() {
                let m = format!("option '--{}' doesn't allow an argument", lname);
                usage_error(m.as_bytes());
            }
            if needs {
                let optarg = match val {
                    Some(v) => v,
                    None => {
                        if idx < args.len() {
                            idx += 1;
                            args[idx - 1].clone().into_vec()
                        } else {
                            let m = format!("option '--{}' requires an argument", lname);
                            usage_error(m.as_bytes());
                        }
                    }
                };
                apply(c, Some(optarg), &mut serial, &mut zero, &mut delims);
            } else {
                apply(c, None, &mut serial, &mut zero, &mut delims);
            }
        } else if arg.len() > 1 && arg[0] == b'-' {
            let mut i = 1;
            while i < arg.len() {
                let c = arg[i];
                i += 1;
                if c == b'd' {
                    let optarg = if i < arg.len() {
                        let v = arg[i..].to_vec();
                        i = arg.len();
                        v
                    } else if idx < args.len() {
                        idx += 1;
                        args[idx - 1].clone().into_vec()
                    } else {
                        usage_error(b"option requires an argument -- 'd'");
                    };
                    apply(c, Some(optarg), &mut serial, &mut zero, &mut delims);
                } else if matches!(c, b's' | b'z') {
                    apply(c, None, &mut serial, &mut zero, &mut delims);
                } else {
                    let mut m = b"invalid option -- '".to_vec();
                    m.push(c);
                    m.push(b'\'');
                    usage_error(&m);
                }
            }
        } else {
            operands.push(arg);
            if posix {
                while idx < args.len() {
                    operands.push(std::mem::take(&mut args[idx]).into_vec());
                    idx += 1;
                }
                break;
            }
        }
    }

    if operands.is_empty() {
        operands.push(b"-".to_vec());
    }

    let delim_line = if zero { 0u8 } else { b'\n' };
    let mut failed = false;
    let mut inputs: Vec<Input> = Vec::with_capacity(operands.len());
    for name in &operands {
        if name.as_slice() == b"-" {
            inputs.push(Input::Stdin);
        } else {
            match File::open(OsString::from_vec(name.clone())) {
                Ok(f) => inputs.push(Input::File(BufReader::with_capacity(1 << 16, f))),
                Err(e) => {
                    let mut m = name.clone();
                    m.extend_from_slice(b": ");
                    m.extend_from_slice(strerror(&e).as_bytes());
                    fail_soft(&m);
                    failed = true;
                    inputs.push(Input::Done);
                }
            }
        }
    }

    let stdout = io::stdout();
    let mut out = io::BufWriter::with_capacity(1 << 16, stdout.lock());
    let mut buf = Vec::new();
    let n = inputs.len();
    let dl = delims.len();
    let sep = |out: &mut io::BufWriter<io::StdoutLock>, k: usize| -> io::Result<()> {
        if dl > 0 {
            out.write_all(&delims[k % dl..k % dl + 1])?;
        }
        Ok(())
    };
    let res: io::Result<()> = (|| {
        if serial {
            for (fi, src) in inputs.iter_mut().enumerate() {
                let name = &operands[fi];
                let mut k = 0usize;
                let mut first = true;
                while read_item(src, delim_line, &mut buf, name, &mut failed).is_some() {
                    if !first {
                        sep(&mut out, k)?;
                        k += 1;
                    }
                    first = false;
                    out.write_all(&buf)?;
                }
                if !first {
                    out.write_all(&[delim_line])?;
                }
            }
        } else {
            let mut items: Vec<Vec<u8>> = vec![Vec::new(); n];
            loop {
                let mut any = false;
                for (fi, src) in inputs.iter_mut().enumerate() {
                    if read_item(src, delim_line, &mut buf, &operands[fi], &mut failed).is_some() {
                        any = true;
                        items[fi].clear();
                        items[fi].extend_from_slice(&buf);
                    } else {
                        items[fi].clear();
                    }
                }
                if !any {
                    break;
                }
                for fi in 0..n {
                    if fi > 0 {
                        sep(&mut out, fi - 1)?;
                    }
                    out.write_all(&items[fi])?;
                }
                out.write_all(&[delim_line])?;
            }
        }
        out.flush()
    })();
    if let Err(e) = res {
        write_err(e);
    }
    drop(out);
    if failed {
        exit(1);
    }
}

fn print_and_exit(text: &str) -> ! {
    let mut o = io::stdout().lock();
    let _ = o.write_all(text.as_bytes());
    let _ = o.flush();
    exit(0);
}
