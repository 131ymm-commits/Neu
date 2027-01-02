mod sizes;

use std::fs::File;
use std::io::{self, Read, Write};
use std::process::exit;

const USAGE: &str = "Usage: hexyl [OPTIONS] [FILE]";
const TRY_HELP: &str = "For more information, try '--help'.";

struct Opts {
    length: Option<u64>,
    skip: u64,
    squeeze: bool,
    display_offset: Option<u64>,
    border: Border,
    file: Option<String>,
}

#[derive(Clone, Copy, PartialEq)]
enum Border {
    Unicode,
    Ascii,
    None,
}

fn usage_error(msg: &str) -> ! {
    eprintln!("error: {msg}\n\n{USAGE}\n\n{TRY_HELP}");
    exit(2);
}

fn value_error(arg: &str, val: &str, why: &str) -> ! {
    eprintln!("error: invalid value '{val}' for '{arg}': {why}\n\n{TRY_HELP}");
    exit(2);
}

/// Parses a byte count with optional unit; `b` means the block size.
fn parse_count(s: &str, block: u64) -> Option<u64> {
    let digits = s.chars().take_while(|c| c.is_ascii_digit()).count();
    if digits == 0 {
        return None;
    }
    let (num, unit) = s.split_at(digits);
    let n: u64 = num.parse().ok()?;
    if unit.is_empty() {
        return Some(n);
    }
    if unit == "b" {
        return n.checked_mul(block);
    }
    sizes::parse(s)
}

fn parse_args() -> Opts {
    let argv: Vec<String> = std::env::args().skip(1).collect();
    // option specs: (long, short, takes value, canonical name)
    let specs: [(&str, Option<char>, bool); 9] = [
        ("length", Some('n'), true),
        ("bytes", Some('c'), true),
        ("skip", Some('s'), true),
        ("block-size", None, true),
        ("no-squeezing", Some('v'), false),
        ("color", None, true),
        ("border", None, true),
        ("display-offset", Some('o'), true),
        ("help", Some('h'), false),
    ];
    let mut length = None;
    let mut skip = 0u64;
    let mut block_size = 512u64;
    let mut squeeze = true;
    let mut display_offset = None;
    let mut border = Border::Unicode;
    let mut operands: Vec<String> = Vec::new();
    let mut i = 0;
    let mut only_operands = false;
    // first pass: block-size must be known before units are parsed
    let mut tmp: Vec<(String, String)> = Vec::new();
    let mut k = 0;
    while k < argv.len() {
        let a = argv[k].clone();
        k += 1;
        if a == "--" {
            break;
        }
        if let Some(rest) = a.strip_prefix("--block-size") {
            if let Some(v) = rest.strip_prefix('=') {
                tmp.push(("block-size".into(), v.to_string()));
            } else if rest.is_empty() && k < argv.len() {
                tmp.push(("block-size".into(), argv[k].clone()));
                k += 1;
            }
        }
    }
    if let Some((_, v)) = tmp.last() {
        match parse_count(v, 512) {
            Some(n) if n > 0 => block_size = n,
            _ => value_error("--block-size <SIZE>", v, "invalid size"),
        }
    }
    let mut set_length = |v: &str| {
        length = Some(parse_count(v, block_size).unwrap_or_else(|| {
            value_error("--length <N>", v, "invalid digit found in string")
        }));
    };
    let _ = &mut set_length;
    while i < argv.len() {
        let a = argv[i].clone();
        i += 1;
        if only_operands || a == "-" || !a.starts_with('-') {
            operands.push(a);
            continue;
        }
        if a == "--" {
            only_operands = true;
            continue;
        }
        let (opt_name, inline_val, short_cluster): (Option<usize>, Option<String>, Option<String>);
        if let Some(rest) = a.strip_prefix("--") {
            let (name, val) = match rest.split_once('=') {
                Some((n, v)) => (n.to_string(), Some(v.to_string())),
                None => (rest.to_string(), None),
            };
            let idx = specs.iter().position(|s| s.0 == name);
            let idx = match idx {
                Some(x) => x,
                None => usage_error(&format!("unexpected argument '--{name}' found")),
            };
            opt_name = Some(idx);
            inline_val = val;
            short_cluster = None;
        } else {
            opt_name = None;
            inline_val = None;
            short_cluster = Some(a[1..].to_string());
        }
        // Expand into a list of (spec index, value option)
        let mut items: Vec<(usize, Option<String>)> = Vec::new();
        match (opt_name, short_cluster) {
            (Some(idx), _) => {
                if specs[idx].2 {
                    items.push((idx, inline_val));
                } else {
                    if inline_val.is_some() {
                        usage_error(&format!("unexpected value for '--{}' found", specs[idx].0));
                    }
                    items.push((idx, None));
                }
            }
            (None, Some(cl)) => {
                let cs: Vec<char> = cl.chars().collect();
                let mut j = 0;
                while j < cs.len() {
                    let c = cs[j];
                    let idx = specs.iter().position(|s| s.1 == Some(c));
                    let idx = match idx {
                        Some(x) => x,
                        None => usage_error(&format!("unexpected argument '-{c}' found")),
                    };
                    if specs[idx].2 {
                        let rest: String = cs[j + 1..].iter().collect();
                        if !rest.is_empty() {
                            items.push((idx, Some(rest)));
                        } else if i < argv.len() {
                            items.push((idx, Some(argv[i].clone())));
                            i += 1;
                        } else {
                            usage_error(&format!(
                                "a value is required for '-{c} {}' but none was supplied",
                                value_name(idx)
                            ));
                        }
                        break;
                    } else {
                        items.push((idx, None));
                    }
                    j += 1;
                }
            }
            _ => {}
        }
        for (idx, val) in items {
            let (long, _, takes) = specs[idx];
            let val = if takes {
                match val {
                    Some(v) => Some(v),
                    None => {
                        if i < argv.len() {
                            i += 1;
                            Some(argv[i - 1].clone())
                        } else {
                            usage_error(&format!(
                                "a value is required for '--{long} {}' but none was supplied",
                                value_name(idx)
                            ));
                        }
                    }
                }
            } else {
                None
            };
            match long {
                "length" | "bytes" => {
                    let v = val.unwrap();
                    set_length(&v);
                }
                "skip" => {
                    let v = val.unwrap();
                    skip = parse_count(&v, block_size).unwrap_or_else(|| {
                        value_error("--skip <N>", &v, "invalid digit found in string")
                    });
                }
                "block-size" => {}
                "no-squeezing" => squeeze = false,
                "color" => {
                    let v = val.unwrap();
                    if !["always", "auto", "never"].contains(&v.as_str()) {
                        invalid_choice("--color <WHEN>", &v, "always, auto, never");
                    }
                }
                "border" => {
                    let v = val.unwrap();
                    border = match v.as_str() {
                        "unicode" => Border::Unicode,
                        "ascii" => Border::Ascii,
                        "none" => Border::None,
                        _ => invalid_choice("--border <STYLE>", &v, "unicode, ascii, none"),
                    };
                }
                "display-offset" => {
                    let v = val.unwrap();
                    display_offset = Some(parse_count(&v, block_size).unwrap_or_else(|| {
                        value_error("--display-offset <N>", &v, "invalid digit found in string")
                    }));
                }
                "help" => {
                    println!("{USAGE}");
                    exit(0);
                }
                _ => {}
            }
        }
    }
    if operands.len() > 1 {
        usage_error(&format!(
            "unexpected argument '{}' found\n\n  tip: to pass '{}' as a value, use '-- {}'",
            operands[1], operands[1], operands[1]
        ));
    }
    Opts {
        length,
        skip,
        squeeze,
        display_offset,
        border,
        file: operands.pop(),
    }
}

fn value_name(idx: usize) -> &'static str {
    match idx {
        0 | 1 => "<N>",
        2 => "<N>",
        3 => "<SIZE>",
        5 => "<WHEN>",
        6 => "<STYLE>",
        7 => "<N>",
        _ => "",
    }
}

fn invalid_choice(arg: &str, val: &str, choices: &str) -> ! {
    eprintln!(
        "error: invalid value '{val}' for '{arg}'\n  [possible values: {choices}]\n\n{TRY_HELP}"
    );
    exit(2);
}

fn panel_char(b: u8) -> char {
    match b {
        0x00 => '0',
        0x20 => ' ',
        0x21..=0x7e => b as char,
        b'\t' | b'\n' | b'\r' | 0x0b | 0x0c => '_',
        _ => '•',
    }
}

struct Frame {
    v: &'static str,
    s: &'static str,
}

fn frame(border: Border) -> Frame {
    match border {
        Border::Unicode => Frame { v: "│", s: "┊" },
        Border::Ascii => Frame { v: "|", s: "|" },
        Border::None => Frame { v: " ", s: " " },
    }
}

/// Renders one row; `data` may be empty (then the row is blank).
fn render_row(out: &mut String, f: &Frame, offset: &str, data: &[u8]) {
    out.push_str(f.v);
    out.push_str(offset);
    out.push_str(f.v);
    for i in 0..16 {
        if i == 8 {
            out.push(' ');
            out.push_str(f.s);
        }
        match data.get(i) {
            Some(b) => out.push_str(&format!(" {b:02x}")),
            None => out.push_str("   "),
        }
    }
    out.push(' ');
    out.push_str(f.v);
    for i in 0..16 {
        if i == 8 {
            out.push_str(f.s);
        }
        match data.get(i) {
            Some(&b) => out.push(panel_char(b)),
            None => out.push(' '),
        }
    }
    out.push_str(f.v);
    out.push('\n');
}

fn border_line(out: &mut String, left: &str, mid: &str, right: &str, fill: &str) {
    out.push_str(left);
    out.push_str(&fill.repeat(8));
    out.push_str(mid);
    out.push_str(&fill.repeat(25));
    out.push_str(mid);
    out.push_str(&fill.repeat(25));
    out.push_str(mid);
    out.push_str(&fill.repeat(8));
    out.push_str(mid);
    out.push_str(&fill.repeat(8));
    out.push_str(right);
    out.push('\n');
}

fn run(opts: &Opts) -> Result<(), String> {
    let mut input: Box<dyn Read> = match &opts.file {
        Some(f) => Box::new(File::open(f).map_err(|e| e.to_string())?),
        None => Box::new(io::stdin().lock()),
    };
    let f = frame(opts.border);
    let base = opts.display_offset.unwrap_or(opts.skip);
    let stdout = io::stdout();
    let mut w = io::BufWriter::new(stdout.lock());
    let mut out = String::new();

    // skip
    let mut to_skip = opts.skip;
    let mut buf = vec![0u8; 64 * 1024];
    while to_skip > 0 {
        let want = to_skip.min(buf.len() as u64) as usize;
        let n = input.read(&mut buf[..want]).map_err(|e| e.to_string())?;
        if n == 0 {
            break;
        }
        to_skip -= n as u64;
    }

    if opts.border != Border::None {
        border_line(&mut out, if opts.border == Border::Unicode { "┌" } else { "+" },
            if opts.border == Border::Unicode { "┬" } else { "+" },
            if opts.border == Border::Unicode { "┐" } else { "+" },
            if opts.border == Border::Unicode { "─" } else { "-" });
        w.write_all(out.as_bytes()).map_err(|e| e.to_string())?;
    }

    let mut remaining = opts.length.unwrap_or(u64::MAX);
    let mut pos: u64 = 0;
    let mut prev: Option<Vec<u8>> = None;
    let mut squeezed = false;
    let mut last_squeezed = false;
    let mut eof = false;
    while !eof && remaining > 0 {
        // fill one row of up to 16 bytes
        let mut row: Vec<u8> = Vec::with_capacity(16);
        while row.len() < 16 && remaining > 0 {
            let want = (16 - row.len()).min(remaining.min(16) as usize);
            let mut tmp = [0u8; 16];
            let n = input.read(&mut tmp[..want]).map_err(|e| e.to_string())?;
            if n == 0 {
                eof = true;
                break;
            }
            row.extend_from_slice(&tmp[..n]);
            remaining -= n as u64;
        }
        if row.is_empty() {
            break;
        }
        let addr = format!("{:08x}", base + pos);
        let uniform = row.iter().all(|&b| b == row[0]);
        let same = opts.squeeze && uniform && prev.as_deref() == Some(&row[..]);
        if same {
            if !squeezed {
                out.clear();
                render_row(&mut out, &f, "*       ", &[]);
                w.write_all(out.as_bytes()).map_err(|e| e.to_string())?;
                squeezed = true;
            }
            last_squeezed = true;
        } else {
            out.clear();
            render_row(&mut out, &f, &addr, &row);
            w.write_all(out.as_bytes()).map_err(|e| e.to_string())?;
            squeezed = false;
            last_squeezed = false;
            prev = Some(row.clone());
        }
        pos += row.len() as u64;
        if row.len() < 16 {
            break;
        }
    }
    if last_squeezed {
        out.clear();
        render_row(&mut out, &f, &format!("{:08x}", base + pos), &[]);
        w.write_all(out.as_bytes()).map_err(|e| e.to_string())?;
    }
    out.clear();
    if opts.border != Border::None {
        border_line(&mut out, if opts.border == Border::Unicode { "└" } else { "+" },
            if opts.border == Border::Unicode { "┴" } else { "+" },
            if opts.border == Border::Unicode { "┘" } else { "+" },
            if opts.border == Border::Unicode { "─" } else { "-" });
    }
    w.write_all(out.as_bytes()).map_err(|e| e.to_string())?;
    w.flush().map_err(|e| e.to_string())?;
    Ok(())
}

fn main() {
    let opts = parse_args();
    if let Err(e) = run(&opts) {
        eprintln!("Error: {e}");
        exit(1);
    }
}
