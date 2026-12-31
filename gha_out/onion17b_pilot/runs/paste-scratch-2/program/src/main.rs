use std::env;
use std::ffi::OsString;
use std::fs::File;
use std::io::{self, BufRead, BufReader, BufWriter, Write};
use std::os::unix::ffi::OsStrExt;
use std::process::exit;

unsafe extern "C" {
    fn signal(signum: i32, handler: usize) -> usize;
}

const PROG: &str = "paste";

const HELP: &str = "Usage: paste [OPTION]... [FILE]...
Write lines consisting of the sequentially corresponding lines from
each FILE, separated by TABs, to standard output.

With no FILE, or when FILE is -, read standard input.

Mandatory arguments to long options are mandatory for short options too.
  -d, --delimiters=LIST    reuse characters from LIST instead of TABs
  -s, --serial             paste one file at a time instead of in parallel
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

Written by David M. Ihnat and David MacKenzie.
";

const LONG_OPTS: [&str; 5] = ["serial", "delimiters", "zero-terminated", "help", "version"];

fn fail_usage(msg: &[u8]) -> ! {
    let mut e = io::stderr();
    let _ = e.write_all(PROG.as_bytes());
    let _ = e.write_all(b": ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
    let _ = writeln!(e, "Try '{} --help' for more information.", PROG);
    exit(1);
}

fn error_msg(msg: &[u8]) {
    let mut e = io::stderr();
    let _ = e.write_all(PROG.as_bytes());
    let _ = e.write_all(b": ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
}

fn os_err_text(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

struct Opts {
    serial: bool,
    delims: Option<Vec<u8>>,
    zero: bool,
    operands: Vec<OsString>,
}

fn print_help_exit() -> ! {
    let mut o = io::stdout();
    let _ = o.write_all(HELP.as_bytes());
    let _ = o.flush();
    exit(0);
}

fn print_version_exit() -> ! {
    let mut o = io::stdout();
    let _ = o.write_all(VERSION.as_bytes());
    let _ = o.flush();
    exit(0);
}

fn parse_args(args: Vec<OsString>) -> Opts {
    let posixly = env::var_os("POSIXLY_CORRECT").is_some();
    let mut opts = Opts { serial: false, delims: None, zero: false, operands: Vec::new() };
    let mut i = 1;
    while i < args.len() {
        let arg = args[i].as_bytes().to_vec();
        i += 1;
        if arg == b"--" {
            while i < args.len() {
                opts.operands.push(args[i].clone());
                i += 1;
            }
            break;
        }
        if arg.starts_with(b"--") {
            let body = &arg[2..];
            let (name, value) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_vec())),
                None => (body, None),
            };
            let mut matches: Vec<&str> = LONG_OPTS
                .iter()
                .copied()
                .filter(|o| o.as_bytes() == name)
                .collect();
            if matches.is_empty() {
                matches = LONG_OPTS
                    .iter()
                    .copied()
                    .filter(|o| o.as_bytes().starts_with(name))
                    .collect();
                if matches.len() > 1 {
                    let mut m = Vec::new();
                    m.extend_from_slice(b"option '--");
                    m.extend_from_slice(name);
                    m.extend_from_slice(b"' is ambiguous; possibilities:");
                    for c in &matches {
                        m.extend_from_slice(b" '--");
                        m.extend_from_slice(c.as_bytes());
                        m.push(b'\'');
                    }
                    fail_usage(&m);
                }
            }
            if matches.is_empty() || name.is_empty() {
                let mut m = b"unrecognized option '--".to_vec();
                m.extend_from_slice(name);
                m.push(b'\'');
                fail_usage(&m);
            }
            let full = matches[0];
            let takes_arg = full == "delimiters";
            if !takes_arg && value.is_some() {
                let mut m = b"option '--".to_vec();
                m.extend_from_slice(full.as_bytes());
                m.extend_from_slice(b"' doesn't allow an argument");
                fail_usage(&m);
            }
            match full {
                "serial" => opts.serial = true,
                "zero-terminated" => opts.zero = true,
                "help" => print_help_exit(),
                "version" => print_version_exit(),
                _ => {
                    let v = match value {
                        Some(v) => v,
                        None => {
                            if i < args.len() {
                                i += 1;
                                args[i - 1].as_bytes().to_vec()
                            } else {
                                let mut m = b"option '--".to_vec();
                                m.extend_from_slice(full.as_bytes());
                                m.extend_from_slice(b"' requires an argument");
                                fail_usage(&m);
                            }
                        }
                    };
                    opts.delims = Some(v);
                }
            }
        } else if arg.len() > 1 && arg[0] == b'-' {
            let mut k = 1;
            while k < arg.len() {
                let c = arg[k];
                k += 1;
                match c {
                    b's' => opts.serial = true,
                    b'z' => opts.zero = true,
                    b'd' => {
                        let v = if k < arg.len() {
                            let v = arg[k..].to_vec();
                            k = arg.len();
                            v
                        } else if i < args.len() {
                            i += 1;
                            args[i - 1].as_bytes().to_vec()
                        } else {
                            fail_usage(b"option requires an argument -- 'd'");
                        };
                        opts.delims = Some(v);
                    }
                    _ => {
                        let mut m = b"invalid option -- '".to_vec();
                        m.push(c);
                        m.push(b'\'');
                        fail_usage(&m);
                    }
                }
            }
        } else {
            opts.operands.push(args[i - 1].clone());
            if posixly {
                while i < args.len() {
                    opts.operands.push(args[i].clone());
                    i += 1;
                }
                break;
            }
        }
    }
    opts
}

/// Convert the escape sequences of a delimiter list. Returns None when the
/// list ends with an unescaped backslash.
fn collapse_escapes(s: &[u8]) -> Option<Vec<u8>> {
    let mut out = Vec::with_capacity(s.len());
    let mut i = 0;
    while i < s.len() {
        if s[i] == b'\\' {
            if i + 1 >= s.len() {
                return None;
            }
            i += 1;
            let c = s[i];
            let v = match c {
                b'0' => 0,
                b'a' => 7,
                b'b' => 8,
                b'f' => 12,
                b'n' => 10,
                b'r' => 13,
                b't' => 9,
                b'v' => 11,
                b'\\' => b'\\',
                _ => {
                    out.push(b'\\');
                    c
                }
            };
            out.push(v);
        } else {
            out.push(s[i]);
        }
        i += 1;
    }
    Some(out)
}

enum Source {
    File(BufReader<File>),
    Stdin,
    Closed,
}

struct Input {
    name: Vec<u8>,
    src: Source,
    failed: bool,
}

impl Input {
    /// Read one record terminated by `delim`; the terminator is removed.
    /// Ok(None) at end of input.
    fn read_record(&mut self, delim: u8, buf: &mut Vec<u8>) -> Option<()> {
        buf.clear();
        let res = match &mut self.src {
            Source::File(r) => r.read_until(delim, buf),
            Source::Stdin => io::stdin().lock().read_until(delim, buf),
            Source::Closed => return None,
        };
        match res {
            Ok(0) => None,
            Ok(_) => {
                if buf.last() == Some(&delim) {
                    buf.pop();
                }
                Some(())
            }
            Err(e) => {
                let mut m = self.name.clone();
                m.extend_from_slice(b": ");
                m.extend_from_slice(os_err_text(&e).as_bytes());
                error_msg(&m);
                self.failed = true;
                self.src = Source::Closed;
                None
            }
        }
    }
}

fn open_input(name: &OsString, failed: &mut bool) -> Input {
    let bytes = name.as_bytes().to_vec();
    if bytes == b"-" {
        return Input { name: b"standard input".to_vec(), src: Source::Stdin, failed: false };
    }
    match File::open(name) {
        Ok(f) => Input { name: bytes, src: Source::File(BufReader::with_capacity(65536, f)), failed: false },
        Err(e) => {
            let mut m = bytes.clone();
            m.extend_from_slice(b": ");
            m.extend_from_slice(os_err_text(&e).as_bytes());
            error_msg(&m);
            *failed = true;
            Input { name: bytes, src: Source::Closed, failed: true }
        }
    }
}

fn run(opts: &Opts, delims: &[u8], eol: u8) -> bool {
    let mut any_failed = false;
    let names: Vec<OsString> = if opts.operands.is_empty() {
        vec![OsString::from("-")]
    } else {
        opts.operands.clone()
    };
    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(65536, stdout.lock());
    let mut buf = Vec::new();
    let mut line = Vec::new();

    if opts.serial {
        for name in &names {
            let mut input = open_input(name, &mut any_failed);
            let mut idx = 0usize;
            let mut first = true;
            loop {
                if input.read_record(eol, &mut buf).is_none() {
                    break;
                }
                if !first && !delims.is_empty() {
                    let _ = out.write_all(&[delims[(idx - 1) % delims.len()]]);
                }
                first = false;
                idx += 1;
                let _ = out.write_all(&buf);
            }
            if input.failed {
                any_failed = true;
            }
            let _ = out.write_all(&[eol]);
        }
    } else {
        let mut inputs: Vec<Input> = names.iter().map(|n| open_input(n, &mut any_failed)).collect();
        let n = inputs.len();
        let mut done = vec![false; n];
        loop {
            line.clear();
            let mut any = false;
            for i in 0..n {
                if i > 0 && !delims.is_empty() {
                    line.push(delims[(i - 1) % delims.len()]);
                }
                if !done[i] {
                    match inputs[i].read_record(eol, &mut buf) {
                        Some(()) => {
                            any = true;
                            line.extend_from_slice(&buf);
                        }
                        None => done[i] = true,
                    }
                }
            }
            if !any {
                break;
            }
            line.push(eol);
            let _ = out.write_all(&line);
        }
        for inp in &inputs {
            if inp.failed {
                any_failed = true;
            }
        }
    }
    if out.flush().is_err() {
        error_msg(b"write error");
        exit(1);
    }
    any_failed
}

fn main() {
    // Let a broken pipe terminate the process silently, as GNU tools do.
    unsafe {
        signal(13, 0);
    }
    let args: Vec<OsString> = env::args_os().collect();
    let opts = parse_args(args);
    let raw = opts.delims.clone().unwrap_or_else(|| b"\t".to_vec());
    let delims = match collapse_escapes(&raw) {
        Some(d) => d,
        None => {
            let mut m = b"delimiter list ends with an unescaped backslash: ".to_vec();
            m.extend_from_slice(&raw);
            error_msg(&m);
            exit(1);
        }
    };
    let eol = if opts.zero { 0u8 } else { b'\n' };
    let failed = run(&opts, &delims, eol);
    exit(if failed { 1 } else { 0 });
}
