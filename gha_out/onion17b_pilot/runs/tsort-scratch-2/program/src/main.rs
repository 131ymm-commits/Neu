use std::collections::{HashMap, VecDeque};
use std::io::{self, Read, Write};
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::process::exit;

const PROG: &str = "tsort";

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

fn try_help_and_exit() -> ! {
    eprintln!("Try '{} --help' for more information.", PROG);
    exit(1);
}

fn fail(msg: &[u8]) -> ! {
    let mut e = io::stderr();
    let _ = e.write_all(PROG.as_bytes());
    let _ = e.write_all(b": ");
    let _ = e.write_all(msg);
    let _ = e.write_all(b"\n");
    exit(1);
}

/// Error text of an io::Error without the " (os error N)" suffix.
fn io_text(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error") {
        Some(p) => s[..p].to_string(),
        None => s,
    }
}

/// Quote a file name roughly like GNU quotef (shell-escape style).
fn quotef(name: &[u8]) -> Vec<u8> {
    let safe = |c: u8| c.is_ascii_alphanumeric() || b"-_./:,+@%=".contains(&c);
    if !name.is_empty() && name.iter().all(|&c| safe(c)) {
        return name.to_vec();
    }
    if name.is_empty() {
        return b"''".to_vec();
    }
    let has_ctrl = name.iter().any(|&c| c < 0x20 || c == 0x7f || c >= 0x80);
    let mut out = Vec::new();
    if has_ctrl {
        let mut in_single = false;
        for &c in name {
            if c < 0x20 || c == 0x7f || c >= 0x80 {
                if in_single {
                    out.push(b'\'');
                    in_single = false;
                }
                let esc: Vec<u8> = match c {
                    b'\x07' => b"\\a".to_vec(),
                    b'\x08' => b"\\b".to_vec(),
                    b'\x0c' => b"\\f".to_vec(),
                    b'\n' => b"\\n".to_vec(),
                    b'\r' => b"\\r".to_vec(),
                    b'\t' => b"\\t".to_vec(),
                    b'\x0b' => b"\\v".to_vec(),
                    _ => format!("\\{:03o}", c).into_bytes(),
                };
                out.push(b'$');
                out.push(b'\'');
                out.extend_from_slice(&esc);
                out.push(b'\'');
            } else {
                if !in_single {
                    out.push(b'\'');
                    in_single = true;
                }
                if c == b'\'' {
                    out.extend_from_slice(b"'\\''");
                } else {
                    out.push(c);
                }
            }
        }
        if in_single {
            out.push(b'\'');
        }
        return out;
    }
    if name.contains(&b'\'') {
        out.push(b'"');
        for &c in name {
            if matches!(c, b'"' | b'\\' | b'$' | b'`') {
                out.push(b'\\');
            }
            out.push(c);
        }
        out.push(b'"');
        return out;
    }
    out.push(b'\'');
    out.extend_from_slice(name);
    out.push(b'\'');
    out
}

fn main() {
    let args: Vec<Vec<u8>> = std::env::args_os().skip(1).map(|a| a.into_vec()).collect();
    const LONG: [&str; 2] = ["help", "version"];
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let mut i = 0;
    let mut only_operands = false;
    while i < args.len() {
        let a = &args[i];
        i += 1;
        if only_operands || a.len() < 2 || a[0] != b'-' {
            operands.push(a.clone());
            continue;
        }
        if a[1] == b'-' {
            if a.len() == 2 {
                only_operands = true;
                continue;
            }
            let body = &a[2..];
            let (name, val) = match body.iter().position(|&c| c == b'=') {
                Some(p) => (&body[..p], Some(&body[p + 1..])),
                None => (body, None),
            };
            let name_s = String::from_utf8_lossy(name).to_string();
            let matches: Vec<&str> = if let Some(e) = LONG.iter().find(|l| **l == name_s) {
                vec![*e]
            } else {
                LONG.iter().copied().filter(|l| l.starts_with(&name_s)).collect()
            };
            if matches.len() != 1 {
                let shown = String::from_utf8_lossy(a).to_string();
                if matches.is_empty() {
                    fail(format!("unrecognized option '{}'", shown).as_bytes());
                } else {
                    fail(format!("option '{}' is ambiguous", shown).as_bytes());
                }
            }
            if val.is_some() {
                fail(format!("option '--{}' doesn't allow an argument", matches[0]).as_bytes());
            }
            match matches[0] {
                "help" => {
                    print!("{}", HELP);
                    exit(0);
                }
                _ => {
                    print!("{}", VERSION);
                    exit(0);
                }
            }
        } else {
            fail_invalid(a[1]);
        }
    }

    if operands.len() > 1 {
        let msg = format!(
            "extra operand '{}'",
            String::from_utf8_lossy(&operands[1])
        );
        eprintln!("{}: {}", PROG, msg);
        try_help_and_exit();
    }

    let file: Vec<u8> = operands.into_iter().next().unwrap_or_else(|| b"-".to_vec());
    let data = if file == b"-" {
        let mut buf = Vec::new();
        if let Err(e) = io::stdin().lock().read_to_end(&mut buf) {
            let mut m = b"-: read error: ".to_vec();
            m.extend_from_slice(io_text(&e).as_bytes());
            fail(&m);
        }
        buf
    } else {
        let path = std::path::Path::new(std::ffi::OsStr::from_bytes(&file));
        let mut f = match std::fs::File::open(path) {
            Ok(f) => f,
            Err(e) => {
                let mut m = quotef(&file);
                m.extend_from_slice(b": ");
                m.extend_from_slice(io_text(&e).as_bytes());
                fail(&m);
            }
        };
        let mut buf = Vec::new();
        if let Err(e) = f.read_to_end(&mut buf) {
            let mut m = quotef(&file);
            m.extend_from_slice(b": read error: ");
            m.extend_from_slice(io_text(&e).as_bytes());
            fail(&m);
        }
        buf
    };

    let tokens: Vec<&[u8]> = data
        .split(|c| matches!(c, b' ' | b'\t' | b'\n' | b'\x0b' | b'\x0c' | b'\r'))
        .filter(|t| !t.is_empty())
        .collect();
    if tokens.len() % 2 != 0 {
        let mut m = file_display(&file);
        m.extend_from_slice(b": input contains an odd number of tokens");
        fail(&m);
    }

    let mut ids: HashMap<&[u8], usize> = HashMap::new();
    let mut names: Vec<&[u8]> = Vec::new();
    let mut count: Vec<usize> = Vec::new();
    let mut succ: Vec<Vec<usize>> = Vec::new();
    for pair in tokens.chunks(2) {
        let mut ids_of = [0usize; 2];
        for (k, t) in pair.iter().enumerate() {
            ids_of[k] = match ids.get(t) {
                Some(&id) => id,
                None => {
                    let id = names.len();
                    names.push(t);
                    count.push(0);
                    succ.push(Vec::new());
                    ids.insert(t, id);
                    id
                }
            };
        }
        let (j, k) = (ids_of[0], ids_of[1]);
        if j != k {
            succ[j].push(k);
            count[k] += 1;
        }
    }

    let n = names.len();
    let mut sorted: Vec<usize> = (0..n).collect();
    sorted.sort_by(|&a, &b| names[a].cmp(names[b]));

    let mut queue: VecDeque<usize> = VecDeque::new();
    for &k in &sorted {
        if count[k] == 0 {
            queue.push_back(k);
        }
    }
    let mut done = vec![false; n];
    let mut n_done = 0;
    let mut ok = true;
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    loop {
        while let Some(k) = queue.pop_front() {
            done[k] = true;
            n_done += 1;
            let _ = out.write_all(names[k]);
            let _ = out.write_all(b"\n");
            for &s in succ[k].iter().rev() {
                if count[s] > 0 {
                    count[s] -= 1;
                    if count[s] == 0 {
                        queue.push_back(s);
                    }
                }
            }
        }
        if n_done == n {
            break;
        }
        // Stuck: find a cycle among unprocessed nodes and break it.
        let _ = out.flush();
        let cycle = find_cycle(&sorted, &succ, &done);
        ok = false;
        let mut m = file_display(&file);
        m.extend_from_slice(b": input contains a loop:");
        eprintln!("{}: {}", PROG, String::from_utf8_lossy(&m));
        for &c in &cycle {
            let mut line = b"tsort: ".to_vec();
            line.extend_from_slice(names[c]);
            line.push(b'\n');
            let _ = io::stderr().write_all(&line);
        }
        let start = cycle[0];
        count[start] = 0;
        queue.push_back(start);
    }
    let _ = out.flush();
    drop(out);
    exit(if ok { 0 } else { 1 });
}

fn file_display(file: &[u8]) -> Vec<u8> {
    quotef(file)
}

fn fail_invalid(c: u8) -> ! {
    let mut e = io::stderr();
    let _ = e.write_all(format!("{}: invalid option -- '", PROG).as_bytes());
    let _ = e.write_all(&[c]);
    let _ = e.write_all(b"'\n");
    try_help_and_exit();
}

/// Iterative DFS over unprocessed nodes; returns the nodes of the first cycle found
/// (in path order), starting at the node the cycle closes on.
fn find_cycle(sorted: &[usize], succ: &[Vec<usize>], done: &[bool]) -> Vec<usize> {
    let n = succ.len();
    let mut state = vec![0u8; n]; // 0 new, 1 on stack, 2 finished
    for &s0 in sorted {
        if done[s0] || state[s0] != 0 {
            continue;
        }
        let mut stack: Vec<(usize, usize)> = vec![(s0, 0)];
        state[s0] = 1;
        while let Some(&mut (v, ref mut idx)) = stack.last_mut() {
            let edges: Vec<usize> = succ[v].iter().rev().copied().collect();
            if *idx < edges.len() {
                let w = edges[*idx];
                *idx += 1;
                if done[w] {
                    continue;
                }
                if state[w] == 1 {
                    let pos = stack.iter().position(|&(x, _)| x == w).unwrap();
                    return stack[pos..].iter().map(|&(x, _)| x).collect();
                }
                if state[w] == 0 {
                    state[w] = 1;
                    stack.push((w, 0));
                }
            } else {
                state[v] = 2;
                stack.pop();
            }
        }
    }
    Vec::new()
}
