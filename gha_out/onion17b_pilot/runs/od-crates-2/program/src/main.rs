mod fmt;
mod opts;

use fmt::*;
use std::io::{self, Read, Write};
use std::process::exit;

pub struct Config {
    pub radix: char,
    pub be: bool,
    pub skip: u64,
    pub limit: Option<u64>,
    pub strings: Option<u64>,
    pub fmts: Vec<Fmt>,
    pub width: usize,
    pub dups: bool,
    pub traditional_label: Option<u64>,
    pub files: Vec<String>,
}

fn strip_os_error(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

// Concatenated view of all input files.
struct Input {
    files: Vec<String>,
    idx: usize,
    cur: Option<(String, Box<dyn Read>)>,
    failed: bool,
}

impl Input {
    fn read(&mut self, buf: &mut [u8]) -> usize {
        loop {
            if self.cur.is_none() {
                if self.idx >= self.files.len() {
                    return 0;
                }
                let name = self.files[self.idx].clone();
                self.idx += 1;
                if name == "-" {
                    self.cur = Some((name, Box::new(io::stdin())));
                } else {
                    match std::fs::File::open(&name) {
                        Ok(f) => self.cur = Some((name, Box::new(f))),
                        Err(e) => {
                            eprintln!("od: {}: {}", name, strip_os_error(&e));
                            self.failed = true;
                        }
                    }
                }
                continue;
            }
            let (name, r) = self.cur.as_mut().unwrap();
            match r.read(buf) {
                Ok(0) => self.cur = None,
                Ok(n) => return n,
                Err(e) if e.kind() == io::ErrorKind::Interrupted => {}
                Err(e) => {
                    eprintln!("od: {}: read error: {}", name, strip_os_error(&e));
                    self.failed = true;
                    self.cur = None;
                }
            }
        }
    }

    fn fill(&mut self, buf: &mut [u8]) -> usize {
        let mut got = 0;
        while got < buf.len() {
            let n = self.read(&mut buf[got..]);
            if n == 0 {
                break;
            }
            got += n;
        }
        got
    }
}

fn fmt_addr(radix: char, v: u64) -> String {
    match radix {
        'd' => format!("{:07}", v),
        'o' => format!("{:07o}", v),
        'x' => format!("{:06x}", v),
        _ => String::new(),
    }
}

fn addr_width(radix: char) -> usize {
    match radix {
        'x' => 6,
        'n' => 0,
        _ => 7,
    }
}

// Renders one block of `data` (len <= width) as output lines.
fn render(cfg: &Config, addr: u64, data: &[u8], out: &mut String) {
    let aw = addr_width(cfg.radix);
    let mut first_prefix = fmt_addr(cfg.radix, addr);
    if let Some(l) = cfg.traditional_label {
        first_prefix.push_str(&format!(" ({})", fmt_addr(cfg.radix, addr.wrapping_add(l))));
    }
    let blank = " ".repeat(first_prefix.len().max(aw));
    for (i, f) in cfg.fmts.iter().enumerate() {
        let mut line = if i == 0 { first_prefix.clone() } else { blank.clone() };
        let sz = f.size;
        let nitems = cfg.width / sz;
        let w = item_width(f);
        let sep = item_sep(f);
        let total = (data.len() + sz - 1) / sz;
        for j in 0..total {
            let mut b = vec![0u8; sz];
            let s = j * sz;
            let e = (s + sz).min(data.len());
            b[..e - s].copy_from_slice(&data[s..e]);
            line.push_str(sep);
            line.push_str(&format_item(f, &b, cfg.be));
        }
        if f.text {
            for _ in total..nitems {
                line.push_str(sep);
                line.push_str(&" ".repeat(w));
            }
            line.push_str("  >");
            for &c in data {
                line.push(if (32..=126).contains(&c) { c as char } else { '.' });
            }
            line.push('<');
        }
        line.push('\n');
        out.push_str(&line);
    }
}

fn flush_if_big(out: &mut String) {
    if out.len() > 1 << 16 {
        let _ = io::stdout().lock().write_all(out.as_bytes());
        out.clear();
    }
}

fn run_dump(cfg: &Config, inp: &mut Input, out: &mut String) {
    let bpb = cfg.width;
    let mut offset = cfg.skip;
    let mut remaining = cfg.limit;
    let mut prev: Option<Vec<u8>> = None;
    let mut star = false;
    loop {
        let want = match remaining {
            Some(r) => (bpb as u64).min(r) as usize,
            None => bpb,
        };
        if want == 0 {
            break;
        }
        let mut buf = vec![0u8; want];
        let n = inp.fill(&mut buf);
        if n == 0 {
            break;
        }
        buf.truncate(n);
        if let Some(r) = remaining.as_mut() {
            *r -= n as u64;
        }
        let full = n == bpb;
        if full && !cfg.dups && prev.as_deref() == Some(&buf[..]) {
            if !star {
                out.push_str("*\n");
                star = true;
            }
        } else {
            star = false;
            render(cfg, offset, &buf, out);
        }
        prev = if full { Some(buf.clone()) } else { None };
        offset += n as u64;
        if n < want {
            break;
        }
        flush_if_big(out);
    }
    if cfg.radix != 'n' {
        out.push_str(&fmt_addr(cfg.radix, offset));
        out.push('\n');
    }
}

fn run_strings(cfg: &Config, inp: &mut Input, out: &mut String, min: usize) {
    let mut data = Vec::new();
    let mut buf = vec![0u8; 65536];
    loop {
        let want = match cfg.limit {
            Some(l) => (l.saturating_sub(data.len() as u64) as usize).min(buf.len()),
            None => buf.len(),
        };
        if want == 0 {
            break;
        }
        let n = inp.read(&mut buf[..want]);
        if n == 0 {
            break;
        }
        data.extend_from_slice(&buf[..n]);
    }
    let printable = |c: u8| (32..=126).contains(&c);
    let mut i = 0;
    while i < data.len() {
        let mut j = i;
        while j < data.len() && printable(data[j]) {
            j += 1;
        }
        let len = j - i;
        if len >= min && j < data.len() && data[j] == 0 {
            if cfg.radix != 'n' {
                out.push_str(&fmt_addr(cfg.radix, cfg.skip + i as u64));
                out.push(' ');
            }
            out.extend(data[i..j].iter().map(|&c| c as char));
            out.push('\n');
            i = j + 1;
        } else {
            i = if len == 0 { i + 1 } else { j };
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args_os()
        .skip(1)
        .map(|a| a.to_string_lossy().into_owned())
        .collect();
    let cfg = match opts::parse(&args) {
        Ok(c) => c,
        Err(code) => exit(code),
    };
    let mut inp = Input {
        files: if cfg.files.is_empty() { vec!["-".to_string()] } else { cfg.files.clone() },
        idx: 0,
        cur: None,
        failed: false,
    };
    let mut to_skip = cfg.skip;
    let mut buf = vec![0u8; 65536];
    while to_skip > 0 {
        let want = (to_skip.min(buf.len() as u64)) as usize;
        let n = inp.read(&mut buf[..want]);
        if n == 0 {
            break;
        }
        to_skip -= n as u64;
    }
    let mut out = String::new();
    if let Some(min) = cfg.strings {
        run_strings(&cfg, &mut inp, &mut out, min as usize);
    } else {
        run_dump(&cfg, &mut inp, &mut out);
    }
    let so = io::stdout();
    let mut l = so.lock();
    let _ = l.write_all(out.as_bytes());
    let _ = l.flush();
    exit(if inp.failed { 1 } else { 0 });
}
