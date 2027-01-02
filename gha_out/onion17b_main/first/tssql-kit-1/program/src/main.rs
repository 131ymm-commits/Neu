mod posix_re;
use std::cmp::Ordering;
use std::collections::HashMap;
use std::io::{Read, Write};

const USAGE: &str = "tssql (0.6.0)
Usage: tssql [-help  ...] [-external-sort] [-table table_name CSV_file_name]
Functions (can be used with -help option): *, +, -, /, <, <=, <>, =, =~, >, >=, ABS, AND, AS_INT, AS_REAL, AVG, FIRST, IF_THEN_ELSE, IS_NUMERIC, LAST, LEN, LOWER, MAX, MIN, NOT, OR, SUBSTRING, SUM, TRIM, UPPER, ||
";

// ---------- values ----------
#[derive(Clone, Debug)]
enum V {
    S(String),
    I(i128),
    F(f64),
    B(bool),
}

fn show_f(x: f64) -> String {
    if x.is_nan() {
        return "NaN".into();
    }
    if x.is_infinite() {
        return if x > 0.0 { "Infinity".into() } else { "-Infinity".into() };
    }
    if x == 0.0 {
        return if x.is_sign_negative() { "-0.0".into() } else { "0.0".into() };
    }
    let neg = x < 0.0;
    let s = format!("{:e}", x.abs());
    let (mant, exp) = s.split_once('e').unwrap();
    let e: i32 = exp.parse().unwrap();
    let ds: String = mant.chars().filter(|c| *c != '.').collect();
    let a = x.abs();
    let mut out = String::new();
    if neg {
        out.push('-');
    }
    if (0.1..1e7).contains(&a) {
        if e >= 0 {
            let k = (e + 1) as usize;
            let mut int_part: String = ds.chars().take(k).collect();
            while int_part.len() < k {
                int_part.push('0');
            }
            let frac: String = ds.chars().skip(k).collect();
            out.push_str(&int_part);
            out.push('.');
            out.push_str(if frac.is_empty() { "0" } else { &frac });
        } else {
            out.push_str("0.");
            for _ in 0..(-e - 1) {
                out.push('0');
            }
            out.push_str(&ds);
        }
    } else {
        out.push_str(&ds[..1]);
        out.push('.');
        let rest = &ds[1..];
        out.push_str(if rest.is_empty() { "0" } else { rest });
        out.push('e');
        out.push_str(&e.to_string());
    }
    out
}

fn parse_num(s: &str) -> Option<V> {
    let b = s.as_bytes();
    let mut i = 0;
    if i < b.len() && (b[i] == b'-' || b[i] == b'+') {
        i += 1;
    }
    let ds = i;
    while i < b.len() && b[i].is_ascii_digit() {
        i += 1;
    }
    if i == ds {
        return None;
    }
    let mut is_int = true;
    if i < b.len() && b[i] == b'.' {
        is_int = false;
        i += 1;
        let fs = i;
        while i < b.len() && b[i].is_ascii_digit() {
            i += 1;
        }
        if i == fs {
            return None;
        }
    }
    if i < b.len() && (b[i] == b'e' || b[i] == b'E') {
        is_int = false;
        i += 1;
        if i < b.len() && (b[i] == b'-' || b[i] == b'+') {
            i += 1;
        }
        let es = i;
        while i < b.len() && b[i].is_ascii_digit() {
            i += 1;
        }
        if i == es {
            return None;
        }
    }
    if i != b.len() {
        return None;
    }
    if is_int {
        if let Ok(v) = s.trim_start_matches('+').parse::<i128>() {
            return Some(V::I(v));
        }
    }
    s.trim_start_matches('+').parse::<f64>().ok().map(V::F)
}

fn num(v: &V) -> Option<V> {
    match v {
        V::S(s) => parse_num(s),
        V::I(_) | V::F(_) => Some(v.clone()),
        V::B(_) => None,
    }
}

fn to_f(v: &V) -> f64 {
    match v {
        V::I(i) => *i as f64,
        V::F(f) => *f,
        V::S(s) => parse_num(s).map(|x| to_f(&x)).unwrap_or(0.0),
        V::B(b) => *b as i32 as f64,
    }
}

fn disp(v: &V) -> String {
    match v {
        V::S(s) => s.clone(),
        V::I(i) => i.to_string(),
        V::F(f) => show_f(*f),
        V::B(b) => if *b { "true".into() } else { "false".into() },
    }
}

fn cmp_v(a: &V, b: &V) -> Ordering {
    if let (Some(x), Some(y)) = (num(a), num(b)) {
        return match (&x, &y) {
            (V::I(p), V::I(q)) => p.cmp(q),
            _ => to_f(&x).partial_cmp(&to_f(&y)).unwrap_or(Ordering::Equal),
        };
    }
    disp(a).cmp(&disp(b))
}

fn truthy(v: &V) -> bool {
    match v {
        V::B(b) => *b,
        _ => disp(v) == "true",
    }
}

fn arith(op: char, a: &V, b: &V) -> V {
    let x = num(a).unwrap_or(V::I(0));
    let y = num(b).unwrap_or(V::I(0));
    if let (V::I(p), V::I(q)) = (&x, &y) {
        let (p, q) = (*p, *q);
        let r = match op {
            '+' => p.checked_add(q),
            '-' => p.checked_sub(q),
            '*' => p.checked_mul(q),
            _ => None,
        };
        if let Some(r) = r {
            return V::I(r);
        }
        if op != '/' {
            let (fp, fq) = (p as f64, q as f64);
            return V::F(match op { '+' => fp + fq, '-' => fp - fq, _ => fp * fq });
        }
        return V::F(p as f64 / q as f64);
    }
    let (p, q) = (to_f(&x), to_f(&y));
    V::F(match op {
        '+' => p + q,
        '-' => p - q,
        '*' => p * q,
        _ => p / q,
    })
}

// ---------- CSV ----------
struct Table {
    alias: String,
    cols: Vec<String>,
    rows: Vec<Vec<String>>,
}

fn parse_csv(data: &[u8]) -> (Vec<String>, Vec<Vec<String>>) {
    let text = String::from_utf8_lossy(data).into_owned();
    let cs: Vec<char> = text.chars().collect();
    let mut recs: Vec<Vec<String>> = Vec::new();
    let mut i = 0;
    let n = cs.len();
    while i < n {
        let mut fields = Vec::new();
        loop {
            let mut f = String::new();
            if i < n && cs[i] == '"' {
                i += 1;
                loop {
                    if i >= n {
                        break;
                    }
                    if cs[i] == '"' {
                        if i + 1 < n && cs[i + 1] == '"' {
                            f.push('"');
                            i += 2;
                        } else {
                            i += 1;
                            break;
                        }
                    } else {
                        f.push(cs[i]);
                        i += 1;
                    }
                }
                while i < n && cs[i] != ',' && cs[i] != '\n' {
                    f.push(cs[i]);
                    i += 1;
                }
            } else {
                while i < n && cs[i] != ',' && cs[i] != '\n' {
                    f.push(cs[i]);
                    i += 1;
                }
            }
            fields.push(f);
            if i < n && cs[i] == ',' {
                i += 1;
                continue;
            }
            if i < n && cs[i] == '\n' {
                i += 1;
            }
            break;
        }
        recs.push(fields);
    }
    let mut it = recs.into_iter();
    let header = it.next().unwrap_or_default();
    (header, it.collect())
}

fn csv_field(s: &str) -> String {
    if s.contains(',') || s.contains('"') || s.contains('\n') || s.contains('\r') {
        format!("\"{}\"", s.replace('"', "\"\""))
        } else {
        s.to_string()
    }
}

// ---------- lexer ----------
#[derive(Clone, Debug, PartialEq)]
enum T {
    Id(String, bool),
    Num(String),
    Str(String),
    Sym(String),
    Eof,
}

#[derive(Clone, Debug)]
struct Tok {
    t: T,
    pos: usize,
    text: String,
}

#[derive(Debug)]
struct PErr {
    pos: usize,
    unexpected: String,
    expecting: Vec<String>,
}

const KW: &[&str] = &[
    "SELECT", "FROM", "WHERE", "JOIN", "ON", "AS", "GROUP", "ORDER", "BY", "AND", "OR", "NOT", "INNER",
    "OUTER", "CROSS", "LEFT", "RIGHT", "FULL", "ASC", "DESC", "LIMIT", "HAVING", "FOR", "ELSE",
];

fn plain_case(s: &str) -> bool {
    s == s.to_ascii_uppercase() || s == s.to_ascii_lowercase()
}

const FUNCS: &[&str] = &[
    "SUM", "AVG", "MIN", "MAX", "COUNT", "FIRST", "LAST", "UPPER", "LOWER", "TRIM", "LEN", "SUBSTRING",
    "ABS", "AS_INT", "AS_REAL", "IS_NUMERIC", "IF_THEN_ELSE", "RAND",
];

fn is_kw(s: &str) -> bool {
    plain_case(s) && KW.contains(&s.to_ascii_uppercase().as_str())
}

fn lex(src: &str) -> Result<Vec<Tok>, PErr> {
    let cs: Vec<char> = src.chars().collect();
    let n = cs.len();
    let mut i = 0;
    let mut out = Vec::new();
    while i < n {
        let c = cs[i];
        if c.is_whitespace() {
            i += 1;
            continue;
        }
        let start = i;
        if c.is_ascii_alphabetic() || c == '_' {
            while i < n && (cs[i].is_ascii_alphanumeric() || cs[i] == '_') {
                i += 1;
            }
            let s: String = cs[start..i].iter().collect();
            out.push(Tok { t: T::Id(s.clone(), false), pos: start, text: s });
        } else if c == '`' {
            i += 1;
            let s0 = i;
            while i < n && cs[i] != '`' {
                i += 1;
            }
            if i >= n {
                return Err(PErr { pos: n, unexpected: "end of input".into(), expecting: vec!["\"`\"".into()] });
            }
            let s: String = cs[s0..i].iter().collect();
            i += 1;
            out.push(Tok { t: T::Id(s.clone(), true), pos: start, text: cs[start..i].iter().collect() });
        } else if c.is_ascii_digit() {
            while i < n && cs[i].is_ascii_digit() {
                i += 1;
            }
            if i + 1 < n && cs[i] == '.' && cs[i + 1].is_ascii_digit() {
                i += 1;
                while i < n && cs[i].is_ascii_digit() {
                    i += 1;
                }
            }
            let s: String = cs[start..i].iter().collect();
            out.push(Tok { t: T::Num(s.clone()), pos: start, text: s });
        } else if c == '\'' {
            i += 1;
            let mut s = String::new();
            loop {
                if i >= n {
                    return Err(PErr { pos: n, unexpected: "end of input".into(), expecting: vec!["\"'\"".into(), "\"''\"".into()] });
                }
                if cs[i] == '\'' {
                    if i + 1 < n && cs[i + 1] == '\'' {
                        s.push('\'');
                        i += 2;
                        continue;
                    }
                    i += 1;
                    break;
                }
                s.push(cs[i]);
                i += 1;
            }
            out.push(Tok { t: T::Str(s), pos: start, text: cs[start..i].iter().collect() });
        } else {
            let two: String = cs[i..(i + 2).min(n)].iter().collect();
            let sym = if ["<=", ">=", "<>", "!=", "||", "=~"].contains(&two.as_str()) {
                i += 2;
                two
            } else if "(),.*+-/=<>;".contains(c) {
                i += 1;
                c.to_string()
            } else {
                return Err(PErr { pos: i, unexpected: format!("'{}'", c), expecting: vec![] });
            };
            out.push(Tok { t: T::Sym(sym.clone()), pos: start, text: sym });
        }
    }
    out.push(Tok { t: T::Eof, pos: n, text: String::new() });
    Ok(out)
}

// ---------- AST ----------
#[derive(Clone, Debug)]
enum E {
    Col(Option<String>, String),
    Num(String),
    Str(String),
    Bin(String, Box<E>, Box<E>),
    Not(Box<E>),
    Neg(Box<E>),
    Paren(Box<E>),
    Func(String, Vec<E>),
    Substr(Box<E>, Box<E>, Box<E>),
    Agg(String, Option<Box<E>>),
}

fn hdr(e: &E) -> String {
    match e {
        E::Col(Some(q), n) => format!("{}.{}", q, n),
        E::Col(None, n) => n.clone(),
        E::Num(s) => s.clone(),
        E::Str(s) => format!("'{}'", s),
        E::Bin(op, a, b) => format!("{} {} {}", hdr(a), op, hdr(b)),
        E::Not(a) => format!("NOT {}", hdr(a)),
        E::Neg(a) => format!("-{}", hdr(a)),
        E::Paren(a) => format!("({})", hdr(a)),
        E::Func(f, args) => format!("{}({})", f, args.iter().map(hdr).collect::<Vec<_>>().join(", ")),
        E::Substr(s, p, n) => format!("SUBSTRING({} FROM{} FOR {})", hdr(s), hdr(p), hdr(n)),
        E::Agg(f, None) => format!("{}(*)", f),
        E::Agg(f, Some(a)) => format!("{}({})", f, hdr(a)),
    }
}

fn walk_cols(e: &E, out: &mut Vec<(Option<String>, String)>) {
    match e {
        E::Col(q, n) => out.push((q.clone(), n.clone())),
        E::Bin(_, a, b) => {
            walk_cols(a, out);
            walk_cols(b, out);
        }
        E::Not(a) | E::Neg(a) | E::Paren(a) => walk_cols(a, out),
        E::Func(_, args) => args.iter().for_each(|a| walk_cols(a, out)),
        E::Substr(a, b, c) => {
            walk_cols(a, out);
            walk_cols(b, out);
            walk_cols(c, out);
        }
        E::Agg(_, Some(a)) => walk_cols(a, out),
        _ => {}
    }
}

fn has_agg(e: &E) -> bool {
    match e {
        E::Agg(..) => true,
        E::Bin(_, a, b) => has_agg(a) || has_agg(b),
        E::Not(a) | E::Neg(a) | E::Paren(a) => has_agg(a),
        E::Func(_, args) => args.iter().any(has_agg),
        E::Substr(a, b, c) => has_agg(a) || has_agg(b) || has_agg(c),
        _ => false,
    }
}

#[derive(Clone, Debug)]
struct TRef {
    name: String,
    alias: Option<String>,
}

#[derive(Clone, Debug)]
enum Item {
    Star,
    Ex(E, Option<String>),
}

#[derive(Debug)]
struct Query {
    items: Vec<Item>,
    from: TRef,
    joins: Vec<(TRef, E)>,
    filter: Option<E>,
    group: Vec<E>,
    order: Vec<(E, bool)>,
}

struct P {
    toks: Vec<Tok>,
    p: usize,
}

type R<X> = Result<X, PErr>;

impl P {
    fn peek(&self) -> &Tok {
        &self.toks[self.p]
    }
    fn next(&mut self) -> Tok {
        let t = self.toks[self.p].clone();
        if self.p + 1 < self.toks.len() {
            self.p += 1;
        }
        t
    }
    fn unexpected(&self, expecting: &[&str]) -> PErr {
        let t = self.peek();
        let unexpected = match &t.t {
            T::Eof => "end of input".to_string(),
            T::Sym(s) => format!("'{}'", s),
            _ => format!("\"{}\"", t.text),
        };
        PErr { pos: t.pos, unexpected, expecting: expecting.iter().map(|s| s.to_string()).collect() }
    }
    fn kw(&self, k: &str) -> bool {
        matches!(&self.peek().t, T::Id(s, false) if s.eq_ignore_ascii_case(k) && plain_case(s))
    }
    fn eat_kw(&mut self, k: &str) -> bool {
        if self.kw(k) {
            self.next();
            true
        } else {
            false
        }
    }
    fn expect_kw(&mut self, k: &str) -> R<()> {
        if self.eat_kw(k) {
            Ok(())
        } else {
            Err(self.unexpected(&[&format!("\"{}\"", k)]))
        }
    }
    fn sym(&self, s: &str) -> bool {
        matches!(&self.peek().t, T::Sym(x) if x == s)
    }
    fn eat_sym(&mut self, s: &str) -> bool {
        if self.sym(s) {
            self.next();
            true
        } else {
            false
        }
    }
    fn alias(&mut self) -> R<String> {
        if let T::Id(w, false) = &self.peek().t {
            if FUNCS.contains(&w.to_ascii_uppercase().as_str()) {
                let t = self.peek().clone();
                let pos = t.pos + t.text.chars().count();
                return Err(PErr { pos, unexpected: format!("\"{}\"", t.text), expecting: vec!["identifier".into()] });
            }
        }
        self.ident()
    }
    fn ident(&mut self) -> R<String> {
        match self.peek().t.clone() {
            T::Id(s, q) if q || !is_kw(&s) => {
                self.next();
                Ok(s)
            }
            _ => Err(self.unexpected(&["identifier"])),
        }
    }

    fn query(&mut self) -> R<Query> {
        if let T::Id(w, false) = &self.peek().t {
            if w.eq_ignore_ascii_case("SELECT") && !plain_case(w) {
                let pos = self.peek().pos;
                let first: String = w.chars().take(1).collect();
                return Err(PErr { pos, unexpected: format!("\"{}\"", first), expecting: vec!["white space".into(), "\"SELECT\"".into()] });
            }
        }
        self.expect_kw("SELECT")?;
        let mut items = Vec::new();
        loop {
            if self.eat_sym("*") {
                items.push(Item::Star);
            } else {
                let e = self.expr()?;
                let alias = if self.eat_kw("AS") { Some(self.alias()?) } else { None };
                items.push(Item::Ex(e, alias));
            }
            if !self.eat_sym(",") {
                break;
            }
        }
        self.expect_kw("FROM")?;
        let from = self.tref()?;
        let mut joins = Vec::new();
        loop {
            if self.eat_kw("INNER") {
                self.expect_kw("JOIN")?;
            } else if !self.eat_kw("JOIN") {
                break;
            }
            let t = self.tref()?;
            self.expect_kw("ON")?;
            let on = self.expr()?;
            joins.push((t, on));
        }
        let filter = if self.eat_kw("WHERE") { Some(self.expr()?) } else { None };
        let mut group = Vec::new();
        if self.eat_kw("GROUP") {
            self.expect_kw("BY")?;
            loop {
                group.push(self.expr()?);
                if !self.eat_sym(",") {
                    break;
                }
            }
        }
        let mut order = Vec::new();
        if self.eat_kw("ORDER") {
            self.expect_kw("BY")?;
            loop {
                let e = self.expr()?;
                let desc = if self.eat_kw("DESC") {
                    true
                } else {
                    self.eat_kw("ASC");
                    false
                };
                order.push((e, desc));
                if !self.eat_sym(",") {
                    break;
                }
            }
        }
        self.eat_sym(";");
        if !matches!(self.peek().t, T::Eof) {
            return Err(self.unexpected(&["space", "AS", "OUTER", "\",\"", "CROSS", "INNER", "JOIN", "WHERE", "GROUP", "ORDER", "end of input"]));
        }
        Ok(Query { items, from, joins, filter, group, order })
    }

    fn tref(&mut self) -> R<TRef> {
        let name = self.ident()?;
        let alias = if self.eat_kw("AS") {
            Some(self.ident()?)
        } else {
            match self.peek().t.clone() {
                T::Id(s, q) if q || !is_kw(&s) => {
                    self.next();
                    Some(s)
                }
                _ => None,
            }
        };
        Ok(TRef { name, alias })
    }

    fn expr(&mut self) -> R<E> {
        let mut l = self.and()?;
        while self.eat_kw("OR") {
            let r = self.and()?;
            l = E::Bin("OR".into(), Box::new(l), Box::new(r));
        }
        Ok(l)
    }
    fn and(&mut self) -> R<E> {
        let mut l = self.not()?;
        while self.eat_kw("AND") {
            let r = self.not()?;
            l = E::Bin("AND".into(), Box::new(l), Box::new(r));
        }
        Ok(l)
    }
    fn not(&mut self) -> R<E> {
        if self.eat_kw("NOT") {
            return Ok(E::Not(Box::new(self.not()?)));
        }
        self.cmp()
    }
    fn cmp(&mut self) -> R<E> {
        let l = self.concat()?;
        let op = match &self.peek().t {
            T::Sym(s) if ["=", "<>", "!=", "<", "<=", ">", ">=", "=~"].contains(&s.as_str()) => s.clone(),
            _ => return Ok(l),
        };
        self.next();
        if op == "=" && self.toks.len() > self.p + 2 {
            let (a, b) = (self.toks[self.p].clone(), self.toks[self.p + 1].clone());
            if matches!(&a.t, T::Sym(x) if x == "=") && matches!(&b.t, T::Sym(x) if x == "=") && a.pos == self.toks[self.p - 1].pos + 1 && b.pos == a.pos + 1 {
                return Err(PErr { pos: b.pos, unexpected: "'='".into(), expecting: vec!["operator".into()] });
            }
        }
        let r = self.concat()?;
        Ok(E::Bin(op, Box::new(l), Box::new(r)))
    }
    fn concat(&mut self) -> R<E> {
        let mut l = self.add()?;
        while self.eat_sym("||") {
            let r = self.add()?;
            l = E::Bin("||".into(), Box::new(l), Box::new(r));
        }
        Ok(l)
    }
    fn add(&mut self) -> R<E> {
        let mut l = self.mul()?;
        loop {
            let op = if self.sym("+") { "+" } else if self.sym("-") { "-" } else { break };
            self.next();
            let r = self.mul()?;
            l = E::Bin(op.into(), Box::new(l), Box::new(r));
        }
        Ok(l)
    }
    fn mul(&mut self) -> R<E> {
        let mut l = self.unary()?;
        loop {
            let op = if self.sym("*") { "*" } else if self.sym("/") { "/" } else { break };
            self.next();
            let r = self.unary()?;
            l = E::Bin(op.into(), Box::new(l), Box::new(r));
        }
        Ok(l)
    }
    fn unary(&mut self) -> R<E> {
        if self.eat_sym("-") {
            return Ok(E::Neg(Box::new(self.unary()?)));
        }
        self.primary()
    }
    fn primary(&mut self) -> R<E> {
        let t = self.peek().clone();
        match t.t {
            T::Num(s) => {
                self.next();
                Ok(E::Num(s))
            }
            T::Str(s) => {
                self.next();
                Ok(E::Str(s))
            }
            T::Sym(ref s) if s == "(" => {
                self.next();
                let e = self.expr()?;
                if !self.eat_sym(")") {
                    let t = self.peek().clone();
                    if let T::Id(w, _) = &t.t {
                        let first: String = w.chars().take(1).collect();
                        return Err(PErr {
                            pos: t.pos,
                            unexpected: format!("\"{}\"", first),
                            expecting: vec!["space".into(), "\".\"".into(), "operator".into(), "\"+\"".into(), "\"-\"".into(), "\")\"".into()],
                        });
                    }
                    return Err(self.unexpected(&["\")\""]));
                }
                Ok(E::Paren(Box::new(e)))
            }
            T::Id(ref s, quoted) if quoted || !is_kw(s) => {
                let name = s.clone();
                self.next();
                let up = name.to_ascii_uppercase();
                if !quoted && self.sym("(") {
                    self.next();
                    return self.call(&up);
                }
                if !quoted && FUNCS.contains(&up.as_str()) {
                    let t = self.peek().clone();
                    let unexpected = match &t.t {
                        T::Eof => "end of input".to_string(),
                        T::Sym(s) => format!("\"{}\"", s),
                        _ => format!("\"{}\"", t.text),
                    };
                    return Err(PErr { pos: t.pos, unexpected, expecting: vec!["letter or digit, \"_\", white space or \"(\"".into()] });
                }
                if !quoted && self.sym(".") {
                    self.next();
                    let col = self.ident()?;
                    return Ok(E::Col(Some(name), col));
                }
                Ok(E::Col(None, name))
            }
            T::Id(ref s, false) if is_kw(s) => {
                let nxt = self.toks[(self.p + 1).min(self.toks.len() - 1)].pos;
                Err(PErr { pos: nxt, unexpected: format!("\"{}\"", s), expecting: vec!["identifier or expression".into()] })
            }
            _ => Err(self.unexpected(&["identifier or expression"])),
        }
    }
    fn call(&mut self, up: &str) -> R<E> {
        if ["COUNT", "SUM", "AVG", "MIN", "MAX", "FIRST", "LAST"].contains(&up) {
            if self.eat_sym("*") {
                if !self.eat_sym(")") {
                    return Err(self.unexpected(&["\")\""]));
                }
                return Ok(E::Agg(up.into(), None));
            }
            let a = self.expr()?;
            if !self.eat_sym(")") {
                return Err(self.unexpected(&["\")\""]));
            }
            return Ok(E::Agg(up.into(), Some(Box::new(a))));
        }
        if up == "SUBSTRING" {
            let s = self.expr()?;
            if self.eat_kw("FROM") {
                let p = self.expr()?;
                self.expect_kw("FOR")?;
                let n = self.expr()?;
                if !self.eat_sym(")") {
                    return Err(self.unexpected(&["\")\""]));
                }
                return Ok(E::Substr(Box::new(s), Box::new(p), Box::new(n)));
            }
            if self.sym(",") {
                let t = self.peek().clone();
                return Err(PErr {
                    pos: t.pos,
                    unexpected: "\",\"".into(),
                    expecting: vec!["letter or digit".into(), "\"_\"".into(), "white space".into(), "\".\"".into(), "operator".into(), "FROM".into()],
                });
            }
            let mut args = vec![s];
            while self.eat_sym(",") {
                args.push(self.expr()?);
            }
            if !self.eat_sym(")") {
                return Err(self.unexpected(&["\")\""]));
            }
            let mut it = args.into_iter();
            let (s, p, n) = (it.next().unwrap(), it.next().unwrap(), it.next().unwrap());
            return Ok(E::Substr(Box::new(s), Box::new(p), Box::new(n)));
        }
        let mut args = Vec::new();
        if !self.eat_sym(")") {
            loop {
                args.push(self.expr()?);
                if self.eat_sym(")") {
                    break;
                }
                if !self.eat_sym(",") {
                    return Err(self.unexpected(&["\")\""]));
                }
            }
        }
        Ok(E::Func(up.into(), args))
    }
}

fn parse_query(src: &str) -> R<Query> {
    let toks = lex(src)?;
    if let Some(Tok { t: T::Id(w, false), pos, .. }) = toks.first() {
        if w.len() > 6 && w[..6].eq_ignore_ascii_case("SELECT") && plain_case(&w[..6]) {
            let c = w.chars().nth(6).unwrap();
            return Err(PErr { pos: pos + 7, unexpected: format!("'{}'", c), expecting: vec![] });
        }
    }
    let mut p = P { toks, p: 0 };
    p.query()
}

// ---------- evaluation ----------
struct RtErr {
    msg: String,
    loc: &'static str,
}

fn rt_err(msg: &str, loc: &'static str) -> RtErr {
    RtErr { msg: msg.to_string(), loc }
}

struct Db {
    tabs: Vec<Table>,
}

fn conjuncts<'a>(e: &'a E, out: &mut Vec<&'a E>) {
    match e {
        E::Bin(op, a, b) if op == "AND" => {
            conjuncts(a, out);
            conjuncts(b, out);
        }
        _ => out.push(e),
    }
}

impl Db {
    fn find(&self, q: &Option<String>, n: &str) -> Option<(usize, usize)> {
        for (ti, t) in self.tabs.iter().enumerate() {
            if let Some(q) = q {
                if q != &t.alias {
                    continue;
                }
            }
            if let Some(ci) = t.cols.iter().position(|c| c == n) {
                return Some((ti, ci));
            }
        }
        None
    }

    fn check(&self, e: &E) -> Result<(), RtErr> {
        let mut cols = Vec::new();
        walk_cols(e, &mut cols);
        for (q, n) in cols {
            if self.find(&q, &n).is_none() {
                return Err(rt_err(&format!("failed to find a column named \"{}\" in the current scope", n), "545:33"));
            }
        }
        Ok(())
    }

    fn eval(&self, e: &E, c: &[usize], g: Option<&[Vec<usize>]>) -> V {
        match e {
            E::Col(q, n) => match self.find(q, n) {
                Some((t, k)) => V::S(self.tabs[t].rows.get(c[t]).and_then(|r| r.get(k)).cloned().unwrap_or_default()),
                None => V::S(String::new()),
            },
            E::Num(s) => parse_num(s).unwrap_or_else(|| V::S(s.clone())),
            E::Str(s) => V::S(s.clone()),
            E::Paren(a) => self.eval(a, c, g),
            E::Neg(a) => arith('-', &V::I(0), &self.eval(a, c, g)),
            E::Not(a) => V::B(!truthy(&self.eval(a, c, g))),
            E::Bin(op, a, b) => {
                let x = self.eval(a, c, g);
                let y = self.eval(b, c, g);
                match op.as_str() {
                    "AND" => V::B(truthy(&x) && truthy(&y)),
                    "OR" => V::B(truthy(&x) || truthy(&y)),
                    "+" | "-" | "*" | "/" => arith(op.chars().next().unwrap(), &x, &y),
                    "||" => V::S(disp(&x) + &disp(&y)),
                    "=~" => {
                        let ok = match regex::Regex::new(&disp(&y)) {
                            Ok(re) => {
                                // the original matches each character truncated to its low byte
                                let t: String = disp(&x).chars().map(|c| (c as u32 & 0xFF) as u8 as char).collect();
                                re.is_match(&t)
                            }
                            Err(_) => false,
                        };
                        V::B(ok)
                    }
                    _ => {
                        let o = cmp_v(&x, &y);
                        V::B(match op.as_str() {
                            "=" => o == Ordering::Equal,
                            "<>" | "!=" => o != Ordering::Equal,
                            "<" => o == Ordering::Less,
                            "<=" => o != Ordering::Greater,
                            ">" => o == Ordering::Greater,
                            _ => o != Ordering::Less,
                        })
                    }
                }
            }
            E::Func(f, args) => {
                let v: Vec<V> = args.iter().map(|a| self.eval(a, c, g)).collect();
                let a0 = v.first().cloned().unwrap_or(V::S(String::new()));
                match f.as_str() {
                    "UPPER" => V::S(disp(&a0).to_uppercase()),
                    "LOWER" => V::S(disp(&a0).to_lowercase()),
                    "TRIM" => V::S(disp(&a0).trim().to_string()),
                    "LEN" => V::I(disp(&a0).chars().count() as i128),
                    "ABS" => match num(&a0).unwrap_or(V::I(0)) {
                        V::I(i) => V::I(i.abs()),
                        V::F(x) => V::F(x.abs()),
                        _ => V::I(0),
                    },
                    "AS_INT" => match num(&a0).unwrap_or(V::I(0)) {
                        V::I(i) => V::I(i),
                        x => V::I(to_f(&x).trunc() as i128),
                    },
                    "AS_REAL" => V::F(to_f(&a0)),
                    "IS_NUMERIC" => V::B(num(&a0).is_some()),
                    "IF_THEN_ELSE" => {
                        if truthy(&a0) {
                            v.get(1).cloned().unwrap_or(V::S(String::new()))
                        } else {
                            v.get(2).cloned().unwrap_or(V::S(String::new()))
                        }
                    }
                    _ => V::S(String::new()),
                }
            }
            E::Substr(s, p, n) => {
                let st = disp(&self.eval(s, c, g));
                let p = to_f(&self.eval(p, c, g)) as i64;
                let n = to_f(&self.eval(n, c, g)) as i64;
                let skip = (p - 1).max(0) as usize;
                let take = n.max(0) as usize;
                V::S(st.chars().skip(skip).take(take).collect())
            }
            E::Agg(f, arg) => {
                let own;
                let grp: &[Vec<usize>] = match g {
                    Some(x) => x,
                    None => {
                        own = vec![c.to_vec()];
                        &own
                    }
                };
                let vals: Vec<V> = match arg {
                    Some(a) => grp.iter().map(|r| self.eval(a, r, None)).collect(),
                    None => Vec::new(),
                };
                match f.as_str() {
                    "COUNT" => V::I(grp.len() as i128),
                    "SUM" => {
                        let mut acc = V::I(0);
                        for v in &vals {
                            acc = arith('+', &acc, v);
                        }
                        acc
                    }
                    "AVG" => {
                        let mut acc = 0.0;
                        for v in &vals {
                            acc += to_f(v);
                        }
                        V::F(acc / vals.len() as f64)
                    }
                    "MIN" | "MAX" => {
                        let mut best: Option<V> = None;
                        for v in vals {
                            let nv = v;
                            best = Some(match best {
                                None => nv,
                                Some(b) => {
                                    let o = disp(&nv).cmp(&disp(&b));
                                    if (f == "MIN" && o == Ordering::Less) || (f == "MAX" && o == Ordering::Greater) {
                                        nv
                                    } else {
                                        b
                                    }
                                }
                            });
                        }
                        best.unwrap_or(V::S(String::new()))
                    }
                    "FIRST" => vals.first().cloned().unwrap_or(V::S(String::new())),
                    _ => vals.last().cloned().unwrap_or(V::S(String::new())),
                }
            }
        }
    }
}

fn has_agg_items(q: &Query) -> bool {
    q.items.iter().any(|i| matches!(i, Item::Ex(e, _) if has_agg(e)))
        || q.order.iter().any(|(e, _)| has_agg(e))
}

fn run(q: &Query, defs: &[(String, String)]) -> Result<String, RtErr> {
    let mut trefs = vec![q.from.clone()];
    trefs.extend(q.joins.iter().map(|(t, _)| t.clone()));
    let mut stdin_data: Option<Vec<u8>> = None;
    let mut tabs = Vec::new();
    for t in &trefs {
        let data = if t.name == "-" {
            if stdin_data.is_none() {
                let mut v = Vec::new();
                let _ = std::io::stdin().read_to_end(&mut v);
                stdin_data = Some(v.clone());
                v
            } else {
                stdin_data.clone().unwrap()
            }
        } else {
            let file = match defs.iter().find(|(n, _)| *n == t.name) {
                Some((_, f)) => f.clone(),
                None => return Err(rt_err(&format!("table \"{}\" not found", t.name), "545:33")),
            };
            match std::fs::read(&file) {
                Ok(d) => d,
                Err(_) => {
                    return Err(rt_err(&format!("{}: openFile: does not exist (No such file or directory)", file), "545:33"));
                }
            }
        };
        let (cols, rows) = parse_csv(&data);
        tabs.push(Table { alias: t.alias.clone().unwrap_or(t.name.clone()), cols, rows });
    }
    let db = Db { tabs };
    let multi = db.tabs.len() > 1;
    for (_, on) in &q.joins {
        let mut cs = Vec::new();
        conjuncts(on, &mut cs);
        for c in cs {
            match c {
                E::Bin(op, a, b) if op == "=" && matches!(**a, E::Col(..)) && matches!(**b, E::Col(..)) => {}
                _ => {
                    return Err(rt_err(
                        "The \"ON\" part of a join must only contain expression equalities joined together by \"AND\" like: \"tbl1.id1 = table2.id1 AND tbl1.firstname = tbl2.name\"",
                        "549:25",
                    ));
                }
            }
        }
        db.check(on)?;
    }
    for it in &q.items {
        if let Item::Ex(e, _) = it {
            db.check(e)?;
        }
    }
    for e in q.filter.iter().chain(q.group.iter()).chain(q.order.iter().map(|(e, _)| e)) {
        db.check(e)?;
    }
    // cross product
    let mut combos: Vec<Vec<usize>> = vec![vec![]];
    for t in &db.tabs {
        let mut nc = Vec::with_capacity(combos.len() * t.rows.len());
        for c in &combos {
            for r in 0..t.rows.len() {
                let mut x = c.clone();
                x.push(r);
                nc.push(x);
            }
        }
        combos = nc;
    }
    let mut conds: Vec<&E> = Vec::new();
    for (_, on) in &q.joins {
        conjuncts(on, &mut conds);
    }
    if let Some(f) = &q.filter {
        conjuncts(f, &mut conds);
    }
    // filter with the joins and where (semantics are the same)
    let mut kept: Vec<Vec<usize>> = Vec::new();
    'outer: for c in combos {
        for e in &conds {
            if !truthy(&db.eval(e, &c, None)) {
                continue 'outer;
            }
        }
        kept.push(c);
    }
    if !q.joins.is_empty() {
        let mut keys: Vec<E> = Vec::new();
        for (_, on) in &q.joins {
            let mut cs = Vec::new();
            conjuncts(on, &mut cs);
            for c in cs {
                if let E::Bin(_, a, _) = c {
                    keys.push((**a).clone());
                }
            }
        }
        let mut keyed: Vec<(Vec<String>, Vec<usize>)> = kept
            .into_iter()
            .map(|c| (keys.iter().map(|k| disp(&db.eval(k, &c, None))).collect(), c))
            .collect();
        keyed.sort_by(|a, b| a.0.cmp(&b.0));
        kept = keyed.into_iter().map(|(_, c)| c).collect();
    }
    let grouped = !q.group.is_empty() || has_agg_items(q);
    // units: each is a group (Vec of combos) or a single combo
    let mut units: Vec<Vec<Vec<usize>>> = Vec::new();
    if grouped {
        if q.group.is_empty() {
            units.push(kept);
        } else {
            let mut idx: HashMap<Vec<String>, usize> = HashMap::new();
            let mut keys: Vec<(Vec<String>, Vec<Vec<usize>>)> = Vec::new();
            for c in kept {
                let k: Vec<String> = q.group.iter().map(|e| disp(&db.eval(e, &c, None))).collect();
                match idx.get(&k) {
                    Some(&i) => keys[i].1.push(c),
                    None => {
                        idx.insert(k.clone(), keys.len());
                        keys.push((k, vec![c]));
                    }
                }
            }
            keys.sort_by(|a, b| a.0.cmp(&b.0));
            units = keys.into_iter().map(|(_, g)| g).collect();
        }
    } else {
        units = kept.into_iter().map(|c| vec![c]).collect();
    }
    // ORDER BY
    if !q.order.is_empty() {
        let mut keyed: Vec<(Vec<V>, Vec<Vec<usize>>)> = units
            .into_iter()
            .map(|u| {
                let rep = u.first().cloned().unwrap_or_else(|| vec![0; db.tabs.len()]);
                let gk: Vec<V> = q
                    .order
                    .iter()
                    .map(|(e, _)| {
                        if grouped { db.eval(e, &rep, Some(&u)) } else { db.eval(e, &rep, None) }
                    })
                    .collect();
                (gk, u)
            })
            .collect();
        keyed.sort_by(|a, b| {
            for (i, (_, desc)) in q.order.iter().enumerate() {
                let o = cmp_v(&a.0[i], &b.0[i]);
                let o = if *desc { o.reverse() } else { o };
                if o != Ordering::Equal {
                    return o;
                }
            }
            Ordering::Equal
        });
        units = keyed.into_iter().map(|x| x.1).collect();
    }
    // header
    let mut header: Vec<String> = Vec::new();
    for it in &q.items {
        match it {
            Item::Star => {
                for t in &db.tabs {
                    for c in &t.cols {
                        header.push(if multi { format!("{}.{}", t.alias, c) } else { c.clone() });
                    }
                }
            }
            Item::Ex(e, alias) => header.push(match alias {
                Some(a) => a.clone(),
                None => hdr(e),
            }),
        }
    }
    let mut out = String::new();
    out.push_str(&header.iter().map(|s| csv_field(s)).collect::<Vec<_>>().join(","));
    out.push('\n');
    let fallback_rep = vec![0usize; db.tabs.len()];
    for u in &units {
        let rep: &[usize] = u.first().map(|x| x.as_slice()).unwrap_or(&fallback_rep);
        let gopt: Option<&[Vec<usize>]> = if grouped { Some(u.as_slice()) } else { None };
        let mut fields: Vec<String> = Vec::new();
        for it in &q.items {
            match it {
                Item::Star => {
                    for (ti, t) in db.tabs.iter().enumerate() {
                        for k in 0..t.cols.len() {
                            fields.push(csv_field(t.rows.get(rep[ti]).and_then(|r| r.get(k)).map(|x| x.as_str()).unwrap_or("")));
                        }
                    }
                }
                Item::Ex(E::Agg(f, None), Some(_)) if f == "COUNT" && !q.group.is_empty() => fields.push("1".to_string()),
                Item::Ex(e, _) => fields.push(csv_field(&disp(&db.eval(e, rep, gopt)))),
            }
        }
        out.push_str(&fields.join(","));
        out.push('\n');
    }
    Ok(out)
}

// ---------- main ----------
fn parse_error_text(src: &str, e: &PErr) -> String {
    let mut line = 1;
    let mut col = 1;
    for (i, ch) in src.chars().enumerate() {
        if i == e.pos {
            break;
        }
        if ch == '\n' {
            line += 1;
            col = 1;
        } else {
            col += 1;
        }
    }
    let mut s = format!("(line {}, column {}):\nunexpected {}", line, col, e.unexpected);
    if !e.expecting.is_empty() {
        let n = e.expecting.len();
        let list = if n == 1 {
            e.expecting[0].clone()
        } else {
            format!("{} or {}", e.expecting[..n - 1].join(", "), e.expecting[n - 1])
        };
        s.push_str(&format!("\nexpecting {}", list));
    }
    s
}

fn main() {
    let argv: Vec<String> = std::env::args().skip(1).collect();
    let mut defs: Vec<(String, String)> = Vec::new();
    let mut pos: Vec<String> = Vec::new();
    let mut i = 0;
    while i < argv.len() {
        let a = &argv[i];
        if a == "-table" && i + 2 < argv.len() {
            defs.push((argv[i + 1].clone(), argv[i + 2].clone()));
            i += 3;
            continue;
        }
        if !a.starts_with('-') || a == "-" {
            pos.push(a.clone());
        }
        i += 1;
    }
    let mut out = std::io::stdout();
    let query = match pos.last() {
        Some(q) => q.clone(),
        None => {
            let _ = out.write_all(USAGE.as_bytes());
            return;
        }
    };
    let q = match parse_query(&query) {
        Ok(q) => q,
        Err(e) => {
            let _ = writeln!(out, "{}", parse_error_text(&query, &e));
            return;
        }
    };
    match run(&q, &defs) {
        Ok(text) => {
            let _ = out.write_all(text.as_bytes());
        }
        Err(e) => {
            eprint!(
                "tssql: Error: {}\nCallStack (from HasCallStack):\n  error, called at ./Database/TxtSushi/SQLExecution.hs:{} in main:Database.TxtSushi.SQLExecution\n",
                e.msg, e.loc
            );
            std::process::exit(1);
        }
    }
}
