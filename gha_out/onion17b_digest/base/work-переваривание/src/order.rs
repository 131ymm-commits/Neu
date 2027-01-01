//! Take it when: strings are sorted as numbers, human sizes or versions (`sort -n`, `-h`, `-V`, `ls -v`).
//! Call: `order::numeric(a: &[u8], b: &[u8]) -> Ordering`; `order::human(a, b)`; `order::version(a, b)`.
//! Promises: `numeric`: leading blanks, `-`, digits, `.` fraction of any length; no number is 0; no `+` or exponent.
//!   `human`: sign, then unit suffix `K/k M G T P E`, then the number. `version`: GNU filevercmp (`a~1 < a < a1`, `9 < 10`,
//!   file suffixes like `.tar.gz` compared last, dot files first).
//! Does not promise: the last-resort whole-line comparison of `sort` (add `.then(a.cmp(b))`), thousands separators, `-g`.
//! Example:
//!   let mut v: Vec<&[u8]> = vec![b"f10", b"f9"];
//!   v.sort_by(|a, b| kit::order::version(a, b));
//!   assert_eq!(v, [b"f9" as &[u8], b"f10"]);
//! From: GNU sort numcompare and gnulib filevercmp (coreutils 9.1).
//! Checked: `sort -s -n`, `-h` and `-V` on thousands of generated strings.

use std::cmp::Ordering;

/// sign (-1, 0, 1), integer digits without leading zeros, fraction without trailing zeros, what follows
fn number(s: &[u8]) -> (i8, &[u8], &[u8], &[u8]) {
    let s = &s[s.iter().take_while(|&&c| c == b' ' || c == b'\t').count()..];
    let negative = s.first() == Some(&b'-');
    let s = &s[usize::from(negative)..];
    let digits = |s: &[u8]| s.iter().take_while(|c| c.is_ascii_digit()).count();
    let (int, mut rest) = s.split_at(digits(s));
    let int = &int[int.iter().take_while(|&&c| c == b'0').count()..];
    let mut fraction: &[u8] = b"";
    if let Some(after) = rest.strip_prefix(b".") {
        (fraction, rest) = after.split_at(digits(after));
        while let Some(f) = fraction.strip_suffix(b"0") {
            fraction = f;
        }
    }
    let sign = match () {
        _ if int.is_empty() && fraction.is_empty() => 0,
        _ if negative => -1,
        _ => 1,
    };
    (sign, int, fraction, rest)
}

fn magnitude(a: (&[u8], &[u8]), b: (&[u8], &[u8])) -> Ordering {
    a.0.len().cmp(&b.0.len()).then(a.0.cmp(b.0)).then(a.1.cmp(b.1))
}

pub fn numeric(a: &[u8], b: &[u8]) -> Ordering {
    let (x, y) = (number(a), number(b));
    x.0.cmp(&y.0).then_with(|| {
        let m = magnitude((x.1, x.2), (y.1, y.2));
        if x.0 < 0 { m.reverse() } else { m }
    })
}

pub fn human(a: &[u8], b: &[u8]) -> Ordering {
    let rank = |n: (i8, &[u8], &[u8], &[u8])| {
        let unit = n.3.first().and_then(|&c| b"KMGTPE".iter().position(|&u| u == if c == b'k' { b'K' } else { c }));
        i32::from(n.0) * unit.map_or(1, |u| u as i32 + 2)
    };
    rank(number(a)).cmp(&rank(number(b))).then_with(|| numeric(a, b))
}

/// Debian's comparison: runs of non-digits by character weight, runs of digits by value
fn verrevcmp(a: &[u8], b: &[u8]) -> Ordering {
    let weight = |s: &[u8], i: usize| match s.get(i) {
        None => 0,
        Some(c) if c.is_ascii_digit() => 0,
        Some(&b'~') => -1,
        Some(&c) if c.is_ascii_alphabetic() => i32::from(c),
        Some(&c) => i32::from(c) + 256,
    };
    let (mut i, mut j) = (0, 0);
    while i < a.len() || j < b.len() {
        while a.get(i).is_some_and(|c| !c.is_ascii_digit()) || b.get(j).is_some_and(|c| !c.is_ascii_digit()) {
            match weight(a, i).cmp(&weight(b, j)) {
                Ordering::Equal => (i, j) = (i + 1, j + 1),
                o => return o,
            }
        }
        let run = |s: &[u8], i: &mut usize| {
            let start = *i;
            while s.get(*i).is_some_and(u8::is_ascii_digit) {
                *i += 1;
            }
            let digits = &s[start..*i];
            (start, start + digits.iter().take_while(|&&c| c == b'0').count(), *i)
        };
        let (x, y) = (run(a, &mut i), run(b, &mut j));
        match magnitude((&a[x.1..x.2], b""), (&b[y.1..y.2], b"")) {
            Ordering::Equal => {}
            o => return o,
        }
    }
    Ordering::Equal
}

/// the length of `s` without its suffix `(\.[A-Za-z~][A-Za-z0-9~]*)*`
fn stem(s: &[u8]) -> usize {
    let mut end = s.len();
    for (i, part) in s.rsplit(|&c| c == b'.').scan(s.len(), |at, p| {
        *at -= p.len();
        let i = *at;
        *at = at.saturating_sub(1);
        Some((i, p))
    }) {
        let suffix = part.first().is_some_and(|&c| c.is_ascii_alphabetic() || c == b'~') && part.iter().all(|&c| c.is_ascii_alphanumeric() || c == b'~');
        if i == 0 || !suffix {
            break;
        }
        end = i - 1;
    }
    end
}

pub fn version(a: &[u8], b: &[u8]) -> Ordering {
    // empty, ".", "..", other dot files, the rest
    let class = |s: &[u8]| match s {
        b"" => 0,
        b"." => 1,
        b".." => 2,
        _ if s[0] == b'.' => 3,
        _ => 4,
    };
    class(a).cmp(&class(b)).then_with(|| verrevcmp(&a[..stem(a)], &b[..stem(b)])).then_with(|| verrevcmp(a, b))
}
