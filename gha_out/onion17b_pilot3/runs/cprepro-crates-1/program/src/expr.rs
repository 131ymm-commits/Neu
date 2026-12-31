use crate::diag::Loc;
use crate::lexer::{K, Tok};
use crate::pp::Pp;

#[derive(Clone, Copy, Debug)]
struct V {
    v: i64,
    u: bool,
}

struct P<'a> {
    t: &'a [Tok],
    i: usize,
    err: Option<(Loc, String)>,
    eof_loc: Loc,
    comma_seen: Option<Loc>,
}

impl<'a> P<'a> {
    fn peek(&self) -> Option<&'a Tok> {
        self.t.get(self.i)
    }
    fn fail(&mut self, loc: Loc, msg: String) {
        if self.err.is_none() {
            self.err = Some((loc, msg));
        }
    }
    fn prec(op: &str) -> Option<u8> {
        Some(match op {
            "," => 1,
            "?" => 2,
            "||" => 3,
            "&&" => 4,
            "|" => 5,
            "^" => 6,
            "&" => 7,
            "==" | "!=" => 8,
            "<" | ">" | "<=" | ">=" => 9,
            "<<" | ">>" => 10,
            "+" | "-" => 11,
            "*" | "/" | "%" => 12,
            _ => return None,
        })
    }
    fn binop_tok(&self) -> Option<&'a Tok> {
        let t = self.peek()?;
        if t.k == K::Punct && Self::prec(&t.text).is_some() {
            Some(t)
        } else {
            None
        }
    }

    fn primary(&mut self) -> V {
        let t = match self.peek() {
            Some(t) => t,
            None => {
                let l = self.eof_loc;
                self.fail(l, "expected value in expression".into());
                return V { v: 0, u: false };
            }
        };
        self.i += 1;
        match t.k {
            K::Num => match parse_int(&t.text) {
                Some(v) => v,
                None => {
                    if t.text.contains('.') || (!t.text.starts_with("0x") && t.text.contains(['e', 'E'])) {
                        self.fail(t.loc(), "floating constant in preprocessor expression".into());
                    } else {
                        self.fail(t.loc(), format!("invalid suffix on integer constant \"{}\"", t.text));
                    }
                    V { v: 0, u: false }
                }
            },
            K::Char => V { v: char_val(&t.text), u: false },
            K::Ident => {
                // remaining identifiers evaluate to 0
                V { v: 0, u: false }
            }
            K::Punct if &*t.text == "(" => {
                let v = self.comma();
                match self.peek() {
                    Some(c) if c.is(")") => {
                        self.i += 1;
                    }
                    Some(c) => {
                        let l = c.loc();
                        self.fail(l, format!("missing ')' in expression"));
                    }
                    None => {
                        let l = self.eof_loc;
                        self.fail(l, "missing ')' in expression".into());
                    }
                }
                v
            }
            K::Punct => match &*t.text {
                "+" => self.unary(),
                "-" => {
                    let v = self.unary();
                    V { v: v.v.wrapping_neg(), u: v.u }
                }
                "~" => {
                    let v = self.unary();
                    V { v: !v.v, u: v.u }
                }
                "!" => {
                    let v = self.unary();
                    V { v: (v.v == 0) as i64, u: false }
                }
                _ => {
                    let l = t.loc();
                    self.fail(l, format!("token \"{}\" is not valid in preprocessor expressions", t.text));
                    V { v: 0, u: false }
                }
            },
            _ => {
                let l = t.loc();
                self.fail(l, format!("token \"{}\" is not valid in preprocessor expressions", t.text));
                V { v: 0, u: false }
            }
        }
    }

    fn unary(&mut self) -> V {
        // unary operators bind tighter than any binary op
        self.primary()
    }

    fn expr(&mut self, min: u8) -> V {
        let mut lhs = self.unary();
        loop {
            let t = match self.binop_tok() {
                Some(t) => t,
                None => {
                    if let Some(t) = self.peek() {
                        if self.err.is_none() {
                            let l = t.loc();
                            let m = format!("missing binary operator before token \"{}\"", t.text);
                            self.fail(l, m);
                        }
                    }
                    break;
                }
            };
            let p = Self::prec(&t.text).unwrap();
            if p < min {
                break;
            }
            self.i += 1;
            let op = t.text.to_string();
            if op == "?" {
                let c = lhs.v != 0;
                let a = self.expr(1);
                match self.peek() {
                    Some(x) if x.is(":") => self.i += 1,
                    Some(x) => {
                        let l = x.loc();
                        self.fail(l, "'?' without following ':'".into());
                        return V { v: 0, u: false };
                    }
                    None => {
                        let l = self.eof_loc;
                        self.fail(l, "'?' without following ':'".into());
                        return V { v: 0, u: false };
                    }
                }
                let b = self.expr(3);
                let u = a.u || b.u;
                let v = if c { a.v } else { b.v };
                lhs = V { v, u };
                continue;
            }
            if op == "," {
                if self.comma_seen.is_none() {
                    self.comma_seen = Some(t.loc());
                }
                let r = self.expr(p + 1);
                lhs = r;
                continue;
            }
            let rhs = self.expr(p + 1);
            lhs = self.apply(&op, lhs, rhs, t.loc());
        }
        lhs
    }

    fn apply(&mut self, op: &str, a: V, b: V, loc: Loc) -> V {
        let u = a.u || b.u;
        let (x, y) = (a.v, b.v);
        let bo = |c: bool| V { v: c as i64, u: false };
        match op {
            "||" => bo(x != 0 || y != 0),
            "&&" => bo(x != 0 && y != 0),
            "|" => V { v: x | y, u },
            "^" => V { v: x ^ y, u },
            "&" => V { v: x & y, u },
            "==" => bo(x == y),
            "!=" => bo(x != y),
            "<" => bo(if u { (x as u64) < (y as u64) } else { x < y }),
            ">" => bo(if u { (x as u64) > (y as u64) } else { x > y }),
            "<=" => bo(if u { (x as u64) <= (y as u64) } else { x <= y }),
            ">=" => bo(if u { (x as u64) >= (y as u64) } else { x >= y }),
            "<<" => {
                let s = y as u32;
                let v = if (y as i64) < 0 || s >= 64 { 0 } else { x.wrapping_shl(s) };
                V { v, u: a.u }
            }
            ">>" => {
                let s = y as u32;
                let v = if a.u {
                    if s >= 64 { 0 } else { ((x as u64) >> s) as i64 }
                } else if s >= 64 {
                    if x < 0 { -1 } else { 0 }
                } else {
                    x >> s
                };
                V { v, u: a.u }
            }
            "+" => V { v: x.wrapping_add(y), u },
            "-" => V { v: x.wrapping_sub(y), u },
            "*" => V { v: x.wrapping_mul(y), u },
            "/" | "%" => {
                if y == 0 {
                    self.fail(loc, "division by zero in #if".into());
                    return V { v: 0, u };
                }
                let v = if u {
                    if op == "/" { ((x as u64) / (y as u64)) as i64 } else { ((x as u64) % (y as u64)) as i64 }
                } else if op == "/" {
                    x.wrapping_div(y)
                } else {
                    x.wrapping_rem(y)
                };
                V { v, u }
            }
            _ => V { v: 0, u: false },
        }
    }

    fn comma(&mut self) -> V {
        self.expr(1)
    }
}

fn char_val(text: &str) -> i64 {
    let body = text.trim_start_matches(|c| c == 'L' || c == 'u' || c == 'U');
    let inner = &body[1..body.len().saturating_sub(1).max(1)];
    let b = inner.as_bytes();
    if b.is_empty() {
        return 0;
    }
    if b[0] == b'\\' && b.len() > 1 {
        return match b[1] {
            b'n' => 10,
            b't' => 9,
            b'r' => 13,
            b'a' => 7,
            b'b' => 8,
            b'f' => 12,
            b'v' => 11,
            b'0'..=b'7' => i64::from_str_radix(&inner[1..], 8).unwrap_or(0) as i8 as i64,
            b'x' => i64::from_str_radix(&inner[2..], 16).unwrap_or(0) as i8 as i64,
            c => c as i64,
        };
    }
    b[0] as i8 as i64
}

pub fn parse_int(s: &str) -> Option<V> {
    let lower = s.to_ascii_lowercase();
    let mut digits = lower.as_str();
    let mut u = false;
    let mut suffix_ok = true;
    // strip suffix
    let mut n_u = 0;
    let mut n_l = 0;
    while let Some(c) = digits.chars().last() {
        match c {
            'u' => { n_u += 1; digits = &digits[..digits.len() - 1]; }
            'l' => { n_l += 1; digits = &digits[..digits.len() - 1]; }
            _ => break,
        }
    }
    if n_u > 1 || n_l > 2 {
        suffix_ok = false;
    }
    if n_u == 1 { u = true; }
    if !suffix_ok {
        return None;
    }
    let (radix, body) = if let Some(r) = digits.strip_prefix("0x") {
        (16, r)
    } else if let Some(r) = digits.strip_prefix("0b") {
        (2, r)
    } else if digits.len() > 1 && digits.starts_with('0') {
        (8, &digits[1..])
    } else {
        (10, digits)
    };
    if body.is_empty() && radix != 8 {
        return None;
    }
    let val = u128::from_str_radix(body, radix).ok()?;
    if val > u64::MAX as u128 {
        return None;
    }
    let v = val as u64;
    // unsigned if suffix or too large for i64
    if v > i64::MAX as u64 {
        u = true;
    }
    Some(V { v: v as i64, u })
}

impl Pp {
    /// Read one token for #if: handles `defined` and __has_include before expansion.
    fn if_tok(&mut self, out: &mut Vec<Tok>) -> Option<Tok> {
        let t = self.get_tok();
        if t.k == K::Eof {
            return None;
        }
        if t.is_ident("defined") {
            let (mut n, _) = self.raw_next();
            let paren = n.is("(");
            if paren {
                n = self.raw_next().0;
            }
            let ok = n.k == K::Ident;
            if !ok {
                self.d.error(Some(n.loc()), "operator 'defined' requires an identifier");
            } else if paren {
                let (c, _) = self.raw_next();
                if !c.is(")") {
                    self.d.error(Some(c.loc()), "missing ')' after \"defined\"");
                }
            }
            let v = if self.is_defined(&n.text) { "1" } else { "0" };
            let mut r = Tok::mk(K::Num, v);
            r.file = t.file;
            r.line = t.line;
            r.col = t.col;
            r.lead = t.lead;
            out.push(r.clone());
            return Some(r);
        }
        if t.is_ident("__has_include") || t.is_ident("__has_include_next") {
            let (p, _) = self.raw_next();
            let mut r = Tok::mk(K::Num, "0");
            r.file = t.file;
            r.line = t.line;
            r.col = t.col;
            if !p.is("(") {
                self.d.error(Some(p.loc()), &format!("missing '(' after \"{}\"", t.text));
            } else {
                let (h, hfl) = self.raw_next();
                let name: Option<(String, bool)> = if h.k == K::Str && h.text.starts_with('"') {
                    Some((h.text[1..h.text.len() - 1].to_string(), false))
                } else if h.is("<") && hfl {
                    self.srcs.last_mut().unwrap().lex.read_angled().map(|s| (s[1..s.len() - 1].to_string(), true))
                } else {
                    None
                };
                let (c, _) = self.raw_next();
                if let Some((nm, angled)) = name {
                    if c.is(")") {
                        let found = self.header_exists(&nm, angled);
                        r.text = std::rc::Rc::from(if found { "1" } else { "0" });
                    } else {
                        self.d.error(Some(c.loc()), "missing ')' after \"__has_include\" operand");
                    }
                } else {
                    self.d.error(Some(h.loc()), "operator \"__has_include\" requires a header-name");
                }
            }
            out.push(r.clone());
            return Some(r);
        }
        out.push(t.clone());
        Some(t)
    }

    pub fn header_exists(&self, name: &str, angled: bool) -> bool {
        let cur_dir = self.srcs.last().map(|s| s.dir.clone()).unwrap_or_default();
        if !angled {
            if std::fs::metadata(crate::directive::join(&cur_dir, name)).is_ok() {
                return true;
            }
        }
        for (d, _) in &self.incdirs {
            if std::fs::metadata(crate::directive::join(d, name)).is_ok() {
                return true;
            }
        }
        false
    }

    /// Evaluate the rest of the directive line as a #if expression.
    pub fn eval_if(&mut self, name: &Tok) -> bool {
        let mut toks: Vec<Tok> = Vec::new();
        let mut all = Vec::new();
        loop {
            match self.if_tok(&mut all) {
                Some(_) => {}
                None => break,
            }
        }
        toks.extend(all);
        if toks.is_empty() {
            let msg = format!("#{} with no expression", name.text);
            self.d.error(Some(name.loc()), &msg);
            return false;
        }
        let eof_loc = Loc { file: name.file, line: name.line, col: name.col };
        let mut p = P { t: &toks, i: 0, err: None, eof_loc, comma_seen: None };
        let v = p.expr(0);
        if p.err.is_none() && p.i < toks.len() {
            let t = &toks[p.i];
            let m = format!("missing binary operator before token \"{}\"", t.text);
            p.fail(t.loc(), m);
        }
        if let Some((l, m)) = p.err.take() {
            self.d.error(Some(l), &m);
            return false;
        }
        if let Some(l) = p.comma_seen {
            self.d.pedantic("comma", Some(l), "comma operator in operand of #if");
        }
        v.v != 0
    }
}
