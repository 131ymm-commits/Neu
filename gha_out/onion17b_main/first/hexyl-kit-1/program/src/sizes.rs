//! Take it when: byte counts print as `1.5K`, `10M`, `2.0k` (ls -h, du -h, numfmt) or options like `-c 10K` are read.
//! Call: `sizes::human(n: u64, unit: Unit, round: Round) -> String`; `sizes::parse(s: &str) -> Option<u64>`.
//! Promises: `Unit::{Iec (K,M by 1024), IecI (Ki,Mi), Si (k,M by 1000)}`; below one unit the plain number; one decimal under 10,
//!   none from 10, carried to the next unit (`1.0M`); `Round::{Up (ls, du, numfmt default), Down, Nearest}`, exact integer math.
//!   `parse`: digits then optional `b` (512), `K`/`k`/`KiB` (1024), `KB`/`kB` (1000), likewise M G T P E; None on junk or overflow.
//! Does not promise: numfmt's `B` suffix, padding, fractions or negative input; numfmt before 9.2 writes `K` for Si.
//! Example:
//!   use kit::sizes::*;
//!   assert_eq!(human(1536, Unit::Iec, Round::Up), "1.5K");
//! From: gnulib human.c and xstrtol suffixes.
//! Checked: `numfmt --to` in all units and roundings around every boundary; `head -c` suffixes.

#[derive(Clone, Copy, Debug)]
pub enum Unit {
    Iec,
    IecI,
    Si,
}

#[derive(Clone, Copy, Debug)]
pub enum Round {
    Up,
    Down,
    Nearest,
}

pub fn human(n: u64, unit: Unit, round: Round) -> String {
    let base: u128 = if matches!(unit, Unit::Si) { 1000 } else { 1024 };
    let n = u128::from(n);
    if n < base {
        return n.to_string();
    }
    let divide = |a: u128, b: u128| match round {
        Round::Up => a.div_ceil(b),
        Round::Down => a / b,
        Round::Nearest => (a + b / 2) / b,
    };
    let (mut k, mut div) = (1, base);
    while n / div >= base {
        div *= base;
        k += 1;
    }
    let tenths = divide(n * 10, div);
    let number = if n < 10 * div && tenths < 100 {
        format!("{}.{}", tenths / 10, tenths % 10)
    } else if n < 10 * div {
        "10".to_string()
    } else {
        let q = divide(n, div);
        if q >= base {
            k += 1;
            "1.0".to_string()
        } else {
            q.to_string()
        }
    };
    let letter = match unit {
        Unit::Si if k == 1 => "k",
        _ => &"KMGTPE"[k - 1..k],
    };
    let i = if matches!(unit, Unit::IecI) { "i" } else { "" };
    format!("{number}{letter}{i}")
}

pub fn parse(s: &str) -> Option<u64> {
    let digits = s.len() - s.trim_start_matches(|c: char| c.is_ascii_digit()).len();
    let (number, suffix) = s.split_at(digits);
    let number: u64 = number.parse().ok()?;
    let mut chars = suffix.chars();
    let factor = match chars.next() {
        None => 1,
        Some('b') if suffix == "b" => 512,
        Some(c) => {
            let power = if c == 'k' { 1 } else { "KMGTPE".find(c)? as u32 + 1 };
            let base: u64 = match chars.as_str() {
                "" | "iB" => 1024,
                "B" => 1000,
                _ => return None,
            };
            base.pow(power)
        }
    };
    number.checked_mul(factor)
}
