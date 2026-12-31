use std::collections::{HashMap, VecDeque};
use std::io::{self, Read, Write};
use std::os::unix::ffi::{OsStrExt, OsStringExt};

const HELP: &str = "Usage: tsort [OPTION] [FILE]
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

fn fail_usage(msg: &[u8]) -> ! {
    let mut e = io::stderr();
    let _ = e.write_all(b"tsort: ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\nTry 'tsort --help' for more information.\n");
    std::process::exit(1);
}

fn os_err_text(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

fn is_c_space(b: u8) -> bool {
    matches!(b, b' ' | b'\t' | b'\n' | 0x0b | 0x0c | b'\r')
}

struct Graph {
    ids: HashMap<Vec<u8>, usize>,
    names: Vec<Vec<u8>>,
    count: Vec<usize>,
    succs: Vec<Vec<usize>>,
}

impl Graph {
    fn id(&mut self, name: &[u8]) -> usize {
        if let Some(&i) = self.ids.get(name) {
            return i;
        }
        let i = self.names.len();
        self.ids.insert(name.to_vec(), i);
        self.names.push(name.to_vec());
        self.count.push(0);
        self.succs.push(Vec::new());
        i
    }
}

/// Returns true if a loop was found.
fn tsort(data: &[u8], file: &str, out: &mut Vec<u8>) -> bool {
    let mut g = Graph {
        ids: HashMap::new(),
        names: Vec::new(),
        count: Vec::new(),
        succs: Vec::new(),
    };
    let mut pending: Option<usize> = None;
    let mut ntokens = 0usize;
    for tok in data.split(|&b| is_c_space(b)).filter(|t| !t.is_empty()) {
        ntokens += 1;
        let i = g.id(tok);
        match pending.take() {
            None => pending = Some(i),
            Some(j) => {
                g.succs[j].push(i);
                g.count[i] += 1;
            }
        }
    }
    if ntokens % 2 == 1 {
        let _ = io::stdout().flush();
        eprintln!("tsort: {}: input contains an odd number of tokens", file);
        std::process::exit(1);
    }

    let n = g.names.len();
    let mut order: Vec<usize> = (0..n).collect();
    order.sort_by(|&a, &b| g.names[a].cmp(&g.names[b]));

    let mut queued = vec![false; n];
    let mut printed = vec![false; n];
    let mut queue: VecDeque<usize> = VecDeque::new();
    for &i in &order {
        if g.count[i] == 0 {
            queued[i] = true;
            queue.push_back(i);
        }
    }

    let mut found_loop = false;
    let mut nprinted = 0usize;
    loop {
        while let Some(k) = queue.pop_front() {
            out.extend_from_slice(&g.names[k]);
            out.push(b'\n');
            printed[k] = true;
            nprinted += 1;
            for idx in (0..g.succs[k].len()).rev() {
                let s = g.succs[k][idx];
                if !queued[s] {
                    g.count[s] -= 1;
                    if g.count[s] == 0 {
                        queued[s] = true;
                        queue.push_back(s);
                    }
                }
            }
        }
        if nprinted == n {
            break;
        }
        // No node without predecessors: find a cycle.
        let start = *order.iter().find(|&&i| !printed[i]).unwrap();
        let mut path: Vec<usize> = Vec::new();
        let mut pos: HashMap<usize, usize> = HashMap::new();
        let mut cur = start;
        loop {
            pos.insert(cur, path.len());
            path.push(cur);
            let next = g.succs[cur].iter().copied().find(|&s| !printed[s]);
            match next {
                Some(s) => {
                    if let Some(&p) = pos.get(&s) {
                        let cycle = &path[p..];
                        if !found_loop {
                            let _ = io::stdout().flush();
                            let mut e = io::stderr();
                            let _ = writeln!(e, "tsort: {}: input contains a loop:", file);
                            for &c in cycle {
                                let _ = e.write_all(b"tsort: ");
                                let _ = e.write_all(&g.names[c]);
                                let _ = e.write_all(b"\n");
                            }
                        }
                        found_loop = true;
                        // Break the loop by releasing the node where it closes.
                        queued[s] = true;
                        queue.push_back(s);
                        break;
                    }
                    cur = s;
                }
                None => {
                    // Unreachable in practice: an unprinted node always has an unprinted successor.
                    queued[start] = true;
                    queue.push_back(start);
                    break;
                }
            }
        }
    }
    found_loop
}

fn main() {
    let args: Vec<Vec<u8>> = std::env::args_os().skip(1).map(|a| a.into_vec()).collect();
    let posix = std::env::var_os("POSIXLY_CORRECT").is_some();
    let longs: [(&str, bool); 2] = [("help", false), ("version", false)];
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let mut i = 0;
    let mut only_operands = false;
    while i < args.len() {
        let a = &args[i];
        i += 1;
        if only_operands || a.len() < 2 || a[0] != b'-' {
            if posix {
                only_operands = true;
            }
            operands.push(a.clone());
            continue;
        }
        if a == b"--" {
            only_operands = true;
            continue;
        }
        if a[1] == b'-' {
            let body = &a[2..];
            let (name, val) = match body.iter().position(|&b| b == b'=') {
                Some(p) => (&body[..p], Some(&body[p + 1..])),
                None => (body, None),
            };
            let matches: Vec<&(&str, bool)> = longs
                .iter()
                .filter(|(l, _)| l.as_bytes().starts_with(name))
                .collect();
            let exact = longs.iter().find(|(l, _)| l.as_bytes() == name);
            let chosen = if let Some(e) = exact {
                Some(e)
            } else if matches.len() == 1 {
                Some(matches[0])
            } else {
                None
            };
            match chosen {
                None => {
                    let mut m = b"unrecognized option '--".to_vec();
                    m.extend_from_slice(body);
                    m.push(b'\'');
                    fail_usage(&m);
                }
                Some((l, _)) => {
                    if val.is_some() {
                        let mut m = format!("option '--{}' doesn't allow an argument", l).into_bytes();
                        m.truncate(m.len());
                        fail_usage(&m);
                    }
                    if *l == "help" {
                        print!("{}", HELP);
                        std::process::exit(0);
                    } else {
                        print!("{}", VERSION);
                        std::process::exit(0);
                    }
                }
            }
        }
        // short options: none are defined
        let c = String::from_utf8_lossy(&a[1..2]).to_string();
        let mut m = format!("invalid option -- '{}'", c).into_bytes();
        m.truncate(m.len());
        fail_usage(&m);
    }
    if operands.len() > 1 {
        let mut m = b"extra operand '".to_vec();
        m.extend_from_slice(&operands[1]);
        m.push(b'\'');
        fail_usage(&m);
    }
    let file: Vec<u8> = operands.into_iter().next().unwrap_or_else(|| b"-".to_vec());
    let display = String::from_utf8_lossy(&file).to_string();

    let mut data = Vec::new();
    if file == b"-" {
        if let Err(e) = io::stdin().lock().read_to_end(&mut data) {
            eprintln!("tsort: -: {}", os_err_text(&e));
            std::process::exit(1);
        }
    } else {
        let path = std::ffi::OsStr::from_bytes(&file);
        let res = std::fs::File::open(path).and_then(|mut f| f.read_to_end(&mut data));
        if let Err(e) = res {
            eprintln!("tsort: {}: {}", display, os_err_text(&e));
            std::process::exit(1);
        }
    }

    let mut out = Vec::new();
    let loop_found = tsort(&data, &display, &mut out);
    let stdout = io::stdout();
    let mut lock = stdout.lock();
    let _ = lock.write_all(&out);
    let _ = lock.flush();
    std::process::exit(if loop_found { 1 } else { 0 });
}
