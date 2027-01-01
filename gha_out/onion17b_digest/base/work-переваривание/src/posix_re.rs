//! Take it when: the program accepts grep/sed/awk/expr patterns (POSIX BRE or ERE with GNU extensions).
//! Call: `posix_re::translate(pat: &str, extended: bool) -> Result<String, String>` (Rust regex syntax); `posix_re::compile(pat, extended, ignore_case) -> Result<regex::bytes::Regex, String>`.
//! Promises: BRE `\( \) \{m,n\} \| \+ \?` and literal `+ ? | ( ) {`; literal `*` first; `^ $` anchors by position in BRE;
//!   brackets with classes `[:alpha:]`, literal `\` and leading `]`; `\w \W \s \S \b \B \< \>` and `\` + backquote or quote;
//!   in ERE a repeat with nothing to repeat is ignored; stacked repeats (`a**`, `a+?`) are greedy; `.` matches newline; ASCII, byte-oriented. Bad patterns give grep's message.
//! Does not promise: back-references (error), POSIX leftmost-longest (`a|ab` takes `a`), locales, multibyte characters.
//! Example:
//!   let re = kit::posix_re::compile(r"a\(b\|c\)\{2\}+", false, false).unwrap();
//!   assert!(re.is_match(b"xabc+"));
//! From: POSIX.2 grammar and GNU grep behaviour, onto the regex crate.
//! Checked: GNU `grep -o` and `grep -E -o` in the C locale, about 150 patterns over a corpus of odd lines.

pub fn compile(pat: &str, extended: bool, ignore_case: bool) -> Result<regex::bytes::Regex, String> {
    regex::bytes::RegexBuilder::new(&translate(pat, extended)?)
        .unicode(false)
        .case_insensitive(ignore_case)
        .build()
        .map_err(|e| e.to_string())
}

/// append `c` as a literal
fn literal(out: &mut String, c: char) {
    if c.is_ascii_punctuation() && !"<>".contains(c) {
        out.push('\\');
    }
    out.push(c);
}

pub fn translate(pat: &str, extended: bool) -> Result<String, String> {
    let p: Vec<char> = pat.chars().collect();
    let mut out = String::from("(?s)");
    let mut groups = Vec::new(); // start of each open group in `out`
    let mut atom: Option<usize> = None; // start of the last repeatable atom
    let mut repeated = false;
    let mut i = 0;
    while i < p.len() {
        let mut c = p[i];
        i += 1;
        // `special`: the character has its operator meaning
        let mut special = match c {
            '.' | '[' | '*' | '^' | '$' => true,
            '(' | ')' | '{' | '|' | '+' | '?' => extended,
            _ => false,
        };
        if c == '\\' {
            c = *p.get(i).ok_or("Trailing backslash")?;
            i += 1;
            if !extended && "(){|+?".contains(c) {
                special = true;
            } else {
                let class = match c {
                    'w' => "[0-9A-Za-z_]",
                    'W' => "[^0-9A-Za-z_]",
                    's' => r"[\t-\r ]",
                    'S' => r"[^\t-\r ]",
                    'b' => r"\b",
                    'B' => r"\B",
                    '<' => r"\b{start}",
                    '>' => r"\b{end}",
                    '`' => r"\A",
                    '\'' => r"\z",
                    '1'..='9' => return Err("back-references are not supported".into()),
                    _ => "",
                };
                atom = Some(out.len());
                repeated = false;
                if class.is_empty() {
                    literal(&mut out, c);
                } else {
                    out.push_str(class);
                    if "bB<>`'".contains(c) {
                        atom = None;
                    }
                }
                continue;
            }
        }
        let quantifier = match c {
            '*' | '+' | '?' if special && atom.is_some() => Some(c.to_string()),
            '{' if special && atom.is_some() => match interval(&p[i..], extended)? {
                Some((q, used)) => {
                    i += used;
                    Some(q)
                }
                None => None,
            },
            _ => None,
        };
        if let Some(q) = quantifier {
            if repeated {
                let start = atom.unwrap();
                out.insert_str(start, "(?:");
                out.push(')');
            }
            out.push_str(&q);
            repeated = true;
            continue;
        }
        // GNU ERE ignores a repeat operator with nothing before it
        if extended && special && atom.is_none() && "*+?".contains(c) {
            continue;
        }
        repeated = false;
        let here = out.len();
        atom = Some(here);
        match c {
            '.' if special => out.push('.'),
            '[' if special => i = bracket(&p, i, &mut out)?,
            '(' if special => {
                groups.push(here);
                out.push('(');
                atom = None;
            }
            ')' if special && !groups.is_empty() => {
                atom = groups.pop();
                out.push(')');
            }
            ')' if special && !extended => return Err("Unmatched ) or \\)".into()),
            '|' if special => {
                out.push('|');
                atom = None;
            }
            // in BRE they are anchors only at an edge of the pattern or of a branch
            '^' if extended || i == 1 || (i >= 3 && p[i - 3] == '\\' && "(|".contains(p[i - 2])) => {
                out.push('^');
                atom = None;
            }
            '$' if extended || i == p.len() || (p[i] == '\\' && p.get(i + 1).is_some_and(|&n| ")|".contains(n))) => {
                out.push('$');
                atom = None;
            }
            _ => literal(&mut out, c),
        }
    }
    if !groups.is_empty() {
        return Err("Unmatched ( or \\(".into());
    }
    Ok(out)
}

/// after `{`: `m}`, `m,}`, `,n}`, `m,n}` (with `\}` in BRE)
fn interval(p: &[char], extended: bool) -> Result<Option<(String, usize)>, String> {
    let close: &[char] = if extended { &['}'] } else { &['\\', '}'] };
    let body: String = p.iter().take_while(|c| c.is_ascii_digit() || **c == ',').collect();
    let used = body.len() + close.len();
    let (lo, hi) = match body.split_once(',') {
        Some((a, b)) => (a, Some(b)),
        None => (body.as_str(), None),
    };
    let number = |s: &str| if s.is_empty() { Some(0) } else { s.parse::<u32>().ok() };
    let valid = !body.is_empty() && p[body.len()..].starts_with(close);
    match (valid, number(lo), hi) {
        (true, Some(m), None) => Ok(Some((format!("{{{m}}}"), used))),
        (true, Some(m), Some("")) => Ok(Some((format!("{{{m},}}"), used))),
        (true, Some(m), Some(n)) if number(n).is_some_and(|n| n >= m) => Ok(Some((format!("{{{m},{n}}}"), used))),
        // GNU grep -E takes a malformed interval literally
        _ if extended && !valid => Ok(None),
        _ => Err("Invalid content of \\{\\}".into()),
    }
}

/// `i` is just after `[`; returns the index after the closing `]`
fn bracket(p: &[char], mut i: usize, out: &mut String) -> Result<usize, String> {
    let unmatched = "Unmatched [, [^, [:, [., or [=";
    out.push('[');
    if p.get(i) == Some(&'^') {
        out.push('^');
        i += 1;
    }
    let first = i;
    loop {
        let c = *p.get(i).ok_or(unmatched)?;
        if c == ']' && i > first {
            break;
        }
        if c == '[' && p.get(i + 1).is_some_and(|k| ":.=".contains(*k)) {
            let kind = p[i + 1];
            let end = (i + 2..p.len()).find(|&j| p[j] == kind && p.get(j + 1) == Some(&']')).ok_or(unmatched)?;
            let name: String = p[i + 2..end].iter().collect();
            if kind == ':' {
                let known = "alnum alpha blank cntrl digit graph lower print punct space upper xdigit";
                if !known.split(' ').any(|k| k == name) {
                    return Err("Invalid character class name".into());
                }
                out.push_str(&format!("[:{name}:]"));
            } else {
                name.chars().for_each(|c| literal(out, c));
            }
            i = end + 2;
            continue;
        }
        literal(out, c);
        i += 1;
        if p.get(i) == Some(&'-') && p.get(i + 1).is_some_and(|&n| n != ']') {
            let hi = p[i + 1];
            if hi < c {
                return Err("Invalid range end".into());
            }
            out.push('-');
            literal(out, hi);
            i += 2;
        }
    }
    out.push(']');
    Ok(i + 1)
}
