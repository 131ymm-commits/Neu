//! Take it when: the program has Unix-style options (`-abc`, `--long=v`, `--`) with GNU getopt_long errors.
//! Call: `args::parse(spec: &str, argv: &[String]) -> Result<Args, String>`; `a.has("all")`, `a.get("n") -> Option<&str>`, `a.all("e")`, `a.opts`, `a.operands`.
//! Promises: spec is space-separated entries `x|long`, `x`, `long`, with suffix `=` (value required) or `=?` (optional, only attached).
//!   An option is reported under its long name if it has one. Options and operands may mix; `--` ends options; `-` is an operand;
//!   unique long prefixes work. A leading `+` entry stops at the first operand. Error text is glibc's, without the `prog: ` prefix.
//! Does not promise: `--help` text, "Try ..." lines, exit codes (GNU tools mostly use 1, some 2), typed values, clap-style messages.
//! Example:
//!   let a = kit::args::parse("n|lines= v|verbose", &["-vn3".to_string(), "f".to_string()]).unwrap();
//!   assert_eq!((a.get("lines"), a.has("verbose"), &a.operands[..]), (Some("3"), true, &["f".to_string()][..]));
//! From: glibc getopt_long behaviour as used by uutils programs through clap.
//! Checked: util-linux `getopt` on hundreds of generated argument lists.

#[derive(Debug, Default)]
pub struct Args {
    /// (name, value) in the order given
    pub opts: Vec<(String, Option<String>)>,
    pub operands: Vec<String>,
}

impl Args {
    pub fn has(&self, name: &str) -> bool {
        self.opts.iter().any(|o| o.0 == name)
    }
    /// value of the last occurrence
    pub fn get(&self, name: &str) -> Option<&str> {
        self.opts.iter().rev().find(|o| o.0 == name).and_then(|o| o.1.as_deref())
    }
    pub fn all<'a>(&'a self, name: &'a str) -> impl Iterator<Item = &'a str> {
        self.opts.iter().filter(move |o| o.0 == name).filter_map(|o| o.1.as_deref())
    }
}

struct Spec<'a> {
    short: Option<char>,
    long: Option<&'a str>,
    /// 0 none, 1 required, 2 optional
    value: u8,
}

impl Spec<'_> {
    fn name(&self) -> String {
        self.long.map(str::to_string).unwrap_or_else(|| self.short.into_iter().collect())
    }
}

pub fn parse(spec: &str, argv: &[String]) -> Result<Args, String> {
    let mut stop_early = false;
    let mut specs = Vec::new();
    for e in spec.split_whitespace() {
        if e == "+" {
            stop_early = true;
            continue;
        }
        let (e, value) = match (e.strip_suffix("=?"), e.strip_suffix('=')) {
            (Some(s), _) => (s, 2),
            (_, Some(s)) => (s, 1),
            _ => (e, 0),
        };
        let (short, long) = match e.split_once('|') {
            Some((s, l)) => (s.chars().next(), Some(l)),
            None if e.chars().count() == 1 => (e.chars().next(), None),
            None => (None, Some(e)),
        };
        specs.push(Spec { short, long, value });
    }
    let mut out = Args::default();
    let mut it = argv.iter();
    while let Some(arg) = it.next() {
        if arg == "--" {
            out.operands.extend(it.by_ref().cloned());
        } else if let Some(body) = arg.strip_prefix("--") {
            let (key, attached) = match body.split_once('=') {
                Some((k, v)) => (k, Some(v.to_string())),
                None => (body, None),
            };
            let mut found: Vec<&Spec> = specs.iter().filter(|s| s.long == Some(key)).collect();
            if found.is_empty() {
                found = specs.iter().filter(|s| s.long.is_some_and(|l| l.starts_with(key))).collect();
            }
            let s = match found[..] {
                [s] => s,
                [] => return Err(format!("unrecognized option '{arg}'")),
                _ => {
                    let names: String = found.iter().map(|s| format!(" '--{}'", s.name())).collect();
                    return Err(format!("option '{arg}' is ambiguous; possibilities:{names}"));
                }
            };
            let value = match (s.value, attached) {
                (0, Some(_)) => return Err(format!("option '--{}' doesn't allow an argument", s.name())),
                (1, None) => Some(it.next().ok_or_else(|| format!("option '--{}' requires an argument", s.name()))?.clone()),
                (_, v) => v,
            };
            out.opts.push((s.name(), value));
        } else if arg.len() > 1 && arg.starts_with('-') {
            for (i, c) in arg.char_indices().skip(1) {
                let s = specs.iter().find(|s| s.short == Some(c)).ok_or_else(|| format!("invalid option -- '{c}'"))?;
                if s.value == 0 {
                    out.opts.push((s.name(), None));
                    continue;
                }
                let rest = &arg[i + c.len_utf8()..];
                let value = if !rest.is_empty() {
                    Some(rest.to_string())
                } else if s.value == 1 {
                    Some(it.next().ok_or_else(|| format!("option requires an argument -- '{c}'"))?.clone())
                } else {
                    None
                };
                out.opts.push((s.name(), value));
                break;
            }
        } else {
            out.operands.push(arg.clone());
            if stop_early {
                out.operands.extend(it.by_ref().cloned());
            }
        }
    }
    Ok(out)
}
