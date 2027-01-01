//! Take it when: the program takes a list such as `-f 1,3-5,7-` (cut-style fields, lines, columns).
//! Call: `ranges::parse(list: &str) -> Result<Ranges, String>`; `r.contains(n)`, `r.iter()` (merged `(lo, hi)`, `hi = usize::MAX` for open), `r.complement()`.
//! Promises: items `N`, `N-`, `-M`, `N-M` separated by commas or blanks, numbered from 1; result sorted; only overlapping
//!   ranges are merged (touching ones stay apart, as cut's output delimiter shows them).
//! Does not promise: negative or stepped ranges, cut's exact error wording, keeping the order given.
//! Example:
//!   let r = kit::ranges::parse("5-,2,1-2").unwrap();
//!   assert!(r.contains(1) && !r.contains(3) && r.contains(1000));
//! From: uucore ranges, GNU cut.
//! Checked: `cut -b` with and without `--complement` and `--output-delimiter` on several hundred lists.

#[derive(Debug, Clone, PartialEq)]
pub struct Ranges(Vec<(usize, usize)>);

impl Ranges {
    pub fn contains(&self, n: usize) -> bool {
        let i = self.0.partition_point(|r| r.1 < n);
        self.0.get(i).is_some_and(|r| r.0 <= n)
    }
    pub fn iter(&self) -> impl Iterator<Item = (usize, usize)> + '_ {
        self.0.iter().copied()
    }
    pub fn complement(&self) -> Ranges {
        let mut out = Vec::new();
        let mut next = 1;
        for &(lo, hi) in &self.0 {
            if lo > next {
                out.push((next, lo - 1));
            }
            if hi == usize::MAX {
                return Ranges(out);
            }
            next = hi + 1;
        }
        out.push((next, usize::MAX));
        Ranges(out)
    }
}

pub fn parse(list: &str) -> Result<Ranges, String> {
    let mut v = Vec::new();
    for item in list.split([',', ' ', '\t']) {
        let bad = || format!("invalid range: '{item}'");
        let number = |s: &str| {
            if !s.bytes().all(|b| b.is_ascii_digit()) {
                return Err(bad());
            }
            s.parse::<usize>().ok().filter(|&n| n > 0 && n < usize::MAX).ok_or_else(bad)
        };
        let r = match item.split_once('-') {
            None => {
                let n = number(item)?;
                (n, n)
            }
            Some(("", "")) => return Err(bad()),
            Some((a, b)) => (if a.is_empty() { 1 } else { number(a)? }, if b.is_empty() { usize::MAX } else { number(b)? }),
        };
        if r.1 < r.0 {
            return Err(bad());
        }
        v.push(r);
    }
    v.sort_unstable();
    let mut out: Vec<(usize, usize)> = Vec::new();
    for r in v {
        match out.last_mut() {
            Some(last) if r.0 <= last.1 => last.1 = last.1.max(r.1),
            _ => out.push(r),
        }
    }
    Ok(Ranges(out))
}
