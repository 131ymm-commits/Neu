use std::collections::{HashMap, VecDeque};
use std::io::{self, Read, Write};
use std::process::exit;

const USAGE: &str = "Usage: tsort [OPTION] [FILE]
Write totally ordered list consistent with the partial ordering in FILE.
With no FILE, or when FILE is -, read standard input.

      --help     display this help and exit
      --version  output version information and exit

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

fn try_help() -> ! {
    eprintln!("Try 'tsort --help' for more information.");
    exit(1);
}

fn usage_error(msg: &str) -> ! {
    eprintln!("tsort: {}", msg);
    try_help();
}

fn parse_args() -> Vec<Vec<u8>> {
    use std::os::unix::ffi::OsStringExt;
    let args: Vec<Vec<u8>> = std::env::args_os().skip(1).map(|a| a.into_vec()).collect();
    let posixly = std::env::var_os("POSIXLY_CORRECT").is_some();
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let mut i = 0;
    let mut only_operands = false;
    while i < args.len() {
        let a = &args[i];
        i += 1;
        if only_operands || a.len() < 2 || a[0] != b'-' {
            if posixly && !only_operands {
                only_operands = true;
            }
            operands.push(a.clone());
            continue;
        }
        if a == b"--" {
            only_operands = true;
            continue;
        }
        if a.starts_with(b"--") {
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
            let full = String::from_utf8_lossy(body).into_owned();
            let chosen: &[u8] = if let Some(&exact) = opts.iter().find(|o| **o == name) {
                exact
            } else if matches.len() == 1 {
                matches[0]
            } else if matches.is_empty() {
                usage_error(&format!("unrecognized option '--{}'", full));
            } else {
                let mut s = format!("option '--{}' is ambiguous; possibilities:", full);
                for m in &matches {
                    s.push_str(&format!(" '--{}'", String::from_utf8_lossy(m)));
                }
                usage_error(&s);
            };
            if val.is_some() {
                usage_error(&format!(
                    "option '--{}' doesn't allow an argument",
                    String::from_utf8_lossy(chosen)
                ));
            }
            match chosen {
                b"help" => {
                    print!("{}", USAGE);
                    exit(0);
                }
                _ => {
                    print!("{}", VERSION);
                    exit(0);
                }
            }
        }
        // short options: none are defined
        let c = a[1];
        let shown = String::from_utf8_lossy(&[c]).into_owned();
        usage_error(&format!("invalid option -- '{}'", shown));
    }
    operands
}

struct Node {
    name: Vec<u8>,
    count: usize,
    succ: Vec<usize>,
    // 0 = waiting, 1 = queued or output
    queued: bool,
}

fn is_space(c: u8) -> bool {
    matches!(c, b' ' | b'\t' | b'\n' | b'\x0b' | b'\x0c' | b'\r')
}

fn main() {
    let operands = parse_args();
    if operands.len() > 1 {
        let s = String::from_utf8_lossy(&operands[1]).into_owned();
        usage_error(&format!("extra operand '{}'", s));
    }
    let (display, data) = {
        let name: Vec<u8> = operands.first().cloned().unwrap_or_else(|| b"-".to_vec());
        if name == b"-" {
            let mut buf = Vec::new();
            if let Err(e) = io::stdin().lock().read_to_end(&mut buf) {
                fail_read(&name, &e);
            }
            ("-".to_string(), buf)
        } else {
            use std::os::unix::ffi::OsStrExt;
            let path = std::path::Path::new(std::ffi::OsStr::from_bytes(&name));
            let disp = String::from_utf8_lossy(&name).into_owned();
            let mut f = match std::fs::File::open(path) {
                Ok(f) => f,
                Err(e) => {
                    eprintln!("tsort: '{}': {}", disp, io_msg(&e));
                    exit(1);
                }
            };
            let mut buf = Vec::new();
            if let Err(e) = f.read_to_end(&mut buf) {
                fail_read(&name, &e);
            }
            (disp, buf)
        }
    };

    // tokenize
    let mut tokens: Vec<&[u8]> = Vec::new();
    let mut i = 0;
    while i < data.len() {
        while i < data.len() && is_space(data[i]) {
            i += 1;
        }
        if i >= data.len() {
            break;
        }
        let start = i;
        while i < data.len() && !is_space(data[i]) {
            i += 1;
        }
        tokens.push(&data[start..i]);
    }
    if tokens.len() % 2 != 0 {
        eprintln!("tsort: {}: input contains an odd number of tokens", display);
        exit(1);
    }

    let mut nodes: Vec<Node> = Vec::new();
    let mut ids2: HashMap<Vec<u8>, usize> = HashMap::new();
    let mut pairs: Vec<(usize, usize)> = Vec::new();
    for pair in tokens.chunks(2) {
        let mut idx = [0usize; 2];
        for (k, t) in pair.iter().enumerate() {
            idx[k] = match ids2.get(*t) {
                Some(&x) => x,
                None => {
                    let x = nodes.len();
                    nodes.push(Node {
                        name: t.to_vec(),
                        count: 0,
                        succ: Vec::new(),
                        queued: false,
                    });
                    ids2.insert(t.to_vec(), x);
                    x
                }
            };
        }
        pairs.push((idx[0], idx[1]));
    }
    for &(a, b) in &pairs {
        nodes[b].count += 1;
        nodes[a].succ.push(b);
    }
    // successors are visited most recently added first
    for n in nodes.iter_mut() {
        n.succ.reverse();
    }

    let mut sorted: Vec<usize> = (0..nodes.len()).collect();
    sorted.sort_by(|&x, &y| nodes[x].name.cmp(&nodes[y].name));

    let mut queue: VecDeque<usize> = VecDeque::new();
    for &v in &sorted {
        if nodes[v].count == 0 {
            nodes[v].queued = true;
            queue.push_back(v);
        }
    }

    let mut out: Vec<u8> = Vec::new();
    let mut loop_reported = false;
    let mut exit_status = 0;
    let mut remaining = nodes.len();
    loop {
        while let Some(v) = queue.pop_front() {
            remaining -= 1;
            out.extend_from_slice(&nodes[v].name);
            out.push(b'\n');
            let succs = nodes[v].succ.clone();
            for w in succs {
                if !nodes[w].queued {
                    nodes[w].count -= 1;
                    if nodes[w].count == 0 {
                        nodes[w].queued = true;
                        queue.push_back(w);
                    }
                }
            }
        }
        if remaining == 0 {
            break;
        }
        // a cycle exists among the waiting nodes; find it
        let cycle = find_cycle(&nodes, &sorted);
        if !loop_reported {
            loop_reported = true;
            eprintln!("tsort: {}: input contains a loop:", display);
            for &c in &cycle {
                eprintln!("tsort: {}", String::from_utf8_lossy(&nodes[c].name));
            }
        }
        exit_status = 1;
        // break the loop by forcing its first node out
        let head = cycle[0];
        nodes[head].count = 0;
        nodes[head].queued = true;
        queue.push_back(head);
    }

    let stdout = io::stdout();
    let mut lock = stdout.lock();
    let _ = lock.write_all(&out);
    let _ = lock.flush();
    exit(exit_status);
}

/// Depth-first search over waiting nodes for a cycle; returns the cycle's nodes
/// in path order, starting at the node where the cycle closes.
fn find_cycle(nodes: &[Node], sorted: &[usize]) -> Vec<usize> {
    let n = nodes.len();
    let mut visited = vec![false; n];
    let mut on_stack = vec![false; n];
    for &start in sorted {
        if nodes[start].queued || visited[start] {
            continue;
        }
        let mut stack: Vec<(usize, usize)> = vec![(start, 0)];
        visited[start] = true;
        on_stack[start] = true;
        while let Some(&mut (v, ref mut next)) = stack.last_mut() {
            if *next < nodes[v].succ.len() {
                let w = nodes[v].succ[*next];
                *next += 1;
                if nodes[w].queued {
                    continue;
                }
                if on_stack[w] {
                    let pos = stack.iter().position(|&(x, _)| x == w).unwrap();
                    return stack[pos..].iter().map(|&(x, _)| x).collect();
                }
                if !visited[w] {
                    visited[w] = true;
                    on_stack[w] = true;
                    stack.push((w, 0));
                }
            } else {
                on_stack[v] = false;
                stack.pop();
            }
        }
    }
    // unreachable for consistent graphs; fall back to the first waiting node
    vec![*sorted.iter().find(|&&v| !nodes[v].queued).unwrap()]
}

fn io_msg(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

fn fail_read(name: &[u8], e: &io::Error) -> ! {
    let disp = String::from_utf8_lossy(name).into_owned();
    eprintln!("tsort: '{}': {}", disp, io_msg(e));
    exit(1);
}
