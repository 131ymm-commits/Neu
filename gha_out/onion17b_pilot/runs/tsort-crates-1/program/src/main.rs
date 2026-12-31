use std::collections::{BTreeMap, HashMap, VecDeque};
use std::io::{self, Read, Write};
use std::process::exit;

const PROG: &str = "tsort";

const HELP: &str = "Usage: tsort [OPTION] [FILE]
Write totally ordered list consistent with the partial ordering in FILE.
With no FILE, or when FILE is -, read standard input.

      --help        display this help and exit
      --version     output version information and exit

GNU coreutils online help: <https://www.gnu.org/software/coreutils/>
Report any translation bugs to <https://translationproject.org/team/>
Full documentation <https://www.gnu.org/software/coreutils/tsort>
or available locally via: info '(coreutils) tsort invocation'
";

const VERSION: &str = "tsort (GNU coreutils) 9.7
Copyright (C) 2025 Free Software Foundation, Inc.
License GPLv3+: GNU GPL version 3 or later <https://gnu.org/licenses/gpl.html>.
This is free software: you are free to change and redistribute it.
There is NO WARRANTY, to the extent permitted by law.

Written by Mark Kettenis.
";

fn usage_fail() -> ! {
    eprintln!("Try '{} --help' for more information.", PROG);
    exit(1);
}

fn quote(s: &[u8]) -> String {
    let s = String::from_utf8_lossy(s);
    format!("'{}'", s.replace('\'', "'\\''"))
}

fn os_msg(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

/// Parse options the way getopt_long does with no short options and
/// the long options --help and --version.
fn parse_args() -> Vec<Vec<u8>> {
    use std::os::unix::ffi::OsStringExt;
    let args: Vec<Vec<u8>> = std::env::args_os().skip(1).map(|a| a.into_vec()).collect();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut operands = Vec::new();
    let mut i = 0;
    while i < args.len() {
        let a = &args[i];
        i += 1;
        if a == b"--" {
            operands.extend(args[i..].iter().cloned());
            break;
        }
        if a.len() >= 2 && a[0] == b'-' && a[1] == b'-' {
            let body = &a[2..];
            let (name, val) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(&body[p + 1..])),
                None => (body, None),
            };
            let opts: [&[u8]; 2] = [b"help", b"version"];
            let matches: Vec<&[u8]> = opts
                .iter()
                .copied()
                .filter(|o| o.starts_with(name))
                .collect();
            let exact = opts.iter().copied().find(|o| *o == name);
            let chosen = if let Some(e) = exact {
                Some(e)
            } else if matches.len() == 1 {
                Some(matches[0])
            } else {
                None
            };
            match chosen {
                None if matches.is_empty() => {
                    eprintln!(
                        "{}: unrecognized option '{}'",
                        PROG,
                        String::from_utf8_lossy(a)
                    );
                    usage_fail();
                }
                None => {
                    eprintln!(
                        "{}: option '{}' is ambiguous",
                        PROG,
                        String::from_utf8_lossy(a)
                    );
                    usage_fail();
                }
                Some(o) => {
                    if val.is_some() {
                        eprintln!(
                            "{}: option '--{}' doesn't allow an argument",
                            PROG,
                            String::from_utf8_lossy(o)
                        );
                        usage_fail();
                    }
                    if o == b"help" {
                        print!("{}", HELP);
                    } else {
                        print!("{}", VERSION);
                    }
                    let _ = io::stdout().flush();
                    exit(0);
                }
            }
        } else if a.len() >= 2 && a[0] == b'-' {
            let c = a[1] as char;
            let s = String::from_utf8_lossy(&a[1..2]).to_string();
            let _ = c;
            eprintln!("{}: invalid option -- '{}'", PROG, s);
            usage_fail();
        } else {
            operands.push(a.clone());
            if posix {
                operands.extend(args[i..].iter().cloned());
                break;
            }
        }
    }
    operands
}

fn is_space(c: u8) -> bool {
    matches!(c, b' ' | b'\t' | b'\n' | 0x0b | 0x0c | b'\r')
}

struct Graph {
    names: Vec<Vec<u8>>,
    index: HashMap<Vec<u8>, usize>,
    succ: Vec<Vec<usize>>,
    count: Vec<i64>,
}

impl Graph {
    fn node(&mut self, s: &[u8]) -> usize {
        if let Some(&i) = self.index.get(s) {
            return i;
        }
        let i = self.names.len();
        self.names.push(s.to_vec());
        self.index.insert(s.to_vec(), i);
        self.succ.push(Vec::new());
        self.count.push(0);
        i
    }
}

fn run(data: &[u8], fname: &[u8]) -> bool {
    let mut g = Graph {
        names: Vec::new(),
        index: HashMap::new(),
        succ: Vec::new(),
        count: Vec::new(),
    };
    let mut pending: Option<usize> = None;
    let mut tok_start: Option<usize> = None;
    let mut toks: Vec<&[u8]> = Vec::new();
    for (i, &c) in data.iter().enumerate() {
        if is_space(c) {
            if let Some(s) = tok_start.take() {
                toks.push(&data[s..i]);
            }
        } else if tok_start.is_none() {
            tok_start = Some(i);
        }
    }
    if let Some(s) = tok_start {
        toks.push(&data[s..]);
    }
    if toks.len() % 2 == 1 {
        eprintln!(
            "{}: {}: input contains an odd number of tokens",
            PROG,
            String::from_utf8_lossy(fname)
        );
        return false;
    }
    let _ = &mut pending;
    for pair in toks.chunks(2) {
        let j = g.node(pair[0]);
        let k = g.node(pair[1]);
        g.succ[j].push(k);
        g.count[k] += 1;
    }

    let n = g.names.len();
    let mut printed = vec![false; n];
    let mut queued = vec![false; n];
    let mut queue: VecDeque<usize> = VecDeque::new();
    let mut zeros: BTreeMap<&[u8], usize> = BTreeMap::new();
    for i in 0..n {
        if g.count[i] == 0 {
            zeros.insert(&g.names[i], i);
        }
    }
    for (_, i) in zeros {
        queued[i] = true;
        queue.push_back(i);
    }
    let mut ok = true;
    let mut out: Vec<u8> = Vec::new();
    let mut remaining = n;
    while remaining > 0 {
        while let Some(u) = queue.pop_front() {
            printed[u] = true;
            remaining -= 1;
            out.extend_from_slice(&g.names[u]);
            out.push(b'\n');
            for idx in (0..g.succ[u].len()).rev() {
                let v = g.succ[u][idx];
                g.count[v] -= 1;
                if g.count[v] == 0 && !queued[v] {
                    queued[v] = true;
                    queue.push_back(v);
                }
            }
        }
        if remaining == 0 {
            break;
        }
        // No zero-count node: find a loop and break it.
        let cycle = find_loop(&g, &printed);
        match cycle {
            Some(cyc) => {
                ok = false;
                eprintln!(
                    "{}: {}: input contains a loop:",
                    PROG,
                    String::from_utf8_lossy(fname)
                );
                for &c in &cyc {
                    eprintln!("{}: {}", PROG, String::from_utf8_lossy(&g.names[c]));
                }
                let h = cyc[0];
                g.count[h] = 0;
                queued[h] = true;
                queue.push_back(h);
            }
            None => break,
        }
    }
    let stdout = io::stdout();
    let mut lock = stdout.lock();
    let _ = lock.write_all(&out);
    let _ = lock.flush();
    ok
}

fn find_loop(g: &Graph, printed: &[bool]) -> Option<Vec<usize>> {
    let n = g.names.len();
    // 0 = unvisited, 1 = on stack, 2 = finished
    let mut state = vec![0u8; n];
    for root in 0..n {
        if printed[root] || state[root] != 0 {
            continue;
        }
        let mut stack: Vec<(usize, usize)> = vec![(root, 0)];
        state[root] = 1;
        while let Some(&mut (u, ref mut pos)) = stack.last_mut() {
            let succs = &g.succ[u];
            if *pos >= succs.len() {
                state[u] = 2;
                stack.pop();
                continue;
            }
            let v = succs[succs.len() - 1 - *pos];
            *pos += 1;
            if printed[v] {
                continue;
            }
            match state[v] {
                0 => {
                    state[v] = 1;
                    stack.push((v, 0));
                }
                1 => {
                    let p = stack.iter().position(|&(x, _)| x == v).unwrap();
                    return Some(stack[p..].iter().map(|&(x, _)| x).collect());
                }
                _ => {}
            }
        }
    }
    None
}

fn main() {
    let operands = parse_args();
    if operands.len() > 1 {
        eprintln!("{}: extra operand {}", PROG, quote(&operands[1]));
        usage_fail();
    }
    let (data, fname): (Vec<u8>, Vec<u8>) = match operands.first() {
        None => (read_stdin(), b"-".to_vec()),
        Some(f) if f == b"-" => (read_stdin(), b"-".to_vec()),
        Some(f) => {
            use std::os::unix::ffi::OsStrExt;
            let path = std::path::Path::new(std::ffi::OsStr::from_bytes(f));
            let mut file = match std::fs::File::open(path) {
                Ok(x) => x,
                Err(e) => {
                    eprintln!(
                        "{}: cannot open {} for reading: {}",
                        PROG,
                        quote(f),
                        os_msg(&e)
                    );
                    exit(1);
                }
            };
            let mut buf = Vec::new();
            if let Err(e) = file.read_to_end(&mut buf) {
                eprintln!("{}: {}: read error: {}", PROG, String::from_utf8_lossy(f), os_msg(&e));
                exit(1);
            }
            (buf, f.clone())
        }
    };
    let ok = run(&data, &fname);
    exit(if ok { 0 } else { 1 });
}

fn read_stdin() -> Vec<u8> {
    let mut buf = Vec::new();
    if let Err(e) = io::stdin().lock().read_to_end(&mut buf) {
        eprintln!("{}: -: read error: {}", PROG, os_msg(&e));
        exit(1);
    }
    buf
}
