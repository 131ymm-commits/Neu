//! Take it when: JSON is read or written: key order and number text kept, exact layout (jq, Python, compact), positioned errors.
//! Call: `json::parse(text: &str) -> Result<Value, Error>`; `parse_stream(text) -> Result<Vec<Value>, Error>`; `v.write(&Style::{compact(), pretty(2), python()}) -> String`.
//! Promises: `Value::{Null, Bool, Num(String), Str, Arr, Obj(Vec<(String, Value)>)}`; numbers keep their source text; a repeated key keeps
//!   its first place and last value; `Style` has `indent`, `comma`, `colon`, `ascii` (`\u` escapes), `sort_keys`; empty `[]` and `{}` stay
//!   short. `Error {msg, pos (bytes), line, col (chars)}` with the wording and position of Python 3.11's `json` (`Display` prints its form).
//! Does not promise: `NaN`/`Infinity`, jq's error texts or number reformatting, lone surrogates (become U+FFFD), nesting beyond 500.
//! Example:
//!   let v = kit::json::parse(r#"{"b":1.50,"a":[]}"#).unwrap();
//!   assert_eq!(v.write(&kit::json::Style::compact()), r#"{"b":1.50,"a":[]}"#);
//! From: RFC 8259, Python json, jq layout.
//! Checked: python3 `json.loads`/`json.dumps` on generated and broken documents in all styles.

#[derive(Clone, Debug, PartialEq)]
pub enum Value {
    Null,
    Bool(bool),
    Num(String),
    Str(String),
    Arr(Vec<Value>),
    Obj(Vec<(String, Value)>),
}

#[derive(Debug, PartialEq)]
pub struct Error {
    pub msg: &'static str,
    pub pos: usize,
    pub line: usize,
    pub col: usize,
    chars: usize,
}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        write!(f, "{}: line {} column {} (char {})", self.msg, self.line, self.col, self.chars)
    }
}

pub struct Style {
    pub indent: Option<String>,
    pub comma: &'static str,
    pub colon: &'static str,
    pub ascii: bool,
    pub sort_keys: bool,
}

impl Style {
    /// `{"a":[1,2]}` as `jq -c`
    pub fn compact() -> Style {
        Style { indent: None, comma: ",", colon: ":", ascii: false, sort_keys: false }
    }
    /// one item per line as `jq` and serde_json
    pub fn pretty(spaces: usize) -> Style {
        Style { indent: Some(" ".repeat(spaces)), colon: ": ", ..Style::compact() }
    }
    /// `json.dumps` defaults: `{"a": [1, 2]}`, non-ASCII escaped
    pub fn python() -> Style {
        Style { comma: ", ", colon: ": ", ascii: true, ..Style::compact() }
    }
}

struct Parser<'a> {
    s: &'a str,
    i: usize,
    depth: usize,
}

type Fail = (&'static str, usize);

impl Parser<'_> {
    fn peek(&self) -> u8 {
        *self.s.as_bytes().get(self.i).unwrap_or(&0)
    }
    fn space(&mut self) {
        while matches!(self.peek(), b' ' | b'\t' | b'\n' | b'\r') {
            self.i += 1;
        }
    }
    fn eat(&mut self, c: u8) -> bool {
        let hit = self.peek() == c;
        self.i += usize::from(hit);
        hit
    }
    fn digits(&mut self) -> bool {
        let start = self.i;
        while self.peek().is_ascii_digit() {
            self.i += 1;
        }
        self.i > start
    }
    fn value(&mut self) -> Result<Value, Fail> {
        let start = self.i;
        let fail = ("Expecting value", start);
        for (word, v) in [("null", Value::Null), ("true", Value::Bool(true)), ("false", Value::Bool(false))] {
            if self.s[start..].starts_with(word) {
                self.i += word.len();
                return Ok(v);
            }
        }
        match self.peek() {
            b'"' => Ok(Value::Str(self.string()?)),
            b'[' | b'{' => {
                self.depth += 1;
                if self.depth > 500 {
                    return Err(("Nesting too deep", start));
                }
                let v = self.container()?;
                self.depth -= 1;
                Ok(v)
            }
            _ => {
                self.eat(b'-');
                if !self.eat(b'0') && !self.digits() {
                    return Err(fail);
                }
                let mut end = self.i;
                if self.eat(b'.') && self.digits() {
                    end = self.i;
                }
                self.i = end;
                if self.eat(b'e') || self.eat(b'E') {
                    let _ = self.eat(b'+') || self.eat(b'-');
                    if self.digits() {
                        end = self.i;
                    }
                }
                self.i = end;
                Ok(Value::Num(self.s[start..end].to_string()))
            }
        }
    }
    fn container(&mut self) -> Result<Value, Fail> {
        let object = self.peek() == b'{';
        let close = if object { b'}' } else { b']' };
        self.i += 1;
        self.space();
        let mut items = Vec::new();
        let mut members: Vec<(String, Value)> = Vec::new();
        let mut index = std::collections::HashMap::new();
        if !self.eat(close) {
            loop {
                if object {
                    if self.peek() != b'"' {
                        return Err(("Expecting property name enclosed in double quotes", self.i));
                    }
                    let key = self.string()?;
                    self.space();
                    if !self.eat(b':') {
                        return Err(("Expecting ':' delimiter", self.i));
                    }
                    self.space();
                    let v = self.value()?;
                    match index.get(&key) {
                        Some(&k) => {
                            let k: usize = k;
                            members[k].1 = v;
                        }
                        None => {
                            index.insert(key.clone(), members.len());
                            members.push((key, v));
                        }
                    }
                } else {
                    items.push(self.value()?);
                }
                self.space();
                if self.eat(close) {
                    break;
                }
                if !self.eat(b',') {
                    return Err(("Expecting ',' delimiter", self.i));
                }
                self.space();
            }
        }
        Ok(if object { Value::Obj(members) } else { Value::Arr(items) })
    }
    fn hex4(&self, at: usize) -> Option<u32> {
        let h = self.s.get(at..at + 4).filter(|h| h.bytes().all(|b| b.is_ascii_hexdigit()))?;
        u32::from_str_radix(h, 16).ok()
    }
    fn string(&mut self) -> Result<String, Fail> {
        let open = self.i;
        let unterminated = ("Unterminated string starting at", open);
        self.i += 1;
        let mut out = String::new();
        loop {
            let c = self.s[self.i..].chars().next().ok_or(unterminated)?;
            self.i += c.len_utf8();
            match c {
                '"' => return Ok(out),
                '\\' => {
                    let e = self.s[self.i..].chars().next().ok_or(unterminated)?;
                    self.i += e.len_utf8();
                    out.push(match e {
                        '"' | '\\' | '/' => e,
                        'b' => '\x08',
                        'f' => '\x0c',
                        'n' => '\n',
                        'r' => '\r',
                        't' => '\t',
                        'u' => {
                            let bad = ("Invalid \\uXXXX escape", self.i - 1);
                            // Python wants a character after the four digits
                            let mut v = self.hex4(self.i).filter(|_| self.i + 4 < self.s.len()).ok_or(bad)?;
                            self.i += 4;
                            if (0xd800..0xdc00).contains(&v) && self.s[self.i..].starts_with("\\u") {
                                let low = self.hex4(self.i + 2).ok_or(("Invalid \\uXXXX escape", self.i + 1))?;
                                if (0xdc00..0xe000).contains(&low) {
                                    v = 0x10000 + ((v - 0xd800) << 10) + (low - 0xdc00);
                                    self.i += 6;
                                }
                            }
                            char::from_u32(v).unwrap_or('\u{fffd}')
                        }
                        _ => return Err(("Invalid \\escape", self.i - 1 - e.len_utf8())),
                    });
                }
                c if c < ' ' => return Err(("Invalid control character at", self.i - 1)),
                c => out.push(c),
            }
        }
    }
}

fn error(s: &str, (msg, pos): Fail) -> Error {
    let before = &s[..pos];
    let line_start = before.rfind('\n').map_or(0, |i| i + 1);
    Error {
        msg,
        pos,
        line: 1 + before.matches('\n').count(),
        col: 1 + before[line_start..].chars().count(),
        chars: before.chars().count(),
    }
}

/// exactly one document
pub fn parse(s: &str) -> Result<Value, Error> {
    let mut p = Parser { s, i: 0, depth: 0 };
    p.space();
    let v = p.value().map_err(|f| error(s, f))?;
    p.space();
    if p.i < s.len() {
        return Err(error(s, ("Extra data", p.i)));
    }
    Ok(v)
}

/// any number of documents one after another, as jq reads
pub fn parse_stream(s: &str) -> Result<Vec<Value>, Error> {
    let mut p = Parser { s, i: 0, depth: 0 };
    let mut out = Vec::new();
    p.space();
    while p.i < s.len() {
        out.push(p.value().map_err(|f| error(s, f))?);
        p.space();
    }
    Ok(out)
}

/// `s` quoted; `ascii` escapes everything beyond ASCII
pub fn quote(s: &str, ascii: bool, out: &mut String) {
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\x08' => out.push_str("\\b"),
            '\x0c' => out.push_str("\\f"),
            c if c < ' ' || (ascii && c > '\x7e') => {
                for unit in c.encode_utf16(&mut [0; 2]) {
                    out.push_str(&format!("\\u{unit:04x}"));
                }
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

impl Value {
    pub fn get(&self, key: &str) -> Option<&Value> {
        match self {
            Value::Obj(m) => m.iter().find(|m| m.0 == key).map(|m| &m.1),
            _ => None,
        }
    }

    pub fn write(&self, style: &Style) -> String {
        let mut out = String::new();
        self.put(style, 0, &mut out);
        out
    }

    fn put(&self, st: &Style, level: usize, out: &mut String) {
        let newline = |out: &mut String, level: usize| {
            if let Some(ind) = &st.indent {
                out.push('\n');
                (0..level).for_each(|_| out.push_str(ind));
            }
        };
        let (open, close, mut items): (char, char, Vec<(Option<&String>, &Value)>) = match self {
            Value::Null => return out.push_str("null"),
            Value::Bool(b) => return out.push_str(if *b { "true" } else { "false" }),
            Value::Num(n) => return out.push_str(n),
            Value::Str(s) => return quote(s, st.ascii, out),
            Value::Arr(a) => ('[', ']', a.iter().map(|v| (None, v)).collect()),
            Value::Obj(m) => ('{', '}', m.iter().map(|(k, v)| (Some(k), v)).collect()),
        };
        if st.sort_keys {
            items.sort_by_key(|i| i.0);
        }
        out.push(open);
        for (n, (key, v)) in items.iter().enumerate() {
            if n > 0 {
                out.push_str(st.comma);
            }
            newline(out, level + 1);
            if let Some(k) = key {
                quote(k, st.ascii, out);
                out.push_str(st.colon);
            }
            v.put(st, level + 1, out);
        }
        if !items.is_empty() {
            newline(out, level);
        }
        out.push(close);
    }
}
