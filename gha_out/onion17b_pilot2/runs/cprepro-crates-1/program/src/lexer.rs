use crate::tok::*;

#[derive(Clone, Copy)]
pub struct LexOpts {
    pub trig: bool,
    pub cxx_comments: bool,
    pub digraphs: bool,
}

pub enum Lexed {
    Tok(Tok),
    Newline,
    Eof,
    /// unterminated block comment (start offset)
    BadComment,
}

pub struct Buffer {
    pub raw: Vec<u8>,
    pub line_starts: Vec<usize>,
    pub pos: usize,
    pub file: u32,
    pub sysp: u8,
    pub dir: String,
    pub path: String,
    pub line_delta: i64,
    pub ifs: Vec<crate::pp::IfFrame>,
    pub mi: Option<String>,
    pub from_line: u32,
}

impl Buffer {
    pub fn new(raw: Vec<u8>, file: u32, path: String, dir: String, sysp: u8) -> Buffer {
        let mut line_starts = vec![0usize];
        for (i, &c) in raw.iter().enumerate() {
            if c == b'\n' {
                line_starts.push(i + 1);
            }
        }
        Buffer { raw, line_starts, pos: 0, file, sysp, dir, path, line_delta: 0, ifs: vec![], mi: None, from_line: 0 }
    }

    /// physical (line, col) of raw offset
    pub fn loc(&self, off: usize) -> (u32, u32) {
        let idx = match self.line_starts.binary_search(&off) {
            Ok(i) => i,
            Err(i) => i - 1,
        };
        (idx as u32 + 1, (off - self.line_starts[idx]) as u32 + 1)
    }

    /// Skip line splices (and CR before LF) at raw offset i.
    pub fn norm(&self, mut i: usize) -> usize {
        let n = self.raw.len();
        loop {
            if i < n && self.raw[i] == b'\\' {
                let mut j = i + 1;
                while j < n && (self.raw[j] == b' ' || self.raw[j] == b'\t') {
                    j += 1;
                }
                if j < n && self.raw[j] == b'\n' {
                    i = j + 1;
                    continue;
                }
                if j + 1 < n && self.raw[j] == b'\r' && self.raw[j + 1] == b'\n' {
                    i = j + 2;
                    continue;
                }
            }
            if i + 1 < n && self.raw[i] == b'\r' && self.raw[i + 1] == b'\n' {
                i += 1;
                continue;
            }
            return i;
        }
    }

    /// Logical char at raw offset i (already normalized): returns (char, next raw offset)
    pub fn get(&self, i: usize, trig: bool) -> (u8, usize) {
        let n = self.raw.len();
        if i >= n {
            return (0, n);
        }
        if trig && self.raw[i] == b'?' && i + 2 < n && self.raw[i + 1] == b'?' {
            let c = match self.raw[i + 2] {
                b'=' => b'#',
                b'/' => b'\\',
                b'\'' => b'^',
                b'(' => b'[',
                b')' => b']',
                b'!' => b'|',
                b'<' => b'{',
                b'>' => b'}',
                b'-' => b'~',
                _ => 0,
            };
            if c != 0 {
                return (c, i + 3);
            }
        }
        (self.raw[i], i + 1)
    }

    /// peek logical char at raw position i (normalized); returns char and normalized position
    fn at(&self, i: usize, o: &LexOpts) -> (u8, usize) {
        let p = self.norm(i);
        let (c, _) = self.get(p, o.trig);
        (c, p)
    }

    fn advance(&self, p: usize, o: &LexOpts) -> usize {
        let (_, nx) = self.get(p, o.trig);
        self.norm(nx)
    }

    pub fn lex(&mut self, o: &LexOpts, header_ok: bool) -> Lexed {
        let mut white = false;
        let n = self.raw.len();
        loop {
            let (c, p) = self.at(self.pos, o);
            if p >= n {
                self.pos = n;
                return Lexed::Eof;
            }
            match c {
                b' ' | b'\t' | 0x0c | 0x0b | b'\r' => {
                    white = true;
                    self.pos = self.advance(p, o);
                }
                b'\n' => {
                    self.pos = self.advance(p, o);
                    return Lexed::Newline;
                }
                b'/' => {
                    let q = self.advance(p, o);
                    let (c2, q2) = self.at(q, o);
                    if q2 < n && c2 == b'*' {
                        let mut r = self.advance(q2, o);
                        loop {
                            let (ch, rp) = self.at(r, o);
                            if rp >= n {
                                self.pos = n;
                                return Lexed::BadComment;
                            }
                            if ch == b'*' {
                                let s = self.advance(rp, o);
                                let (c3, s2) = self.at(s, o);
                                if s2 < n && c3 == b'/' {
                                    self.pos = self.advance(s2, o);
                                    break;
                                }
                                r = s;
                            } else {
                                r = self.advance(rp, o);
                            }
                        }
                        white = true;
                    } else if q2 < n && c2 == b'/' && o.cxx_comments {
                        let mut r = q2;
                        loop {
                            let (ch, rp) = self.at(r, o);
                            if rp >= n || ch == b'\n' {
                                self.pos = rp;
                                break;
                            }
                            r = self.advance(rp, o);
                        }
                        white = true;
                    } else {
                        break;
                    }
                }
                _ => break,
            }
        }
        // a token starts here
        let (start_c, start) = self.at(self.pos, o);
        let (line, col) = self.loc(start);
        let mut flags = if white { PREV_WHITE } else { 0 };
        let (kind, text_end, extra) = self.scan_token(start, start_c, o, header_ok);
        let mut text = Vec::new();
        {
            // collect logical chars between start and end
            let mut q = start;
            while q < text_end {
                let (ch, qp) = self.at(q, o);
                if qp >= text_end && ch == 0 {
                    break;
                }
                text.push(ch);
                let nq = self.advance(qp, o);
                if nq <= q {
                    break;
                }
                q = nq;
            }
        }
        if let Some(f) = extra {
            flags |= f;
        }
        let mut t = Tok::new(kind, &text);
        t.flags = flags;
        t.line = line;
        t.col = col;
        t.file = self.file;
        if kind == K::Punct && text.len() > 1 && (text[0] == b'<' && text[1] == b':' || text[0] == b':' && text[1] == b'>' || text[0] == b'<' && text[1] == b'%' || text[0] == b'%' && (text[1] == b'>' || text[1] == b':')) && o.digraphs {
            t.flags |= DIGRAPH;
        } else if kind == K::Punct && text.len() == 2 && text == b"%:" && o.digraphs {
            t.flags |= DIGRAPH;
        }
        if kind == K::Punct && text == b"%:%:" && o.digraphs {
            t.flags |= DIGRAPH;
        }
        self.pos = text_end;
        Lexed::Tok(t)
    }

    /// returns (kind, end raw offset, extra flags)
    fn scan_token(&self, start: usize, c: u8, o: &LexOpts, header_ok: bool) -> (K, usize, Option<u16>) {
        let n = self.raw.len();
        let peek = |k: usize| -> (u8, usize) {
            // logical char after position k (k normalized)
            self.at(k, o)
        };
        if header_ok && c == b'<' {
            let mut r = self.advance(start, o);
            loop {
                let (ch, rp) = self.at(r, o);
                if rp >= n || ch == b'\n' {
                    break;
                }
                if ch == b'>' {
                    return (K::Header, self.advance(rp, o), None);
                }
                r = self.advance(rp, o);
            }
        }
        if c.is_ascii_alphabetic() || c == b'_' || c == b'$' || c >= 0x80 || c == b'\\' {
            // string prefixes
            let mut q = start;
            let mut ident_len_prefix = 0;
            loop {
                let (ch, qp) = peek(q);
                if qp >= n {
                    break;
                }
                if ch == b'\\' {
                    // UCN in identifier
                    let s = self.advance(qp, o);
                    let (u, up) = peek(s);
                    if (u == b'u' || u == b'U') && up < n {
                        let want = if u == b'u' { 4 } else { 8 };
                        let mut k = self.advance(up, o);
                        let mut cnt = 0;
                        while cnt < want {
                            let (h, hp) = peek(k);
                            if hp < n && h.is_ascii_hexdigit() {
                                k = self.advance(hp, o);
                                cnt += 1;
                            } else {
                                break;
                            }
                        }
                        if cnt == want {
                            q = k;
                            ident_len_prefix += 1;
                            continue;
                        }
                    }
                    break;
                }
                if ch.is_ascii_alphanumeric() || ch == b'_' || ch == b'$' || ch >= 0x80 {
                    q = self.advance(qp, o);
                    ident_len_prefix += 1;
                    // check string/char prefix
                    let _ = ident_len_prefix;
                    continue;
                }
                break;
            }
            // Check for prefix before quote
            let (qc, qp) = peek(q);
            let word_end = q;
            let word = &self.raw[start..0.max(start)];
            let _ = word;
            if qp < n && (qc == b'"' || qc == b'\'') {
                // determine the prefix text
                let mut pre = Vec::new();
                let mut r = start;
                while r < word_end {
                    let (ch, rp) = peek(r);
                    pre.push(ch);
                    r = self.advance(rp, o);
                }
                let ok = match &pre[..] {
                    b"L" | b"U" | b"u" => true,
                    b"u8" => qc == b'"',
                    _ => false,
                };
                if ok {
                    return self.scan_quoted(start, word_end, o);
                }
            }
            if word_end == start {
                // lone backslash (not UCN)
                let r = self.advance(start, o);
                return (K::Other, r, None);
            }
            return (K::Name, word_end, None);
        }
        if c.is_ascii_digit() || (c == b'.' && {
            let (d, _) = peek(self.advance(start, o));
            d.is_ascii_digit()
        }) {
            let mut q = self.advance(start, o);
            loop {
                let (ch, qp) = peek(q);
                if qp >= n {
                    break;
                }
                if (ch == b'+' || ch == b'-') && matches!(self.prev_char(q, o), Some(b'e' | b'E' | b'p' | b'P')) {
                    q = self.advance(qp, o);
                    continue;
                }
                if ch.is_ascii_alphanumeric() || ch == b'_' || ch == b'.' || ch == b'$' || ch >= 0x80 {
                    q = self.advance(qp, o);
                    continue;
                }
                if ch == b'\\' {
                    let s = self.advance(qp, o);
                    let (u, _) = peek(s);
                    if u == b'u' || u == b'U' {
                        q = self.advance(s, o);
                        continue;
                    }
                }
                break;
            }
            return (K::Number, q, None);
        }
        if c == b'"' || c == b'\'' {
            return self.scan_quoted(start, start, o);
        }
        // punctuators
        const P3: [&[u8]; 3] = [b"%:%", b"...", b"<<="];
        const P3b: [&[u8]; 2] = [b">>=", b"%:%:"];
        let mut s = Vec::new();
        let mut r = start;
        let mut chars = Vec::new();
        for _ in 0..4 {
            let (ch, rp) = peek(r);
            if rp >= n {
                break;
            }
            chars.push(ch);
            r = self.advance(rp, o);
        }
        let _ = (&mut s, P3, P3b);
        let cands: [&[u8]; 0] = [];
        let _ = cands;
        const PUNCT: [&str; 52] = [
            "%:%:", "...", "<<=", ">>=", "->", "++", "--", "<<", ">>", "<=", ">=", "==", "!=", "&&", "||", "*=", "/=", "%=", "+=", "-=", "&=", "^=", "|=", "##", "<:", ":>", "<%", "%>", "%:",
            "[", "]", "(", ")", "{", "}", ".", "&", "*", "+", "-", "~", "!", "/", "%", "<", ">", "^", "|", "?", ":", ";", "=", ",", "#",
        ];
        for p in PUNCT.iter() {
            let pb = p.as_bytes();
            if chars.len() >= pb.len() && &chars[..pb.len()] == pb {
                if (pb.len() == 2 && (pb == b"<:" || pb == b":>" || pb == b"<%" || pb == b"%>" || pb == b"%:")) || (pb.len() == 4 && pb == b"%:%:") {
                    // digraphs: only when enabled; otherwise fall through to single char
                    if !o.digraphs {
                        continue;
                    }
                }
                if pb.len() == 1 && false {
                    continue;
                }
                // find raw end after pb.len() logical chars
                let mut q = start;
                for _ in 0..pb.len() {
                    let (_, qp) = peek(q);
                    q = self.advance(qp, o);
                }
                let _ = q;
                return (K::Punct, q, None);
            }
        }
        // single other char
        let r = self.advance(start, o);
        (K::Other, r, None)
    }

    fn prev_char(&self, q: usize, o: &LexOpts) -> Option<u8> {
        // find previous logical char by scanning from token start is costly; approximate using raw
        if q == 0 {
            return None;
        }
        let mut k = q - 1;
        while k > 0 && (self.raw[k] == b'\n' || self.raw[k] == b'\r') {
            k -= 1;
        }
        let _ = o;
        Some(self.raw[k])
    }

    fn scan_quoted(&self, start: usize, quote_at: usize, o: &LexOpts) -> (K, usize, Option<u16>) {
        let n = self.raw.len();
        let _ = start;
        let (q, qp) = self.at(quote_at, o);
        let mut r = self.advance(qp, o);
        let _ = q;
        loop {
            let (ch, rp) = self.at(r, o);
            if rp >= n || ch == b'\n' {
                // unterminated: other token up to end of line
                return (K::Other, r.max(self.advance(qp, o)).min(rp), None);
            }
            if ch == q {
                let e = self.advance(rp, o);
                return (if q == b'"' { K::Str } else { K::Char }, e, None);
            }
            if ch == b'\\' {
                let s = self.advance(rp, o);
                let (_, sp) = self.at(s, o);
                if sp < n && self.raw[sp] != b'\n' {
                    r = self.advance(sp, o);
                    continue;
                }
            }
            r = self.advance(rp, o);
        }
    }
}
