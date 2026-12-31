use std::env;
use std::ffi::OsStr;
use std::fs::File;
use std::io::{self, BufRead, BufReader, BufWriter, Write};
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::process::exit;

const HELP: &str = "Usage: paste [OPTION]... [FILE]...
Write lines consisting of the sequentially corresponding lines from
each FILE, separated by TABs, to standard output.

With no FILE, or when FILE is -, read standard input.

Mandatory arguments to long options are mandatory for short options too.
  -d, --delimiters=LIST   reuse characters from LIST instead of TABs
  -s, --serial            paste one file at a time instead of in parallel
  -z, --zero-terminated    line delimiter is NUL, not newline
      --help        display this help and exit
      --version     output version information and exit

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

const LONGS: [&str; 5] = ["delimiters", "help", "serial", "version", "zero-terminated"];

fn usage_err() -> ! {
    eprintln!("Try 'paste --help' for more information.");
    exit(1);
}

fn fatal(msg: &[u8]) -> ! {
    let mut e = io::stderr();
    let _ = e.write_all(b"paste: ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
    exit(1);
}

fn errstr(e: &io::Error) -> String {
    let s = e.to_string();
    match s.rfind(" (os error") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

/// Decode the escapes of a delimiter list.
fn collapse_escapes(list: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(list.len());
    let mut i = 0;
    while i < list.len() {
        let c = list[i];
        i += 1;
        if c != b'\\' {
            out.push(c);
            continue;
        }
        if i >= list.len() {
            let mut msg = b"delimiter list ends with an unescaped backslash: ".to_vec();
            msg.extend_from_slice(list);
            fatal(&msg);
        }
        let d = list[i];
        i += 1;
        match d {
            b'0' => out.push(0),
            b'\\' => out.push(b'\\'),
            b'n' => out.push(b'\n'),
            b't' => out.push(b'\t'),
            _ => {
                out.push(b'\\');
                out.push(d);
            }
        }
    }
    out
}

enum Src {
    Stdin,
    File(BufReader<File>),
    Failed,
}

struct Input {
    name: Vec<u8>,
    src: Src,
    done: bool,
}

impl Input {
    /// Reads the next item (without its terminator).  Ok(false) at end of input.
    fn read_item(&mut self, eol: u8, buf: &mut Vec<u8>) -> io::Result<bool> {
        buf.clear();
        let n = match &mut self.src {
            Src::Stdin => io::stdin().lock().read_until(eol, buf)?,
            Src::File(r) => r.read_until(eol, buf)?,
            Src::Failed => 0,
        };
        if n == 0 {
            return Ok(false);
        }
        if buf.last() == Some(&eol) {
            buf.pop();
        }
        Ok(true)
    }
}

fn report_read_error(name: &[u8], e: &io::Error) {
    let mut m = name.to_vec();
    m.extend_from_slice(b": ");
    m.extend_from_slice(errstr(e).as_bytes());
    fatal_noexit(&m);
}

fn fatal_noexit(msg: &[u8]) {
    let mut e = io::stderr();
    let _ = e.write_all(b"paste: ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
}

fn write_err(e: io::Error) -> ! {
    if e.kind() == io::ErrorKind::BrokenPipe {
        exit(1);
    }
    let m = format!("write error: {}", errstr(&e));
    fatal(m.as_bytes());
}

fn parallel(inputs: &mut [Input], delims: &[u8], eol: u8, out: &mut impl Write) -> bool {
    let mut ok = true;
    let mut buf = Vec::new();
    let mut row = Vec::new();
    loop {
        let mut any = false;
        row.clear();
        for (i, inp) in inputs.iter_mut().enumerate() {
            if i > 0 && !delims.is_empty() {
                row.push(delims[(i - 1) % delims.len()]);
            }
            if inp.done {
                continue;
            }
            match inp.read_item(eol, &mut buf) {
                Ok(true) => {
                    any = true;
                    row.extend_from_slice(&buf);
                }
                Ok(false) => inp.done = true,
                Err(e) => {
                    report_read_error(&inp.name, &e);
                    ok = false;
                    inp.done = true;
                }
            }
        }
        if !any {
            break;
        }
        row.push(eol);
        if let Err(e) = out.write_all(&row) {
            write_err(e);
        }
    }
    ok
}

fn serial(inputs: &mut [Input], delims: &[u8], eol: u8, out: &mut impl Write) -> bool {
    let mut ok = true;
    let mut buf = Vec::new();
    let mut line = Vec::new();
    for inp in inputs.iter_mut() {
        if let Src::Failed = inp.src {
            continue;
        }
        line.clear();
        let mut first = true;
        let mut k = 0usize;
        loop {
            match inp.read_item(eol, &mut buf) {
                Ok(true) => {
                    if !first && !delims.is_empty() {
                        line.push(delims[k % delims.len()]);
                        k += 1;
                    }
                    first = false;
                    line.extend_from_slice(&buf);
                }
                Ok(false) => break,
                Err(e) => {
                    report_read_error(&inp.name, &e);
                    ok = false;
                    break;
                }
            }
        }
        line.push(eol);
        if let Err(e) = out.write_all(&line) {
            write_err(e);
        }
    }
    ok
}

fn open_input(name: &[u8]) -> Input {
    if name == b"-" {
        return Input { name: name.to_vec(), src: Src::Stdin, done: false };
    }
    match File::open(OsStr::from_bytes(name)) {
        Ok(f) => Input { name: name.to_vec(), src: Src::File(BufReader::with_capacity(1 << 16, f)), done: false },
        Err(e) => {
            let mut m = name.to_vec();
            m.extend_from_slice(b": ");
            m.extend_from_slice(errstr(&e).as_bytes());
            fatal_noexit(&m);
            Input { name: name.to_vec(), src: Src::Failed, done: true }
        }
    }
}

fn main() {
    let args: Vec<Vec<u8>> = env::args_os().skip(1).map(|a| a.into_vec()).collect();
    let posix = env::var_os("POSIXLY_CORRECT").is_some();
    let mut serial_mode = false;
    let mut delims: Option<Vec<u8>> = None;
    let mut eol = b'\n';
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let mut only_operands = false;

    let mut i = 0;
    while i < args.len() {
        let a = args[i].clone();
        i += 1;
        if only_operands || a == b"-" || !a.starts_with(b"-") {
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
        if a.starts_with(b"--") {
            let body = &a[2..];
            let (name, val): (&[u8], Option<Vec<u8>>) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                None => (body, None),
            };
            let exact = LONGS.iter().find(|l| l.as_bytes() == name);
            let opt: &str = match exact {
                Some(e) => e,
                None => {
                    let m: Vec<&str> = LONGS.iter().filter(|l| l.as_bytes().starts_with(name)).copied().collect();
                    if m.len() == 1 {
                        m[0]
                    } else if m.is_empty() {
                        let mut msg = b"unrecognized option '".to_vec();
                        msg.extend_from_slice(&a);
                        msg.push(b'\'');
                        fatal_noexit(&msg);
                        usage_err();
                    } else {
                        let mut msg = b"option '--".to_vec();
                        msg.extend_from_slice(name);
                        msg.extend_from_slice(b"' is ambiguous; possibilities:");
                        for l in &m {
                            msg.extend_from_slice(b" '--");
                            msg.extend_from_slice(l.as_bytes());
                            msg.push(b'\'');
                        }
                        fatal_noexit(&msg);
                        usage_err();
                    }
                }
            };
            match opt {
                "help" | "version" | "serial" | "zero-terminated" if val.is_some() => {
                    let msg = format!("option '--{}' doesn't allow an argument", opt);
                    fatal_noexit(msg.as_bytes());
                    usage_err();
                }
                "help" => {
                    print!("{}", HELP);
                    exit(0);
                }
                "version" => {
                    print!("{}", VERSION);
                    exit(0);
                }
                "serial" => serial_mode = true,
                "zero-terminated" => eol = 0,
                _ => {
                    // delimiters
                    let v = match val {
                        Some(v) => v,
                        None => {
                            if i < args.len() {
                                i += 1;
                                args[i - 1].clone()
                            } else {
                                let msg = "option '--delimiters' requires an argument";
                                fatal_noexit(msg.as_bytes());
                                usage_err();
                            }
                        }
                    };
                    delims = Some(collapse_escapes(&v));
                }
            }
            continue;
        }
        // short option cluster
        let mut j = 1;
        while j < a.len() {
            let c = a[j];
            j += 1;
            match c {
                b's' => serial_mode = true,
                b'z' => eol = 0,
                b'd' => {
                    let v = if j < a.len() {
                        a[j..].to_vec()
                    } else if i < args.len() {
                        i += 1;
                        args[i - 1].clone()
                    } else {
                        fatal_noexit(b"option requires an argument -- 'd'");
                        usage_err();
                    };
                    delims = Some(collapse_escapes(&v));
                    break;
                }
                _ => {
                    let mut msg = b"invalid option -- '".to_vec();
                    msg.push(c);
                    msg.push(b'\'');
                    fatal_noexit(&msg);
                    usage_err();
                }
            }
        }
    }

    let delims = delims.unwrap_or_else(|| vec![b'\t']);
    if operands.is_empty() {
        operands.push(b"-".to_vec());
    }
    let mut inputs: Vec<Input> = operands.iter().map(|n| open_input(n)).collect();

    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(1 << 16, stdout.lock());
    let ok = if serial_mode {
        serial(&mut inputs, &delims, eol, &mut out)
    } else {
        parallel(&mut inputs, &delims, eol, &mut out)
    };
    if let Err(e) = out.flush() {
        write_err(e);
    }
    drop(out);
    let failed_open = inputs.iter().any(|x| matches!(x.src, Src::Failed));
    if !ok || failed_open {
        exit(1);
    }
}
