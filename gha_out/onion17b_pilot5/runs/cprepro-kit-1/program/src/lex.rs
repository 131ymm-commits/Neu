// Lexer: cleans a file (line splices, trigraphs, CRLF) keeping physical positions, then tokenizes.
use std::rc::Rc;

pub const PREV_WHITE: u8 = 1;
pub const BOL: u8 = 2;
pub const NO_EXPAND: u8 = 4;
pub const PASTE_LEFT: u8 = 8;
pub const STRINGIFY: u8 = 16;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum K { Name, Num, Char, Str, Other, Punct, Pad, Eof, Arg, Comment }

#[derive(Clone, Debug)]
pub struct Tok {
    pub k: K,
    pub s: Rc<str>,
    pub f: u8,
    pub line: u32,
    pub col: u32,
    pub file: u32,
    /// for Pad: flags of the source token (None = NULL source)
    pub src: Option<u8>,
    /// for Arg: parameter index
    pub arg: usize,
    /// for Eof: this is the end-of-argument marker (pfile->eof)
    pub eofarg: bool,
}

impl Tok {
    pub fn new(k: K, s: &str) -> Tok {
        Tok { k, s: Rc::from(s), f: 0, line: 0, col: 0, file: 0, src: None, arg: 0, eofarg: false }
    }
    pub fn pad(src: Option<u8>) -> Tok {
        let mut t = Tok::new(K::Pad, "");
        t.src = src;
        t
    }
    pub fn is(&self, p: &str) -> bool {
        self.k == K::Punct && canon(&self.s) == p
    }
    pub fn white(&self) -> bool { self.f & PREV_WHITE != 0 }
}

/// canonical spelling of a punctuator (digraphs mapped)
pub fn canon(s: &str) -> &str {
    match s {
        "<:" => "[",
        ":>" => "]",
        "<%" => "{",
        "%>" => "}",
        "%:" => "#",
        "%:%:" => "##",
        _ => s,
    }
}

pub struct Src {
    pub text: Vec<u8>,
    /// physical (line, col) of each logical byte; one extra entry for the end
    pub pos: Vec<(u32, u32)>,
    /// warnings found while cleaning: (logical index, message, is_trigraph)
    pub warn: Vec<(usize, String)>,
}

fn trigraph(c: u8) -> Option<u8> {
    Some(match c {
        b'=' => b'#',
        b'(' => b'[',
        b'/' => b'\\',
        b')' => b']',
        b'\'' => b'^',
        b'<' => b'{',
        b'!' => b'|',
        b'>' => b'}',
        b'-' => b'~',
        _ => return None,
    })
}

impl Src {
    pub fn clean(raw: &[u8], trigraphs: bool) -> Src {
        let mut text = Vec::with_capacity(raw.len() + 1);
        let mut pos = Vec::with_capacity(raw.len() + 2);
        let mut warn = Vec::new();
        let n = raw.len();
        let (mut i, mut line, mut ls) = (0usize, 1u32, 0usize);
        while i < n {
            let c = raw[i];
            let col = (i - ls + 1) as u32;
            if c == b'\r' && i + 1 < n && raw[i + 1] == b'\n' {
                i += 1;
                continue;
            }
            if c == b'?' && i + 2 < n && raw[i + 1] == b'?' {
                if let Some(m) = trigraph(raw[i + 2]) {
                    if trigraphs {
                        text.push(m);
                        pos.push((line, col));
                    } else {
                        warn.push((text.len(), format!("trigraph ??{} ignored, use -trigraphs to enable [-Wtrigraphs]", raw[i + 2] as char)));
                        text.push(b'?');
                        pos.push((line, col));
                        text.push(b'?');
                        pos.push((line, col + 1));
                        text.push(raw[i + 2]);
                        pos.push((line, col + 2));
                    }
                    i += 3;
                    continue;
                }
            }
            if c == b'\\' {
                let mut j = i + 1;
                while j < n && (raw[j] == b' ' || raw[j] == b'\t') {
                    j += 1;
                }
                let nl = if j < n && raw[j] == b'\n' { Some(j) } else if j + 1 < n && raw[j] == b'\r' && raw[j + 1] == b'\n' { Some(j + 1) } else { None };
                if let Some(nl) = nl {
                    if j > i + 1 {
                        warn.push((text.len(), "backslash and newline separated by space".to_string()));
                    }
                    if nl + 1 == n {
                        warn.push((text.len(), "backslash-newline at end of file".to_string()));
                    }
                    i = nl + 1;
                    line += 1;
                    ls = i;
                    continue;
                }
            }
            text.push(c);
            pos.push((line, col));
            if c == b'\n' {
                line += 1;
                ls = i + 1;
            }
            i += 1;
        }
        if text.last() != Some(&b'\n') {
            text.push(b'\n');
            pos.push((line, (n - ls + 1) as u32));
        }
        let end = *pos.last().unwrap();
        pos.push(end);
        Src { text, pos, warn }
    }
}

pub struct Buf {
    pub src: Src,
    pub p: usize,
    pub at_bol: bool,
    pub file: u32,
    /// C89 mode: no // comments
    pub cpp_comments: bool,
    pub keep_comments: bool,
}

const PUNCT: &[&str] = &[
    "%:%:", "...", "<<=", ">>=", "->", "++", "--", "<<", ">>", "<=", ">=", "==", "!=", "&&", "||", "*=", "/=", "%=", "+=", "-=", "&=", "^=", "|=", "##", "<:", ":>", "<%", "%>", "%:",
    "[", "]", "(", ")", "{", "}", ".", "&", "*", "+", "-", "~", "!", "/", "%", "<", ">", "^", "|", "?", ":", ";", "=", ",", "#",
];

pub fn is_ident_start(c: u8) -> bool {
    c.is_ascii_alphabetic() || c == b'_' || c == b'$' || c >= 0x80
}
pub fn is_ident_char(c: u8) -> bool {
    is_ident_start(c) || c.is_ascii_digit()
}

impl Buf {
    pub fn new(src: Src, file: u32, cpp_comments: bool, keep_comments: bool) -> Buf {
        Buf { src, p: 0, at_bol: true, file, cpp_comments, keep_comments }
    }
    pub fn at_end(&self) -> bool {
        self.p >= self.src.text.len() - 1
    }
    fn ch(&self, i: usize) -> u8 {
        *self.src.text.get(i).unwrap_or(&0)
    }
    /// physical position of logical index
    pub fn loc(&self, i: usize) -> (u32, u32) {
        self.src.pos[i.min(self.src.pos.len() - 1)]
    }

    /// Next token. `in_dir`: newline yields Eof (not consumed). Returns (token, unterminated-literal flag).
    /// Comments are skipped (or returned as Comment tokens when keep_comments).
    pub fn lex(&mut self, in_dir: bool) -> Tok {
        let mut white = false;
        loop {
            let c = self.ch(self.p);
            if self.p >= self.src.text.len() {
                let mut t = Tok::new(K::Eof, "");
                t.f = BOL;
                return t;
            }
            match c {
                b' ' | b'\t' | 0x0b | 0x0c | b'\r' => {
                    self.p += 1;
                    white = true;
                    continue;
                }
                b'\n' => {
                    if in_dir {
                        let (l, col) = self.loc(self.p);
                        let mut t = Tok::new(K::Eof, "");
                        t.line = l;
                        t.col = col;
                        return t;
                    }
                    self.p += 1;
                    self.at_bol = true;
                    white = true;
                    continue;
                }
                b'/' if self.ch(self.p + 1) == b'*' => {
                    let start = self.p;
                    let mut j = self.p + 2;
                    loop {
                        if j + 1 >= self.src.text.len() {
                            j = self.src.text.len() - 1;
                            break;
                        }
                        if self.ch(j) == b'*' && self.ch(j + 1) == b'/' {
                            j += 2;
                            break;
                        }
                        j += 1;
                    }
                    let unterminated = !(j >= 2 && self.ch(j - 2) == b'*' && self.ch(j - 1) == b'/' && j > start + 2 || (j > start + 3 && self.ch(j - 1) == b'/' && self.ch(j - 2) == b'*'));
                    let body = String::from_utf8_lossy(&self.src.text[start..j]).to_string();
                    let (l, col) = self.loc(start);
                    self.p = j;
                    white = true;
                    if unterminated {
                        let mut t = Tok::new(K::Eof, "unterminated");
                        t.line = l;
                        t.col = col;
                        t.k = K::Comment;
                        return t;
                    }
                    if self.keep_comments {
                        let mut t = Tok::new(K::Comment, &body);
                        t.f = if white { PREV_WHITE } else { 0 };
                        t.line = l;
                        t.col = col;
                        t.file = self.file;
                        return t;
                    }
                    continue;
                }
                b'/' if self.ch(self.p + 1) == b'/' && self.cpp_comments => {
                    let start = self.p;
                    while self.p < self.src.text.len() && self.ch(self.p) != b'\n' {
                        self.p += 1;
                    }
                    white = true;
                    if self.keep_comments {
                        let body = String::from_utf8_lossy(&self.src.text[start..self.p]).trim_end().to_string();
                        let (l, col) = self.loc(start);
                        let mut t = Tok::new(K::Comment, &body);
                        t.line = l;
                        t.col = col;
                        t.file = self.file;
                        return t;
                    }
                    continue;
                }
                _ => break,
            }
        }
        let start = self.p;
        let (line, col) = self.loc(start);
        let c = self.ch(start);
        let (k, end, mut unterminated) = if is_ident_start(c) {
            let mut j = start;
            while is_ident_char(self.ch(j)) {
                j += 1;
            }
            let word = &self.src.text[start..j];
            if matches!(word, b"L" | b"u" | b"U" | b"u8") && (self.ch(j) == b'"' || self.ch(j) == b'\'') {
                let q = self.ch(j);
                let (e, u) = self.scan_quoted(j, q);
                (if q == b'"' { K::Str } else { K::Char }, e, u)
            } else {
                (K::Name, j, false)
            }
        } else if c.is_ascii_digit() || (c == b'.' && self.ch(start + 1).is_ascii_digit()) {
            let mut j = start + 1;
            loop {
                let d = self.ch(j);
                if (d == b'+' || d == b'-') && matches!(self.ch(j - 1), b'e' | b'E' | b'p' | b'P') {
                    j += 1;
                } else if is_ident_char(d) || d == b'.' {
                    j += 1;
                } else {
                    break;
                }
            }
            (K::Num, j, false)
        } else if c == b'"' || c == b'\'' {
            let (e, u) = self.scan_quoted(start, c);
            (if c == b'"' { K::Str } else { K::Char }, e, u)
        } else {
            let mut found = None;
            for p in PUNCT {
                if self.src.text[start..].starts_with(p.as_bytes()) {
                    found = Some(p.len());
                    break;
                }
            }
            match found {
                Some(n) => (K::Punct, start + n, false),
                None => (K::Other, start + 1, false),
            }
        };
        let mut end = end;
        if k == K::Other && unterminated {
            unterminated = false;
        }
        if unterminated {
            // the rest of the line is the token
            while end < self.src.text.len() && self.ch(end) != b'\n' {
                end += 1;
            }
        }
        let s = String::from_utf8_lossy(&self.src.text[start..end]).to_string();
        let k = if unterminated { K::Other } else { k };
        self.p = end;
        let mut f = 0;
        if white {
            f |= PREV_WHITE;
        }
        if self.at_bol {
            f |= BOL;
            self.at_bol = false;
        }
        let mut t = Tok::new(k, &s);
        t.f = f;
        t.line = line;
        t.col = col;
        t.file = self.file;
        if unterminated {
            t.arg = 1; // marks an unterminated literal
        }
        t
    }

    /// scan a quoted literal starting at `q` (the quote at index `q`); returns (end, unterminated)
    fn scan_quoted(&self, q: usize, quote: u8) -> (usize, bool) {
        let mut j = q + 1;
        loop {
            let c = self.ch(j);
            if j >= self.src.text.len() || c == b'\n' {
                return (j, true);
            }
            if c == b'\\' && self.ch(j + 1) != b'\n' {
                j += 2;
                continue;
            }
            j += 1;
            if c == quote {
                return (j, false);
            }
        }
    }

    /// header name after #include (spaces skipped); None if the next token is not <...> or "..."
    pub fn header_name(&mut self) -> Option<(bool, String)> {
        let mut j = self.p;
        while matches!(self.ch(j), b' ' | b'\t') {
            j += 1;
        }
        let c = self.ch(j);
        let close = match c {
            b'<' => b'>',
            b'"' => b'"',
            _ => return None,
        };
        let mut k = j + 1;
        while k < self.src.text.len() && self.ch(k) != close && self.ch(k) != b'\n' {
            k += 1;
        }
        if self.ch(k) != close {
            return None;
        }
        let name = String::from_utf8_lossy(&self.src.text[j + 1..k]).to_string();
        self.p = k + 1;
        Some((c == b'<', name))
    }
}
