use std::rc::Rc;

pub const PREV_WHITE: u16 = 1;
pub const NO_EXPAND: u16 = 2;
pub const PASTE_LEFT: u16 = 4;
pub const BOL: u16 = 8;
pub const STRINGIFY: u16 = 16;
pub const DIGRAPH: u16 = 32;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum K {
    Name,
    Number,
    Char,
    Str,
    Header,
    Punct,
    Other,
    Param,
    Padding,
    Eof,
}

#[derive(Clone, Debug)]
pub struct Tok {
    pub kind: K,
    pub flags: u16,
    pub text: Rc<[u8]>,
    pub line: u32,
    pub col: u32,
    pub file: u32,
    pub arg: u32,
    pub src: Option<Rc<Tok>>,
}

impl Tok {
    pub fn new(kind: K, text: &[u8]) -> Tok {
        Tok { kind, flags: 0, text: Rc::from(text), line: 0, col: 0, file: 0, arg: 0, src: None }
    }
    pub fn padding(src: Option<Rc<Tok>>) -> Tok {
        Tok { kind: K::Padding, flags: 0, text: Rc::from(&b""[..]), line: 0, col: 0, file: 0, arg: 0, src }
    }
    pub fn eof() -> Tok {
        Tok::new(K::Eof, b"")
    }
    pub fn is(&self, s: &str) -> bool {
        self.kind == K::Punct && &*self.text == s.as_bytes()
    }
    pub fn is_name(&self, s: &str) -> bool {
        self.kind == K::Name && &*self.text == s.as_bytes()
    }
    pub fn has(&self, f: u16) -> bool {
        self.flags & f != 0
    }
}

/// Canonical punctuator spelling (digraphs mapped to their standard form).
pub fn canon(t: &Tok) -> &[u8] {
    if t.flags & DIGRAPH == 0 {
        return &t.text;
    }
    match &*t.text {
        b"<:" => b"[",
        b":>" => b"]",
        b"<%" => b"{",
        b"%>" => b"}",
        b"%:" => b"#",
        b"%:%:" => b"##",
        _ => &t.text,
    }
}
