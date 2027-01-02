use std::io::{Read, Write};
use std::process::exit;

/// One selector atom before resolution.
#[derive(Debug, Clone)]
enum Atom {
    /// `_`: the last column
    Last,
    /// 1-based index
    Index(usize),
    /// plain name (quoted or not), first occurrence
    Name(Vec<u8>),
    /// name with 0-based occurrence index
    NameIdx(Vec<u8>, usize),
}

#[derive(Debug, Clone)]
enum Item {
    Single(Atom),
    /// start and end; None = open
    Range(Option<Atom>, Option<Atom>),
}

struct Selection {
    invert: bool,
    items: Vec<Item>,
}

/// Parse errors exit with code 2.
fn parse_selection(s: &[u8]) -> Result<Selection, String> {
    if s.is_empty() {
        return Ok(Selection { invert: false, items: vec![] });
    }
    let (invert, s) = if s[0] == b'!' { (true, &s[1..]) } else { (false, s) };
    let mut p = Parser { s, pos: 0 };
    let mut items = vec![];
    if invert && p.at_end() {
        return Ok(Selection { invert, items });
    }
    loop {
        items.push(p.item()?);
        if p.at_end() {
            break;
        }
        match p.peek() {
            b',' => {
                p.pos += 1;
                if p.at_end() {
                    return Err("Expected selector but got end of field.".to_string());
                }
            }
            c => {
                return Err(format!(
                    "Expected end of field but got '{}' instead.",
                    c as char
                ))
            }
        }
    }
    Ok(Selection { invert, items })
}

struct Parser<'a> {
    s: &'a [u8],
    pos: usize,
}

impl Parser<'_> {
    fn at_end(&self) -> bool {
        self.pos >= self.s.len()
    }
    fn peek(&self) -> u8 {
        self.s[self.pos]
    }
    fn item(&mut self) -> Result<Item, String> {
        if !self.at_end() && self.peek() == b'-' {
            // open start
            self.pos += 1;
            let end = self.opt_atom()?;
            return Ok(Item::Range(None, end));
        }
        let a = self.atom()?;
        if !self.at_end() && self.peek() == b'-' {
            self.pos += 1;
            let end = self.opt_atom()?;
            return Ok(Item::Range(Some(a), end));
        }
        Ok(Item::Single(a))
    }
    /// atom that may be absent (open end): absent if at end or at ','
    fn opt_atom(&mut self) -> Result<Option<Atom>, String> {
        if self.at_end() || self.peek() == b',' {
            return Ok(None);
        }
        Ok(Some(self.atom()?))
    }
    fn atom(&mut self) -> Result<Atom, String> {
        let (name, quoted): (Vec<u8>, bool) = if !self.at_end() && self.peek() == b'"' {
            self.pos += 1;
            let mut v = vec![];
            loop {
                if self.at_end() {
                    return Err("Unclosed quote, missing closing \".".to_string());
                }
                let c = self.peek();
                self.pos += 1;
                if c == b'"' {
                    if !self.at_end() && self.peek() == b'"' {
                        v.push(b'"');
                        self.pos += 1;
                    } else {
                        break;
                    }
                } else {
                    v.push(c);
                }
            }
            (v, true)
        } else {
            let st = self.pos;
            while !self.at_end() && !matches!(self.peek(), b',' | b'-' | b'[') {
                self.pos += 1;
            }
            (self.s[st..self.pos].to_vec(), false)
        };
        if !self.at_end() && self.peek() == b'[' {
            self.pos += 1;
            let st = self.pos;
            while !self.at_end() && self.peek() != b']' {
                self.pos += 1;
            }
            if self.at_end() {
                return Err("Unclosed index bracket, missing closing ].".to_string());
            }
            let txt = String::from_utf8_lossy(&self.s[st..self.pos]).into_owned();
            self.pos += 1;
            let k: usize = txt
                .parse()
                .map_err(|e: std::num::ParseIntError| {
                    format!("Could not convert '{}' to an integer: {}", txt, e)
                })?;
            return Ok(Atom::NameIdx(name, k));
        }
        if name.is_empty() && !quoted {
            return Err("Expected selector but got end of field.".to_string());
        }
        if name == b"_" {
            return Ok(Atom::Last);
        }
        if !name.is_empty() && name.iter().all(|c| c.is_ascii_digit()) {
            if let Ok(i) = std::str::from_utf8(&name).unwrap().parse::<usize>() {
                return Ok(Atom::Index(i));
            }
        }
        Ok(Atom::Name(name))
    }
}

fn lossy(b: &[u8]) -> String {
    String::from_utf8_lossy(b).into_owned()
}

/// Resolve an atom to a 0-based column index.
fn resolve(a: &Atom, header: &[Vec<u8>]) -> Result<usize, String> {
    let n = header.len();
    match a {
        Atom::Last => Ok(n.saturating_sub(1)),
        Atom::Index(i) => {
            if *i == 0 || *i > n {
                Err(format!(
                    "Selector index {} is out of bounds. Index must be >= 1 and <= {}.",
                    i, n
                ))
            } else {
                Ok(i - 1)
            }
        }
        Atom::Name(name) => header
            .iter()
            .position(|h| h == name)
            .ok_or_else(|| {
                format!(
                    "Selector name '{}' does not exist as a named header in the given CSV data.",
                    lossy(name)
                )
            }),
        Atom::NameIdx(name, k) => {
            let occ: Vec<usize> = header
                .iter()
                .enumerate()
                .filter(|(_, h)| *h == name)
                .map(|(i, _)| i)
                .collect();
            if occ.is_empty() {
                return Err(format!(
                    "Selector name '{}' does not exist as a named header in the given CSV data.",
                    lossy(name)
                ));
            }
            if *k >= occ.len() {
                return Err(format!(
                    "Selector index '{}' for name '{}' is out of bounds. Must be >= 0 and <= {}.",
                    k,
                    lossy(name),
                    occ.len() - 1
                ));
            }
            Ok(occ[*k])
        }
    }
}

/// Compute the list of selected column indices (0-based, in output order).
fn selection_indices(sel: &Selection, header: &[Vec<u8>]) -> Result<Vec<usize>, String> {
    let n = header.len();
    let mut out: Vec<usize> = vec![];
    for it in &sel.items {
        match it {
            Item::Single(a) => out.push(resolve(a, header)?),
            Item::Range(s, e) => {
                let st = match s {
                    Some(a) => resolve(a, header)?,
                    None => 0,
                };
                let en = match e {
                    Some(a) => resolve(a, header)?,
                    None => n.saturating_sub(1),
                };
                if st <= en {
                    out.extend(st..=en);
                } else {
                    out.extend((en..=st).rev());
                }
            }
        }
    }
    if sel.invert {
        let mut keep = vec![false; n];
        for &i in &out {
            keep[i] = true;
        }
        return Ok((0..n).filter(|&i| !keep[i]).collect());
    }
    if sel.items.is_empty() {
        return Ok((0..n).collect());
    }
    Ok(out)
}

fn usage() -> ! {
    eprintln!("Usage:\n    qsv select [options] [--] <selection> [<input>]\n    qsv select --help");
    exit(1);
}

fn write_field(out: &mut Vec<u8>, f: &[u8], delim: u8) {
    let needs = f.iter().any(|&c| c == delim || c == b'"' || c == b'\n' || c == b'\r');
    if needs {
        out.push(b'"');
        for &c in f {
            if c == b'"' {
                out.push(b'"');
            }
            out.push(c);
        }
        out.push(b'"');
    } else {
        out.extend_from_slice(f);
    }
}

fn main() {
    let argv: Vec<String> = std::env::args().skip(1).collect();
    let mut no_headers = false;
    let mut delim: u8 = b',';
    let mut operands: Vec<String> = vec![];
    let mut i = 0;
    let mut end_opts = false;
    while i < argv.len() {
        let a = &argv[i];
        i += 1;
        if end_opts || a == "-" || !a.starts_with('-') {
            operands.push(a.clone());
            continue;
        }
        if a == "--" {
            end_opts = true;
            continue;
        }
        if a == "-h" || a == "--help" {
            println!("Usage:\n    qsv select [options] [--] <selection> [<input>]\n    qsv select --help");
            exit(0);
        }
        if a == "-n" || a == "--no-headers" {
            no_headers = true;
            continue;
        }
        if a == "-d" || a == "--delimiter" || a.starts_with("--delimiter=") {
            let val = if let Some(v) = a.strip_prefix("--delimiter=") {
                v.to_string()
            } else {
                if i >= argv.len() {
                    usage();
                }
                i += 1;
                argv[i - 1].clone()
            };
            let b = match val.as_str() {
                "\\t" | "\t" => b'\t',
                v if v.len() == 1 => v.as_bytes()[0],
                _ => {
                    eprintln!("Delimiter must be a single character.");
                    exit(1);
                }
            };
            delim = b;
            continue;
        }
        if a.starts_with("-d") && a.len() > 2 && !a.starts_with("--") {
            let v = &a[2..];
            delim = if v == "\\t" { b'\t' } else { v.as_bytes()[0] };
            continue;
        }
        usage();
    }
    if operands.is_empty() {
        usage();
    }
    let sel_text = operands[0].clone();
    let input = operands.get(1).cloned();

    let sel = match parse_selection(sel_text.as_bytes()) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("{}", e);
            exit(2);
        }
    };

    let data: Vec<u8> = match &input {
        Some(path) => {
            let ext = std::path::Path::new(path)
                .extension()
                .map(|e| e.to_string_lossy().to_lowercase())
                .unwrap_or_default();
            if !matches!(ext.as_str(), "csv" | "tsv" | "tab" | "ssv") {
                eprintln!(
                    "io error: {} is using an unsupported file format: {}. Set QSV_SKIP_FORMAT_CHECK to skip input format checking.",
                    path, ext
                );
                exit(1);
            }
            match std::fs::read(path) {
                Ok(d) => d,
                Err(e) => {
                    eprintln!("io error: {}", e);
                    exit(1);
                }
            }
        }
        None => {
            let mut d = vec![];
            if let Err(e) = std::io::stdin().read_to_end(&mut d) {
                eprintln!("io error: {}", e);
                exit(1);
            }
            d
        }
    };
    let data: &[u8] = if data.starts_with(&[0xEF, 0xBB, 0xBF]) { &data[3..] } else { &data };
    if data.is_empty() {
        eprintln!("Input is empty.");
        exit(1);
    }

    let mut rdr = csv::ReaderBuilder::new()
        .has_headers(false)
        .flexible(false)
        .delimiter(delim)
        .from_reader(data);
    let stdout = std::io::stdout();
    let mut out = std::io::BufWriter::new(stdout.lock());
    let mut buf: Vec<u8> = vec![];
    let mut rec = csv::ByteRecord::new();
    let mut cols: Option<Vec<usize>> = None;
    let mut code = 0;
    loop {
        match rdr.read_byte_record(&mut rec) {
            Ok(false) => break,
            Ok(true) => {}
            Err(e) => {
                let _ = out.flush();
                eprintln!("csv error: {}", e);
                code = 1;
                break;
            }
        }
        if cols.is_none() {
            let fields: Vec<Vec<u8>> = rec.iter().map(|f| f.to_vec()).collect();
            let ix = if no_headers {
                match selection_indices_noheader(&sel, fields.len()) {
                    Ok(v) => v,
                    Err(e) => {
                        eprintln!("{}", e);
                        exit(1);
                    }
                }
            } else {
                match selection_indices(&sel, &fields) {
                    Ok(v) => v,
                    Err(e) => {
                        eprintln!("{}", e);
                        exit(1);
                    }
                }
            };
            cols = Some(ix);
        }
        write_row(&mut out, &mut buf, &rec, cols.as_ref().unwrap());
    }
    let _ = out.flush();
    exit(code);
}

/// Without headers only indices can be resolved: names never match.
fn selection_indices_noheader(sel: &Selection, n: usize) -> Result<Vec<usize>, String> {
    let fake: Vec<Vec<u8>> = (0..n).map(|_| vec![0u8, 0u8, 1u8]).collect();
    selection_indices(sel, &fake)
}

fn write_row<W: Write>(out: &mut W, buf: &mut Vec<u8>, rec: &csv::ByteRecord, cols: &[usize]) {
    buf.clear();
    if cols.is_empty() || (cols.len() == 1 && rec.get(cols[0]).map_or(true, |f| f.is_empty())) {
        buf.extend_from_slice(b"\"\"\n");
    } else {
        for (k, &c) in cols.iter().enumerate() {
            if k > 0 {
                buf.push(b',');
            }
            write_field(buf, rec.get(c).unwrap_or(b""), b',');
        }
        buf.push(b'\n');
    }
    let _ = out.write_all(buf);
}
