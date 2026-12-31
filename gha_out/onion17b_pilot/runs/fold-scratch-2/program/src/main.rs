use std::io::{self, Read, Write};
use std::process::exit;

const HELP: &str = "Usage: fold [OPTION]... [FILE]...
Wrap input lines in each FILE (standard input by default), to standard output.
With no FILE, or when FILE is -, read standard input.

Mandatory arguments to long options are mandatory for short options too.
  -b, --bytes         count bytes rather than columns
  -s, --spaces        break at spaces
  -w, --width=WIDTH   use WIDTH columns instead of 80

      --help     display this help and exit
      --version  output version information and exit

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Report any translation bugs to <https://translationproject.org/team/>
Full documentation <https://www.gnu.org/software/coreutils/fold>
or available locally via: info '(coreutils) fold invocation'
";

const VERSION: &str = "fold (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by David R. MacKenzie.
";

const LONG_OPTS: [&str; 5] = ["bytes", "spaces", "width", "help", "version"];

fn usage_hint() -> ! {
    eprintln!("Try 'fold --help' for more information.");
    exit(1);
}

fn die(msg: &str) -> ! {
    eprintln!("fold: {}", msg);
    exit(1);
}

/// Emulates GNU xdectoumax(s, 1, SIZE_MAX, "", "invalid line width", 0).
fn parse_width(s: &str) -> usize {
    let bytes = s.as_bytes();
    let invalid = || -> ! { die(&format!("invalid line width: '{}'", s)) };
    let range = || -> ! {
        die(&format!("invalid line width: '{}': Numerical result out of range", s))
    };
    let mut i = 0;
    while i < bytes.len() && matches!(bytes[i], b' ' | b'\t' | b'\n' | b'\x0b' | b'\x0c' | b'\r') {
        i += 1;
    }
    let mut negative = false;
    if i < bytes.len() && (bytes[i] == b'+' || bytes[i] == b'-') {
        negative = bytes[i] == b'-';
        i += 1;
    }
    let start = i;
    let mut val: u64 = 0;
    let mut overflow = false;
    while i < bytes.len() && bytes[i].is_ascii_digit() {
        let d = (bytes[i] - b'0') as u64;
        match val.checked_mul(10).and_then(|v| v.checked_add(d)) {
            Some(v) => val = v,
            None => overflow = true,
        }
        i += 1;
    }
    if i == start || i != bytes.len() {
        invalid();
    }
    if overflow {
        die(&format!(
            "invalid line width: '{}': Value too large for defined data type",
            s
        ));
    }
    if negative || val == 0 {
        range();
    }
    val as usize
}

struct Opts {
    bytes: bool,
    spaces: bool,
    width: usize,
}

#[inline]
fn advance(col: usize, c: u8, bytes: bool) -> usize {
    if bytes {
        return col + 1;
    }
    match c {
        b'\x08' => col.saturating_sub(1),
        b'\r' => 0,
        b'\t' => (col | 7) + 1,
        _ => col + 1,
    }
}

struct Folder {
    opts: Opts,
    seg: Vec<u8>,
    col: usize,
    last_blank: Option<usize>,
    out: Vec<u8>,
}

impl Folder {
    fn recompute(&mut self) {
        let mut col = 0;
        for &c in &self.seg {
            col = advance(col, c, self.opts.bytes);
        }
        self.col = col;
    }

    fn process(&mut self, data: &[u8]) {
        for &c in data {
            if c == b'\n' {
                self.out.extend_from_slice(&self.seg);
                self.out.push(b'\n');
                self.seg.clear();
                self.col = 0;
                self.last_blank = None;
                continue;
            }
            let mut nc = advance(self.col, c, self.opts.bytes);
            while nc > self.opts.width && !self.seg.is_empty() {
                match (self.opts.spaces, self.last_blank) {
                    (true, Some(k)) => {
                        self.out.extend_from_slice(&self.seg[..=k]);
                        self.out.push(b'\n');
                        self.seg.drain(..=k);
                        self.last_blank = None;
                        self.recompute();
                    }
                    _ => {
                        self.out.extend_from_slice(&self.seg);
                        self.out.push(b'\n');
                        self.seg.clear();
                        self.col = 0;
                        self.last_blank = None;
                    }
                }
                nc = advance(self.col, c, self.opts.bytes);
            }
            self.seg.push(c);
            self.col = nc;
            if c == b' ' || c == b'\t' {
                self.last_blank = Some(self.seg.len() - 1);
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

fn write_out(out: &mut Vec<u8>, stdout: &mut io::StdoutLock) {
    if !out.is_empty() {
        if stdout.write_all(out).and_then(|_| stdout.flush()).is_err() {
            eprintln!("fold: write error");
            exit(1);
        }
        out.clear();
    }
}

fn fold_reader<R: Read>(r: &mut R, f: &mut Folder, stdout: &mut io::StdoutLock, name: &str) -> bool {
    let mut buf = vec![0u8; 65536];
    loop {
        match r.read(&mut buf) {
            Ok(0) => return true,
            Ok(n) => {
                f.process(&buf[..n]);
                write_out(&mut f.out, stdout);
            }
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => {
                eprintln!("fold: '{}': {}", name, strerror(&e));
                return false;
            }
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args_os()
        .skip(1)
        .map(|a| a.to_string_lossy().into_owned())
        .collect();
    let posixly = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut opts = Opts { bytes: false, spaces: false, width: 80 };
    let mut files: Vec<String> = Vec::new();
    let mut i = 0;
    let mut only_operands = false;
    // digit accumulation for obsolete -NUM syntax
    let mut digit_buf: Option<(usize, String)> = None;

    while i < args.len() {
        let arg = &args[i];
        i += 1;
        if only_operands || arg == "-" || !arg.starts_with('-') {
            files.push(arg.clone());
            if posixly {
                only_operands = true;
            }
            continue;
        }
        if arg == "--" {
            only_operands = true;
            continue;
        }
        if let Some(body) = arg.strip_prefix("--") {
            let (name, value) = match body.find('=') {
                Some(p) => (&body[..p], Some(body[p + 1..].to_string())),
                None => (body, None),
            };
            let matches: Vec<&str> = LONG_OPTS
                .iter()
                .copied()
                .filter(|o| o.starts_with(name))
                .collect();
            let full = if matches.contains(&name) {
                name
            } else if matches.len() == 1 {
                matches[0]
            } else if matches.is_empty() {
                eprintln!("fold: unrecognized option '--{}'", body);
                usage_hint();
            } else {
                eprintln!("fold: option '--{}' is ambiguous", name);
                usage_hint();
            };
            match full {
                "bytes" | "spaces" | "help" | "version" => {
                    if value.is_some() {
                        eprintln!("fold: option '--{}' doesn't allow an argument", full);
                        usage_hint();
                    }
                    match full {
                        "bytes" => opts.bytes = true,
                        "spaces" => opts.spaces = true,
                        "help" => {
                            print!("{}", HELP);
                            exit(0);
                        }
                        _ => {
                            print!("{}", VERSION);
                            exit(0);
                        }
                    }
                }
                _ => {
                    let v = match value {
                        Some(v) => v,
                        None => {
                            if i < args.len() {
                                i += 1;
                                args[i - 1].clone()
                            } else {
                                eprintln!("fold: option '--width' requires an argument");
                                usage_hint();
                            }
                        }
                    };
                    opts.width = parse_width(&v);
                }
            }
            continue;
        }
        // short option cluster
        let chars: Vec<char> = arg[1..].chars().collect();
        let mut j = 0;
        let mut first_digit_in_arg = true;
        while j < chars.len() {
            let c = chars[j];
            j += 1;
            if c.is_ascii_digit() {
                let mut buf = match digit_buf.take() {
                    Some((idx, s)) if idx == i && !first_digit_in_arg => s,
                    _ => String::new(),
                };
                first_digit_in_arg = false;
                buf.push(c);
                opts.width = parse_width(&buf);
                digit_buf = Some((i, buf));
                continue;
            }
            first_digit_in_arg = true;
            match c {
                'b' => opts.bytes = true,
                's' => opts.spaces = true,
                'w' => {
                    let v: String = if j < chars.len() {
                        let r: String = chars[j..].iter().collect();
                        j = chars.len();
                        r
                    } else if i < args.len() {
                        i += 1;
                        args[i - 1].clone()
                    } else {
                        eprintln!("fold: option requires an argument -- 'w'");
                        usage_hint();
                    };
                    opts.width = parse_width(&v);
                }
                _ => {
                    eprintln!("fold: invalid option -- '{}'", c);
                    usage_hint();
                }
            }
        }
    }

    if files.is_empty() {
        files.push("-".to_string());
    }

    let mut folder = Folder {
        opts,
        seg: Vec::new(),
        col: 0,
        last_blank: None,
        out: Vec::with_capacity(65536),
    };
    let stdout = io::stdout();
    let mut stdout = stdout.lock();
    let mut status = 0;
    for name in &files {
        if name == "-" {
            let mut si = io::stdin().lock();
            if !fold_reader(&mut si, &mut folder, &mut stdout, "-") {
                status = 1;
            }
            // flush partial segment at end of this input
            if !folder.seg.is_empty() {
                folder.out.extend_from_slice(&folder.seg);
                folder.seg.clear();
                folder.col = 0;
                folder.last_blank = None;
            }
            write_out(&mut folder.out, &mut stdout);
        } else {
            match std::fs::File::open(name) {
                Ok(mut f) => {
                    if !fold_reader(&mut f, &mut folder, &mut stdout, name) {
                        status = 1;
                    }
                }
                Err(e) => {
                    eprintln!("fold: '{}': {}", name, strerror(&e));
                    status = 1;
                    continue;
                }
            }
            if !folder.seg.is_empty() {
                folder.out.extend_from_slice(&folder.seg);
                folder.seg.clear();
                folder.col = 0;
                folder.last_blank = None;
            }
            write_out(&mut folder.out, &mut stdout);
        }
    }
    let _ = stdout.flush();
    exit(status);
}
