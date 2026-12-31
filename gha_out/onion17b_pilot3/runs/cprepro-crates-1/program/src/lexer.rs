use crate::diag::{Diags, Loc};
use std::rc::Rc;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum K {
    Ident,
    Num,
    Char,
    Str,
    Punct,
    Other,
    Hdr,
    Comment,
    Placemarker,
    Eof,
}

#[derive(Clone, Debug)]
pub struct Tok {
    pub k: K,
    pub text: Rc<str>,
    pub file: u32,
    pub line: u32,
    pub col: u32,
    pub sol: bool,
    pub lead: bool,
    pub noexp: bool,
}

impl Tok {
    pub fn loc(&self) -> Loc {
        Loc { file: self.file, line: self.line, col: self.col }
    }
    pub fn is(&self, p: &str) -> bool {
        self.k == K::Punct && &*self.text == p
    }
    pub fn is_ident(&self, s: &str) -> bool {
        self.k == K::Ident && &*self.text == s
    }
    pub fn mk(k: K, text: &str) -> Tok {
        Tok { k, text: Rc::from(text), file: 0, line: 0, col: 0, sol: false, lead: false, noexp: false }
    }
}

#[derive(Clone, Copy)]
pub struct LC {
    pub c: u8,
    pub line: u32,
    pub col: u32,
}

pub struct Lexer {
    pub chars: Vec<LC>,
    pub pos: usize,
    pub file: u32,
    pub line_comment: bool,
    pub keep_comments: bool,
    pub trigraphs: bool,
    pub at_eof_emitted: bool,
}

const TRIGRAPHS: &[(u8, u8)] = &[
    (b'=', b'#'), (b'(', b'['), (b'/', b'\\'), (b')', b']'), (b'\'', b'^'),
    (b'<', b'{'), (b'!', b'|'), (b'>', b'}'), (b'-', b'~'),
];

impl Lexer {
    /// Build the logical character stream: splices removed, trigraphs replaced.
    pub fn new(text: &[u8], file: u32, trigraphs: bool, diags: &mut Diags) -> Lexer {
        let mut chars = Vec::with_capacity(text.len() + 1);
        let (mut line, mut col) = (1u32, 1u32);
        let mut i = 0;
        let n = text.len();
        while i < n {
            let c = text[i];
            // line splice
            if c == b'\\' {
                let mut j = i + 1;
                while j < n && (text[j] == b' ' || text[j] == b'\t') {
                    j += 1;
                }
                if j < n && text[j] == b'\n' {
                    if j > i + 1 {
                        let loc = Loc { file, line, col };
                        diags.warn("Wbackslash-newline-escape", Some(loc), "backslash and newline separated by space");
                    }
                    if j + 1 == n {
                        let loc = Loc { file, line, col };
                        diags.warn("Wnewline-eof", Some(loc), "backslash-newline at end of file");
                    }
                    i = j + 1;
                    line += 1;
                    col = 1;
                    continue;
                }
                if j == n && j > i + 1 {
                    // backslash + spaces at EOF: treat as plain
                }
            }
            if c == b'\r' && i + 1 < n && text[i + 1] == b'\n' {
                i += 1;
                continue;
            }
            if c == b'?' && i + 2 < n && text[i + 1] == b'?' {
                if let Some(&(_, m)) = TRIGRAPHS.iter().find(|t| t.0 == text[i + 2]) {
                    if trigraphs {
                        if m == b'\\' {
                            // a trigraph backslash may also splice
                            let mut j = i + 3;
                            while j < n && (text[j] == b' ' || text[j] == b'\t') {
                                j += 1;
                            }
                            if j < n && text[j] == b'\n' {
                                i = j + 1;
                                line += 1;
                                col = 1;
                                continue;
                            }
                        }
                        chars.push(LC { c: m, line, col });
                    } else {
                        let loc = Loc { file, line, col };
                        let msg = format!("trigraph ??{} ignored, use -trigraphs to enable", text[i + 2] as char);
                        diags.warn("Wtrigraphs", Some(loc), &msg);
                        for k in 0..3 {
                            chars.push(LC { c: text[i + k], line, col: col + k as u32 });
                        }
                    }
                    i += 3;
                    col += 3;
                    continue;
                }
            }
            chars.push(LC { c, line, col });
            if c == b'\n' {
                line += 1;
                col = 1;
            } else {
                col += 1;
            }
            i += 1;
        }
        chars.push(LC { c: b'\n', line, col });
        Lexer { chars, pos: 0, file, line_comment: true, keep_comments: false, trigraphs, at_eof_emitted: false }
    }

    fn peekc(&self, off: usize) -> u8 {
        self.chars.get(self.pos + off).map(|c| c.c).unwrap_or(0)
    }

    fn is_ident_start(c: u8) -> bool {
        c.is_ascii_alphabetic() || c == b'_' || c == b'$' || c >= 0x80
    }
    fn is_ident_char(c: u8) -> bool {
        c.is_ascii_alphanumeric() || c == b'_' || c == b'$' || c >= 0x80
    }

    /// Lex one token. `Eof` at end of input (repeatedly).
    pub fn lex(&mut self, diags: &mut Diags) -> Tok {
        let mut sol = self.pos == 0;
        let mut lead = false;
        let mut first = true;
        loop {
            if self.pos >= self.chars.len() - 1 {
                // end of file
                let lc = self.chars[self.chars.len() - 1];
                let mut t = Tok::mk(K::Eof, "");
                t.file = self.file;
                t.line = lc.line;
                t.col = lc.col;
                t.sol = true;
                t.lead = true;
                return t;
            }
            let c = self.chars[self.pos].c;
            match c {
                b'\n' => {
                    sol = true;
                    lead = true;
                    self.pos += 1;
                    first = false;
                    continue;
                }
                b' ' | b'\t' | 0x0b | 0x0c | b'\r' => {
                    lead = true;
                    self.pos += 1;
                    continue;
                }
                b'/' if self.peekc(1) == b'*' => {
                    let start = self.pos;
                    let lc = self.chars[start];
                    self.pos += 2;
                    while self.pos < self.chars.len() - 1 && !(self.chars[self.pos].c == b'*' && self.peekc(1) == b'/') {
                        self.pos += 1;
                    }
                    if self.pos >= self.chars.len() - 1 {
                        diags.error(Some(Loc { file: self.file, line: lc.line, col: lc.col }), "unterminated /* comment");
                        self.pos = self.chars.len() - 1;
                    } else {
                        self.pos += 2;
                    }
                    if self.keep_comments {
                        let text = self.text_of(start, self.pos);
                        return self.mk_tok(K::Comment, &text, start, sol, lead, first);
                    }
                    lead = true;
                    continue;
                }
                b'/' if self.peekc(1) == b'/' && self.line_comment => {
                    let start = self.pos;
                    while self.pos < self.chars.len() - 1 && self.chars[self.pos].c != b'\n' {
                        self.pos += 1;
                    }
                    if self.keep_comments {
                        let text = self.text_of(start, self.pos);
                        return self.mk_tok(K::Comment, &text, start, sol, lead, first);
                    }
                    lead = true;
                    continue;
                }
                _ => break,
            }
        }
        let start = self.pos;
        let c0 = self.chars[start].c;
        let c1 = self.peekc(1);
        // prefixed literals
        let prefix_len = if (c0 == b'L' || c0 == b'U' || c0 == b'u') && (c1 == b'"' || c1 == b'\'') {
            1
        } else if c0 == b'u' && c1 == b'8' && self.peekc(2) == b'"' {
            2
        } else {
            0
        };
        if prefix_len > 0 || c0 == b'"' || c0 == b'\'' {
            let q = self.chars[start + prefix_len].c;
            let mut j = start + prefix_len + 1;
            let n = self.chars.len() - 1;
            let mut closed = false;
            while j < n {
                let ch = self.chars[j].c;
                if ch == b'\n' {
                    break;
                }
                if ch == b'\\' && j + 1 < n && self.chars[j + 1].c != b'\n' {
                    j += 2;
                    continue;
                }
                if ch == q {
                    closed = true;
                    j += 1;
                    break;
                }
                j += 1;
            }
            if !closed {
                let lc = self.chars[start];
                if q == b'"' {
                    diags.warn("Winvalid-pp-token", Some(Loc { file: self.file, line: lc.line, col: lc.col }), "missing terminating \" character");
                } else {
                    diags.warn("Winvalid-pp-token", Some(Loc { file: self.file, line: lc.line, col: lc.col }), "missing terminating ' character");
                }
                // rest of line becomes an unknown token
                let text = self.text_of(start, j);
                self.pos = j;
                return self.mk_tok(K::Other, &text, start, sol, lead, first);
            }
            self.pos = j;
            let k = if q == b'"' { K::Str } else { K::Char };
            let text = self.text_of(start, j);
            return self.mk_tok(k, &text, start, sol, lead, first);
        }
        if Self::is_ident_start(c0) || (c0 == b'\\' && (c1 == b'u' || c1 == b'U')) {
            let mut j = start;
            loop {
                let ch = self.chars[j].c;
                if Self::is_ident_char(ch) {
                    j += 1;
                } else if ch == b'\\' && (self.chars.get(j + 1).map(|c| c.c) == Some(b'u') || self.chars.get(j + 1).map(|c| c.c) == Some(b'U')) {
                    let need = if self.chars[j + 1].c == b'u' { 4 } else { 8 };
                    let ok = (0..need).all(|k| self.chars.get(j + 2 + k).map(|c| c.c.is_ascii_hexdigit()).unwrap_or(false));
                    if ok { j += 2 + need } else { break }
                } else {
                    break;
                }
            }
            if j == start {
                self.pos = start + 1;
                let text = self.text_of(start, start + 1);
                return self.mk_tok(K::Other, &text, start, sol, lead, first);
            }
            self.pos = j;
            let text = self.text_of(start, j);
            return self.mk_tok(K::Ident, &text, start, sol, lead, first);
        }
        if c0.is_ascii_digit() || (c0 == b'.' && c1.is_ascii_digit()) {
            let mut j = start + 1;
            loop {
                let ch = self.chars[j].c;
                if (ch == b'+' || ch == b'-') && matches!(self.chars[j - 1].c, b'e' | b'E' | b'p' | b'P') {
                    j += 1;
                } else if ch.is_ascii_alphanumeric() || ch == b'_' || ch == b'.' || ch == b'$' || ch >= 0x80 {
                    j += 1;
                } else {
                    break;
                }
            }
            self.pos = j;
            let text = self.text_of(start, j);
            return self.mk_tok(K::Num, &text, start, sol, lead, first);
        }
        // punctuators
        const P3: &[&str] = &["%:%:", "...", "<<=", ">>="];
        const P2: &[&str] = &["->", "++", "--", "<<", ">>", "<=", ">=", "==", "!=", "&&", "||", "*=", "/=", "%=", "+=", "-=", "&=", "^=", "|=", "##", "<:", ":>", "<%", "%>", "%:"];
        let rest: Vec<u8> = (0..4).map(|k| self.peekc(k)).collect();
        for p in P3 {
            if rest.starts_with(p.as_bytes()) {
                self.pos = start + p.len();
                let text = p.to_string();
                return self.mk_tok(K::Punct, &text, start, sol, lead, first);
            }
        }
        for p in P2 {
            if rest.starts_with(p.as_bytes()) {
                self.pos = start + 2;
                let text = p.to_string();
                return self.mk_tok(K::Punct, &text, start, sol, lead, first);
            }
        }
        self.pos = start + 1;
        let ch = c0 as char;
        if "[](){}.&*+-~!/%<>^|?:;=,#".contains(ch) {
            return self.mk_tok(K::Punct, &ch.to_string(), start, sol, lead, first);
        }
        self.mk_tok(K::Other, &ch.to_string(), start, sol, lead, first)
    }

    fn text_of(&self, a: usize, b: usize) -> String {
        let v: Vec<u8> = self.chars[a..b].iter().map(|c| c.c).collect();
        String::from_utf8_lossy(&v).into_owned()
    }

    fn mk_tok(&self, k: K, text: &str, start: usize, sol: bool, lead: bool, _first: bool) -> Tok {
        let lc = self.chars[start];
        Tok { k, text: Rc::from(text), file: self.file, line: lc.line, col: lc.col, sol, lead, noexp: false }
    }

    /// Read a header name `<...>` starting right after a '<' token.
    pub fn read_angled(&mut self) -> Option<String> {
        let mut j = self.pos;
        let mut s = String::from("<");
        while j < self.chars.len() - 1 && self.chars[j].c != b'\n' {
            let c = self.chars[j].c;
            s.push(c as char);
            j += 1;
            if c == b'>' {
                self.pos = j;
                return Some(s);
            }
        }
        None
    }

    /// Read the raw rest of the current line (used by #error, #warning, #pragma).
    pub fn rest_of_line(&mut self) -> String {
        let mut s = String::new();
        while self.pos < self.chars.len() - 1 && self.chars[self.pos].c != b'\n' {
            s.push(self.chars[self.pos].c as char);
            self.pos += 1;
        }
        s
    }
}
