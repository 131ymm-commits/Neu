//! Take it when: backslash escapes must be decoded: `echo -e`, printf format or `%b`, `tr` sets, string literals of a language.
//! Call: `escapes::decode(s: &[u8], mode: Mode) -> (Vec<u8>, bool)`; `Mode::{Echo, PrintfB, Format}`; the bool is true when `\c` cut the output.
//! Promises: `\\ \a \b \e \f \n \r \t \v \xH[H]` in all modes; Echo: `\0NNN`, `\NNN` octal, `\c`; PrintfB: `\0NNN`, `\NNN`, `\"`, `\c`, `\uHHHH`, `\UHHHHHHHH`;
//!   Format (printf format, C-like literal): `\NNN` (1-3 digits), `\"`, `\uHHHH`, `\UHHHHHHHH`, `\c`. Unknown or incomplete escapes stay as written.
//! Does not promise: errors for bad escapes, C's `\'` and `\?`, `\N{..}`, `%` handling (see `cfmt`).
//! Example:
//!   assert_eq!(kit::escapes::decode(br"a\tb\c zz", kit::escapes::Mode::Echo), (b"a\tb".to_vec(), true));
//! From: GNU coreutils echo and printf.
//! Checked: /usr/bin/echo -e and /usr/bin/printf (format and `%b`) on every escape letter, digit runs and cut-offs.

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Mode {
    Echo,
    PrintfB,
    Format,
}

/// up to `max` digits of `radix` from the start of `s`: (value, digits used)
fn digits(s: &[u8], radix: u32, max: usize) -> (u32, usize) {
    s.iter().take(max).map_while(|&c| (c as char).to_digit(radix)).fold((0, 0), |(v, n), d| (v.wrapping_mul(radix).wrapping_add(d), n + 1))
}

pub fn decode(s: &[u8], mode: Mode) -> (Vec<u8>, bool) {
    let mut out = Vec::with_capacity(s.len());
    let mut i = 0;
    while i < s.len() {
        if s[i] != b'\\' || i + 1 == s.len() {
            out.push(s[i]);
            i += 1;
            continue;
        }
        let c = s[i + 1];
        i += 2;
        let simple = match c {
            b'\\' => b'\\',
            b'a' => 7,
            b'b' => 8,
            b'e' => 27,
            b'f' => 12,
            b'n' => b'\n',
            b'r' => b'\r',
            b't' => b'\t',
            b'v' => 11,
            b'"' if mode != Mode::Echo => b'"',
            b'c' => return (out, true),
            _ => 0,
        };
        if simple != 0 {
            out.push(simple);
            continue;
        }
        let rest = &s[i..];
        match c {
            b'x' if digits(rest, 16, 2).1 > 0 => {
                let (v, n) = digits(rest, 16, 2);
                out.push(v as u8);
                i += n;
            }
            b'0' if mode != Mode::Format => {
                let (v, n) = digits(rest, 8, 3);
                out.push(v as u8);
                i += n;
            }
            b'0'..=b'7' => {
                let (v, n) = digits(&s[i - 1..], 8, 3);
                out.push(v as u8);
                i += n - 1;
            }
            b'u' | b'U' if mode != Mode::Echo => {
                let len = if c == b'u' { 4 } else { 8 };
                let (v, n) = digits(rest, 16, len);
                match char::from_u32(v).filter(|_| n == len) {
                    Some(ch) => {
                        out.extend_from_slice(ch.encode_utf8(&mut [0; 4]).as_bytes());
                        i += n;
                    }
                    None => out.extend_from_slice(&[b'\\', c]),
                }
            }
            _ => out.extend_from_slice(&[b'\\', c]),
        }
    }
    (out, false)
}
