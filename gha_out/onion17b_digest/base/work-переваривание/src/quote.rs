//! Take it when: a file name or argument is echoed in a message or listing as GNU tools quote it.
//! Call: `quote::always(s: &[u8]) -> String` (`'a b'`, as in "cannot access 'x'"); `quote::needed(s)` (`printf %q`); `quote::c(s)` (`"a\n"`); `quote::locale(s)` (`‘x’`).
//! Promises: gnulib's shell-escape-always, shell-escape, c and locale styles in a UTF-8 locale: `"it's"`, `$'\n'` segments,
//!   control characters and invalid UTF-8 as escapes, printable Unicode as is.
//! Does not promise: the C/POSIX locale (there `‘x’` is `'x'` and non-ASCII is escaped), unassigned code points.
//! Example:
//!   assert_eq!(kit::quote::needed(b"a b"), "'a b'");
//!   assert_eq!(kit::quote::always(b"x"), "'x'");
//! From: gnulib quotearg, as met in coreutils.
//! Checked: `ls --quoting-style=...` and `printf %q` on every ASCII byte in several positions and on random mixtures.

/// characters of `s`; `Err` is a byte that is not UTF-8
fn chars(s: &[u8]) -> impl Iterator<Item = Result<char, u8>> {
    s.utf8_chunks().flat_map(|k| k.valid().chars().map(Ok).chain(k.invalid().iter().map(|&b| Err(b))))
}

/// the C escape of an unprintable character
fn escape(ch: Result<char, u8>) -> String {
    let named = |c| match c {
        '\x07' => Some("\\a"),
        '\x08' => Some("\\b"),
        '\x0c' => Some("\\f"),
        '\n' => Some("\\n"),
        '\r' => Some("\\r"),
        '\t' => Some("\\t"),
        '\x0b' => Some("\\v"),
        _ => None,
    };
    match ch {
        Ok(c) => match named(c) {
            Some(e) => e.to_string(),
            None => c.encode_utf8(&mut [0; 4]).bytes().map(|b| format!("\\{b:03o}")).collect(),
        },
        Err(b) => format!("\\{b:03o}"),
    }
}

fn shell(s: &[u8], always: bool) -> String {
    let lone_brace = s == b"{" || s == b"}";
    let leading = matches!(s.first(), Some(b'#' | b'~'));
    let mut must = s.is_empty() || lone_brace || leading;
    let mut has_quote = false;
    // whether "..." would do as well as '...'
    let mut plain = true;
    for (i, ch) in chars(s).enumerate() {
        match ch {
            Ok('\'') => has_quote = true,
            Ok(c) if c == ' ' || (i == 0 && leading) || lone_brace => must = true,
            Ok(c) if "!\"$&()*;<=>[^`|\\?".contains(c) => (must, plain) = (true, false),
            Ok(c) if c.is_control() => (must, plain) = (true, false),
            Ok(c) if c.is_ascii_punctuation() && !"%+,-./:]_@".contains(c) => plain = false,
            Ok(_) => {}
            Err(_) => (must, plain) = (true, false),
        }
    }
    if !always && !must && !has_quote {
        return String::from_utf8_lossy(s).into_owned();
    }
    if has_quote && plain {
        return format!("\"{}\"", String::from_utf8_lossy(s));
    }
    let mut out = String::from("'");
    // gnulib quirk: with a `'` and an unprintable last, it starts as if already inside `$'`
    let odd = |ch: Option<Result<char, u8>>| !matches!(ch, Some(Ok(c)) if !c.is_control());
    let mut escaping = has_quote && odd(chars(s).last());
    for ch in chars(s) {
        match ch {
            Ok('\'') => {
                out.push_str("'\\''");
                escaping = false;
            }
            Ok(c) if !c.is_control() => {
                if escaping {
                    out.push_str("''");
                    escaping = false;
                }
                out.push(c);
            }
            _ => {
                if !escaping {
                    out.push_str("'$'");
                    escaping = true;
                }
                out.push_str(&escape(ch));
            }
        }
    }
    out.push('\'');
    out
}

pub fn always(s: &[u8]) -> String {
    shell(s, true)
}

pub fn needed(s: &[u8]) -> String {
    shell(s, false)
}

fn backslashed(s: &[u8], open: char, close: char) -> String {
    let mut out = String::from(open);
    for ch in chars(s) {
        match ch {
            Ok(c) if c == '\\' || c == close => out.extend(['\\', c]),
            Ok(c) if !c.is_control() => out.push(c),
            _ => out.push_str(&escape(ch)),
        }
    }
    out.push(close);
    out
}

pub fn c(s: &[u8]) -> String {
    backslashed(s, '"', '"')
}

pub fn locale(s: &[u8]) -> String {
    backslashed(s, '‘', '’')
}
