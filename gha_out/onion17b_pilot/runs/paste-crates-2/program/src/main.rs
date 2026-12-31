use std::ffi::OsString;
use std::fs::File;
use std::io::{self, BufRead, BufReader, BufWriter, Write};
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::process::exit;

const HELP: &str = "Usage: paste [OPTION]... [FILE]...\n\
Write lines consisting of the sequentially corresponding lines from\n\
each FILE, separated by TABs, to standard output.\n\
\n\
With no FILE, or when FILE is -, read standard input.\n\
\n\
  -d, --delimiters=LIST   reuse characters from LIST instead of TABs\n\
  -s, --serial            paste one file at a time instead of in parallel\n\
  -z, --zero-terminated   line delimiter is NUL, not newline\n\
      --help     display this help and exit\n\
      --version  output version information and exit\n\
\n\
GNU coreutils online help: <https://www.gnu.org/software/coreutils/>\n\
Report any translation bugs to <https://translationproject.org/team/>\n\
Full documentation <https://www.gnu.org/software/coreutils/paste>\n\
or available locally via: info '(coreutils) paste invocation'\n";

const VERSION: &str = "paste (GNU coreutils) 9.7\n\
Copyright (C) 2025 Free Software Foundation, Inc.\n\
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.\n\
This is free software: you are free to change and redistribute it.\n\
There is NO WARRANTY, to the extent permitted by law.\n\
\n\
Written by David M. Ihnat and David MacKenzie.\n";

fn fail_usage(msg: &str) -> ! {
    eprintln!("paste: {}", msg);
    eprintln!("Try 'paste --help' for more information.");
    exit(1);
}

fn fatal(msg: &str) -> ! {
    eprintln!("paste: {}", msg);
    exit(1);
}

/// Convert the escape sequences of an -d argument into the delimiter bytes.
fn collapse_escapes(arg: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(arg.len());
    let mut i = 0;
    while i < arg.len() {
        if arg[i] == b'\\' {
            i += 1;
            if i >= arg.len() {
                fatal(&format!(
                    "delimiter list ends with an unescaped backslash: {}",
                    String::from_utf8_lossy(arg)
                ));
            }
            match arg[i] {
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
            out.push(arg[i]);
        }
        i += 1;
    }
    out
}

enum Source {
    Stdin,
    File(BufReader<File>),
    Done,
}

struct Input {
    name: Vec<u8>,
    src: Source,
}

impl Input {
    /// Read the next record including its terminator. Returns Ok(0) at end.
    fn read_record(&mut self, term: u8, buf: &mut Vec<u8>) -> io::Result<usize> {
        buf.clear();
        let r = match &mut self.src {
            Source::Stdin => io::stdin().lock().read_until(term, buf),
            Source::File(f) => f.read_until(term, buf),
            Source::Done => return Ok(0),
        };
        match r {
            Ok(0) => {
                self.src = Source::Done;
                Ok(0)
            }
            Ok(n) => Ok(n),
            Err(e) => {
                self.src = Source::Done;
                Err(e)
            }
        }
    }
}

fn strerror(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

fn report(name: &[u8], e: &io::Error) {
    let mut msg = Vec::new();
    msg.extend_from_slice(b"paste: ");
    msg.extend_from_slice(name);
    msg.extend_from_slice(b": ");
    msg.extend_from_slice(strerror(e).as_bytes());
    msg.push(b'\n');
    let _ = io::stderr().write_all(&msg);
}

fn write_out(out: &mut impl Write, data: &[u8]) {
    if out.write_all(data).is_err() {
        fatal("write error");
    }
}

fn strip_term(buf: &mut Vec<u8>, term: u8) {
    if buf.last() == Some(&term) {
        buf.pop();
    }
}

fn paste_parallel(inputs: &mut [Input], delims: &[u8], term: u8, ok: &mut bool) {
    let out = io::stdout();
    let mut out = BufWriter::new(out.lock());
    let mut bufs: Vec<Vec<u8>> = vec![Vec::new(); inputs.len()];
    let mut got = vec![false; inputs.len()];
    let mut live = vec![true; inputs.len()];
    loop {
        let mut any = false;
        for (i, inp) in inputs.iter_mut().enumerate() {
            got[i] = false;
            if live[i] {
                match inp.read_record(term, &mut bufs[i]) {
                    Ok(0) => live[i] = false,
                    Ok(_) => {
                        got[i] = true;
                        any = true;
                        strip_term(&mut bufs[i], term);
                    }
                    Err(e) => {
                        report(&inp.name, &e);
                        *ok = false;
                        live[i] = false;
                    }
                }
            }
        }
        if !any {
            break;
        }
        for i in 0..inputs.len() {
            if i > 0 && !delims.is_empty() {
                write_out(&mut out, &[delims[(i - 1) % delims.len()]]);
            }
            if got[i] {
                write_out(&mut out, &bufs[i]);
            }
        }
        write_out(&mut out, &[term]);
    }
    let _ = out.flush();
}

fn paste_serial(inputs: &mut [Input], delims: &[u8], term: u8, ok: &mut bool) {
    let out = io::stdout();
    let mut out = BufWriter::new(out.lock());
    let mut buf = Vec::new();
    for inp in inputs.iter_mut() {
        let mut k = 0usize;
        let mut first = true;
        loop {
            match inp.read_record(term, &mut buf) {
                Ok(0) => break,
                Ok(_) => {
                    strip_term(&mut buf, term);
                    if !first && !delims.is_empty() {
                        write_out(&mut out, &[delims[k % delims.len()]]);
                        k += 1;
                    }
                    first = false;
                    write_out(&mut out, &buf);
                }
                Err(e) => {
                    report(&inp.name, &e);
                    *ok = false;
                    break;
                }
            }
        }
        if !first {
            write_out(&mut out, &[term]);
        }
    }
    let _ = out.flush();
}

fn main() {
    let args: Vec<OsString> = std::env::args_os().skip(1).collect();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut delims: Vec<u8> = b"\t".to_vec();
    let mut serial = false;
    let mut term = b'\n';
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let mut no_more_opts = false;

    let longs: [(&str, bool); 5] = [
        ("delimiters", true),
        ("serial", false),
        ("zero-terminated", false),
        ("help", false),
        ("version", false),
    ];

    let mut idx = 0;
    while idx < args.len() {
        let arg = args[idx].as_bytes().to_vec();
        idx += 1;
        if no_more_opts || arg.len() < 2 || arg[0] != b'-' {
            operands.push(arg);
            if posix {
                no_more_opts = true;
            }
            continue;
        }
        if arg == b"--" {
            no_more_opts = true;
            continue;
        }
        if arg.starts_with(b"--") {
            let body = &arg[2..];
            let (name, val) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                None => (body, None),
            };
            let name_s = String::from_utf8_lossy(name).to_string();
            let mut found: Option<(&str, bool)> = None;
            let mut cands = Vec::new();
            for &(ln, needs) in longs.iter() {
                if ln == name_s {
                    found = Some((ln, needs));
                    cands.clear();
                    break;
                }
                if ln.starts_with(&name_s) {
                    cands.push((ln, needs));
                }
            }
            if found.is_none() {
                if cands.len() == 1 {
                    found = Some(cands[0]);
                } else if cands.len() > 1 {
                    let list: Vec<String> =
                        cands.iter().map(|c| format!("'--{}'", c.0)).collect();
                    fail_usage(&format!(
                        "option '--{}' is ambiguous; possibilities: {}",
                        name_s,
                        list.join(" ")
                    ));
                }
            }
            let Some((ln, needs)) = found else {
                fail_usage(&format!(
                    "unrecognized option '{}'",
                    String::from_utf8_lossy(&arg)
                ));
            };
            let mut value: Option<Vec<u8>> = None;
            if needs {
                match val {
                    Some(v) => value = Some(v),
                    None => {
                        if idx < args.len() {
                            value = Some(args[idx].as_bytes().to_vec());
                            idx += 1;
                        } else {
                            fail_usage(&format!("option '--{}' requires an argument", ln));
                        }
                    }
                }
            } else if val.is_some() {
                fail_usage(&format!("option '--{}' doesn't allow an argument", ln));
            }
            match ln {
                "delimiters" => delims = collapse_escapes(&value.unwrap()),
                "serial" => serial = true,
                "zero-terminated" => term = 0,
                "help" => {
                    print!("{}", HELP);
                    exit(0);
                }
                "version" => {
                    print!("{}", VERSION);
                    exit(0);
                }
                _ => unreachable!(),
            }
            continue;
        }
        // short option cluster
        let mut j = 1;
        while j < arg.len() {
            let c = arg[j];
            j += 1;
            match c {
                b'd' => {
                    let v = if j < arg.len() {
                        arg[j..].to_vec()
                    } else if idx < args.len() {
                        idx += 1;
                        args[idx - 1].as_bytes().to_vec()
                    } else {
                        fail_usage("option requires an argument -- 'd'");
                    };
                    delims = collapse_escapes(&v);
                    break;
                }
                b's' => serial = true,
                b'z' => term = 0,
                _ => {
                    let shown = if c.is_ascii_graphic() || c == b' ' {
                        (c as char).to_string()
                    } else {
                        String::from_utf8_lossy(&[c]).to_string()
                    };
                    fail_usage(&format!("invalid option -- '{}'", shown));
                }
            }
        }
    }

    if operands.is_empty() {
        operands.push(b"-".to_vec());
    }
    let mut ok = true;
    let mut inputs: Vec<Input> = Vec::with_capacity(operands.len());
    for name in operands {
        if name == b"-" {
            inputs.push(Input { name, src: Source::Stdin });
            continue;
        }
        let path = OsString::from_vec(name.clone());
        match File::open(&path) {
            Ok(f) => inputs.push(Input {
                name,
                src: Source::File(BufReader::new(f)),
            }),
            Err(e) => {
                report(&name, &e);
                ok = false;
                inputs.push(Input { name, src: Source::Done });
            }
        }
    }

    if serial {
        paste_serial(&mut inputs, &delims, term, &mut ok);
    } else {
        paste_parallel(&mut inputs, &delims, term, &mut ok);
    }
    let _ = io::stdout().flush();
    exit(if ok { 0 } else { 1 });
}
