use crate::diag::{Diags, Loc, Opts};
use crate::lexer::{Lexer, Tok, K};
use std::collections::{HashMap, HashSet};
use std::rc::Rc;

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Builtin {
    File,
    BaseFile,
    FileName,
    Line,
    Counter,
    IncLevel,
    Date,
    Time,
    HasInclude,
    HasIncludeNext,
}

pub struct Macro {
    pub func: bool,
    pub params: Vec<Rc<str>>,
    pub variadic: bool,
    pub body: Vec<Tok>,
    pub builtin: Option<Builtin>,
}

pub struct Cond {
    pub was_skipping: bool,
    pub found_true: bool,
    pub found_else: bool,
    pub loc: Loc,
    pub kind: &'static str,
}

pub struct Src {
    pub lex: Lexer,
    pub dir: String,
    pub conds: Vec<Cond>,
    pub dir_idx: Option<usize>,
}

pub struct Ctx {
    pub toks: Vec<Tok>,
    pub pos: usize,
    pub mac: Option<Rc<str>>,
}

pub struct FileMeta {
    pub depth: u32,
    pub system: bool,
    pub path: String,
}

pub struct Pp {
    pub d: Diags,
    pub macros: HashMap<Rc<str>, Rc<Macro>>,
    pub srcs: Vec<Src>,
    pub ctxs: Vec<Ctx>,
    pub pushback: Vec<(Tok, bool)>,
    pub in_directive: bool,
    pub skipping: bool,
    pub counter: u32,
    pub incdirs: Vec<(String, bool)>,
    pub once_files: HashSet<String>,
    pub poisoned: HashSet<String>,
    pub fmeta: Vec<FileMeta>,
    pub main_name: String,
    pub std_version: Option<&'static str>,
    pub strict_ansi: bool,
    pub c89: bool,
    pub dump_h: bool,
    pub keep_comments: bool,
    pub keep_dir_comments: bool,
    pub pushed: HashMap<String, Vec<Option<Rc<Macro>>>>,
    pub date_time: (String, String),
    // printer state
    pub out: Vec<u8>,
    pub cur_file: Option<u32>,
    pub cur_name: Rc<str>,
    pub cur_line: u32,
    pub at_bol: bool,
    pub prev: Option<Tok>,
    pub pending_leave: bool,
    pub trig: bool,
    pub space_next: bool,
    pub nl_pending: bool,
    pub expand_depth: u32,
    pub quiet: bool,
    pub enter_info: Vec<(Rc<str>, u32, bool, Option<u32>)>,
}

pub fn eof_tok() -> Tok {
    let mut t = Tok::mk(K::Eof, "");
    t.sol = true;
    t
}

impl Pp {
    pub fn new(opts: Opts) -> Pp {
        let mut d = Diags::new(opts);
        d.files.push(crate::diag::FileRec { name: Rc::from("<built-in>"), text: Rc::new(Vec::new()), linemap: vec![] });
        Pp {
            d,
            macros: HashMap::new(),
            srcs: Vec::new(),
            ctxs: Vec::new(),
            pushback: Vec::new(),
            in_directive: false,
            skipping: false,
            counter: 0,
            incdirs: Vec::new(),
            once_files: HashSet::new(),
            poisoned: HashSet::new(),
            fmeta: vec![FileMeta { depth: 0, system: false, path: "<built-in>".into() }],
            main_name: String::new(),
            std_version: Some("201710L"),
            strict_ansi: false,
            c89: false,
            dump_h: false,
            keep_comments: false,
            keep_dir_comments: false,
            pushed: HashMap::new(),
            date_time: (String::new(), String::new()),
            out: Vec::new(),
            cur_file: None,
            cur_name: Rc::from(""),
            cur_line: 0,
            at_bol: true,
            prev: None,
            pending_leave: false,
            trig: false,
            space_next: false,
            nl_pending: false,
            expand_depth: 0,
            quiet: false,
            enter_info: Vec::new(),
        }
    }

    /// Raw token from the top context / lexer. Returns (token, from_lexer).
    /// In directive mode, a token at start of line ends the directive (returns Eof).
    pub fn raw_next(&mut self) -> (Tok, bool) {
        loop {
            let (t, fl) = if let Some(p) = self.pushback.pop() {
                p
            } else if let Some(c) = self.ctxs.last_mut() {
                if c.pos < c.toks.len() {
                    c.pos += 1;
                    (c.toks[c.pos - 1].clone(), false)
                } else {
                    let c = self.ctxs.pop().unwrap();
                    if c.mac.is_some() && self.expand_depth > 0 {
                        self.space_next = true;
                    }
                    continue;
                }
            } else {
                let src = self.srcs.last_mut().expect("no source");
                let t = src.lex.lex(&mut self.d);
                if t.k == K::Eof {
                    if self.in_directive {
                        return (eof_tok(), false);
                    }
                    if self.srcs.len() > 1 {
                        self.leave_include();
                        continue;
                    }
                    return (t, false);
                }
                (t, true)
            };
            if self.in_directive && t.sol && fl {
                self.pushback.push((t, fl));
                return (eof_tok(), false);
            }
            if t.k == K::Eof && self.in_directive {
                return (t, false);
            }
            let mut t = t;
            if t.k == K::Eof {
                self.space_next = false;
            } else if self.space_next {
                self.space_next = false;
                t.lead = true;
            }
            return (t, fl);
        }
    }

    pub fn disabled(&self, name: &str) -> bool {
        self.ctxs.iter().any(|c| c.mac.as_deref() == Some(name))
    }

    /// Macro-expanding token read.
    pub fn get_tok(&mut self) -> Tok {
        loop {
            let (t, fl) = self.raw_next();
            if fl && t.sol && (t.is("#") || t.is("%:")) && !self.in_directive {
                self.handle_directive(t);
                continue;
            }
            if self.skipping && t.k != K::Eof {
                continue;
            }
            if t.k == K::Ident {
                if self.poisoned.contains(&*t.text) && !self.in_directive_pragma() {
                    self.d.error(Some(t.loc()), &format!("attempt to use poisoned \"{}\"", t.text));
                }
                if t.noexp {
                    return t;
                }
                if let Some(m) = self.macros.get(&t.text).cloned() {
                    if self.disabled(&t.text) {
                        let mut t = t;
                        t.noexp = true;
                        return t;
                    }
                    if let Some(b) = m.builtin {
                        if let Some(nt) = self.builtin_tok(b, &t) {
                            return nt;
                        }
                        continue;
                    }
                    if !m.func {
                        let toks = self.subst_object(&m, &t);
                        self.ctxs.push(Ctx { toks, pos: 0, mac: Some(t.text.clone()) });
                        continue;
                    }
                    // function-like: need '('
                    let (n, nfl) = self.raw_next();
                    if !n.is("(") {
                        self.pushback.push((n, nfl));
                        return t;
                    }
                    let args = match self.collect_args(&t, &m) {
                        Some(a) => a,
                        None => continue,
                    };
                    let toks = self.subst_func(&m, &t, args);
                    self.ctxs.push(Ctx { toks, pos: 0, mac: Some(t.text.clone()) });
                    continue;
                }
            }
            return t;
        }
    }

    fn in_directive_pragma(&self) -> bool {
        false
    }

    /// Read a complete macro argument list after '('. None on error (already reported).
    fn collect_args(&mut self, name: &Tok, m: &Macro) -> Option<Vec<Vec<Tok>>> {
        let mut args: Vec<Vec<Tok>> = vec![Vec::new()];
        let mut depth = 0;
        loop {
            let (t, _) = self.raw_next();
            if t.k == K::Eof {
                self.d.error(Some(name.loc()), &format!("unterminated argument list invoking macro \"{}\"", name.text));
                return None;
            }
            if t.k == K::Punct {
                match &*t.text {
                    "(" => depth += 1,
                    ")" => {
                        if depth == 0 {
                            break;
                        }
                        depth -= 1;
                    }
                    "," if depth == 0 => {
                        let idx = args.len() - 1;
                        if !(m.variadic && idx + 1 >= m.params.len()) {
                            args.push(Vec::new());
                            continue;
                        }
                    }
                    _ => {}
                }
            }
            args.last_mut().unwrap().push(t);
        }
        let np = m.params.len();
        let na = args.len();
        if np == 0 && na == 1 && args[0].is_empty() {
            return Some(vec![]);
        }
        if (!m.variadic && na != np) || (m.variadic && na < np - 1) {
            if na > np {
                self.d.error(Some(name.loc()), &format!("macro \"{}\" passed {} arguments, but takes just {}", name.text, na, np));
            } else {
                self.d.error(Some(name.loc()), &format!("macro \"{}\" requires {} arguments, but only {} given", name.text, np, na));
            }
            return None;
        }
        if m.variadic && na == np - 1 {
            args.push(Vec::new());
        }
        Some(args)
    }

    /// Fully macro-expand a token list (argument pre-expansion).
    pub fn expand_list(&mut self, toks: &[Tok]) -> Vec<Tok> {
        let base = self.ctxs.len();
        let mut v = toks.to_vec();
        let mut e = eof_tok();
        e.file = toks.first().map(|t| t.file).unwrap_or(0);
        v.push(e);
        self.ctxs.push(Ctx { toks: v, pos: 0, mac: None });
        let saved = std::mem::take(&mut self.pushback);
        let mut out = Vec::new();
        self.expand_depth += 1;
        loop {
            let t = self.get_tok();
            if t.k == K::Eof {
                break;
            }
            out.push(t);
        }
        self.expand_depth -= 1;
        self.pushback = saved;
        self.ctxs.truncate(base);
        out
    }

    fn set_expansion_flags(&self, toks: &mut Vec<Tok>, name: &Tok) {
        for (i, t) in toks.iter_mut().enumerate() {
            t.file = name.file;
            t.line = name.line;
            t.col = name.col;
            t.sol = i == 0 && name.sol;
        }
        if let Some(f) = toks.first_mut() {
            f.lead = name.lead;
        }
    }

    fn subst_object(&mut self, m: &Macro, name: &Tok) -> Vec<Tok> {
        let mut toks = self.paste_all(m, &[], &HashMap::new(), true);
        self.set_expansion_flags(&mut toks, name);
        toks
    }

    fn subst_func(&mut self, m: &Macro, name: &Tok, args: Vec<Vec<Tok>>) -> Vec<Tok> {
        let mut map: HashMap<Rc<str>, usize> = HashMap::new();
        for (i, p) in m.params.iter().enumerate() {
            map.insert(p.clone(), i);
        }
        let mut toks = self.paste_all(m, &args, &map, false);
        self.set_expansion_flags(&mut toks, name);
        toks
    }

    fn param_index(m: &Macro, map: &HashMap<Rc<str>, usize>, t: &Tok) -> Option<usize> {
        if t.k == K::Ident && !m.params.is_empty() {
            map.get(&t.text).copied()
        } else {
            None
        }
    }

    /// Build the replacement list, handling # and ## and argument substitution.
    fn paste_all(&mut self, m: &Macro, args: &[Vec<Tok>], map: &HashMap<Rc<str>, usize>, object: bool) -> Vec<Tok> {
        let body = &m.body;
        let mut res: Vec<Tok> = Vec::new();
        let mut expanded_cache: HashMap<usize, Vec<Tok>> = HashMap::new();
        let mut i = 0;
        let mut after_paste = false;
        while i < body.len() {
            let t = &body[i];
            if !object && t.is("#") && i + 1 < body.len() {
                if let Some(pi) = Self::param_index(m, map, &body[i + 1]) {
                    let s = stringify(args.get(pi).map(|v| v.as_slice()).unwrap_or(&[]));
                    let mut st = Tok::mk(K::Str, &s);
                    st.lead = t.lead;
                    res.push(st);
                    i += 2;
                    after_paste = false;
                    continue;
                }
            }
            if t.is("##") && !object || (object && t.is("##")) {
                // paste with the next operand
                let mut rhs: Vec<Tok> = Vec::new();
                if i + 1 < body.len() {
                    let nt = &body[i + 1];
                    if let Some(pi) = if object { None } else { Self::param_index(m, map, nt) } {
                        rhs = args.get(pi).cloned().unwrap_or_default();
                    } else {
                        rhs.push(nt.clone());
                    }
                }
                i += 2;
                let lhs = res.pop();
                let mut rest = rhs;
                let first = if rest.is_empty() { None } else { Some(rest.remove(0)) };
                match (lhs, first) {
                    (Some(l), Some(r)) if l.k != K::Placemarker && r.k != K::Placemarker => {
                        let p = self.paste(&l, &r);
                        res.extend(p);
                    }
                    (Some(l), Some(r)) => {
                        if l.k != K::Placemarker {
                            res.push(l);
                        }
                        if r.k != K::Placemarker {
                            res.push(r);
                        }
                    }
                    (Some(l), None) => {
                        if l.k != K::Placemarker {
                            res.push(l);
                        }
                    }
                    (None, Some(r)) => {
                        if r.k != K::Placemarker {
                            res.push(r);
                        }
                    }
                    (None, None) => {}
                }
                res.extend(rest);
                after_paste = true;
                continue;
            }
            if let Some(pi) = Self::param_index(m, map, t) {
                let next_is_paste = i + 1 < body.len() && body[i + 1].is("##");
                let raw = after_paste || next_is_paste;
                let arg = args.get(pi).cloned().unwrap_or_default();
                if raw {
                    if arg.is_empty() {
                        res.push(Tok::mk(K::Placemarker, ""));
                    } else {
                        let mut arg = arg;
                        arg[0].lead = t.lead;
                        res.extend(arg);
                    }
                } else {
                    if !expanded_cache.contains_key(&pi) {
                        let e = self.expand_list(&arg);
                        expanded_cache.insert(pi, e);
                    }
                    let e = expanded_cache[&pi].clone();
                    if e.is_empty() {
                        // keep spacing info of the parameter
                    }
                    let mut e = e;
                    if let Some(f) = e.first_mut() {
                        f.lead = t.lead;
                    }
                    res.extend(e);
                }
                i += 1;
                after_paste = false;
                continue;
            }
            let mut tt = t.clone();
            if res.is_empty() || after_paste && false {
                tt.lead = t.lead;
            }
            res.push(tt);
            i += 1;
            after_paste = false;
        }
        res.retain(|t| t.k != K::Placemarker);
        res
    }

    /// Paste two tokens into one; on failure report and return both.
    pub fn paste(&mut self, l: &Tok, r: &Tok) -> Vec<Tok> {
        let text = format!("{}{}", l.text, r.text);
        if let Some(mut t) = lex_single(&text) {
            t.file = l.file;
            t.line = l.line;
            t.col = l.col;
            t.lead = l.lead;
            t.sol = false;
            return vec![t];
        }
        let msg = format!("pasting \"{}\" and \"{}\" does not give a valid preprocessing token", l.text, r.text);
        self.d.error(Some(l.loc()), &msg);
        vec![l.clone(), r.clone()]
    }

    fn builtin_tok(&mut self, b: Builtin, name: &Tok) -> Option<Tok> {
        let mut t = match b {
            Builtin::Line => {
                let line = self.cur_presumed_line(name);
                Tok::mk(K::Num, &line.to_string())
            }
            Builtin::File | Builtin::FileName | Builtin::BaseFile => {
                let s = match b {
                    Builtin::BaseFile => self.main_name.clone(),
                    _ => {
                        let (n, _) = self.d.presumed(name.loc());
                        n.to_string()
                    }
                };
                let s = if b == Builtin::FileName { s.rsplit('/').next().unwrap_or("").to_string() } else { s };
                let esc = s.replace('\\', "\\\\").replace('"', "\\\"");
                Tok::mk(K::Str, &format!("\"{}\"", esc))
            }
            Builtin::Counter => {
                let c = self.counter;
                self.counter += 1;
                Tok::mk(K::Num, &c.to_string())
            }
            Builtin::IncLevel => {
                let lvl = self.srcs.len().saturating_sub(1);
                Tok::mk(K::Num, &lvl.to_string())
            }
            Builtin::Date => Tok::mk(K::Str, &format!("\"{}\"", self.date_time.0)),
            Builtin::Time => Tok::mk(K::Str, &format!("\"{}\"", self.date_time.1)),
            Builtin::HasInclude | Builtin::HasIncludeNext => {
                self.d.error(Some(name.loc()), &format!("\"{}\" can only be used inside a preprocessor conditional", name.text));
                return None;
            }
        };
        t.file = name.file;
        t.line = name.line;
        t.col = name.col;
        t.lead = name.lead;
        t.sol = name.sol;
        Some(t)
    }

    pub fn cur_presumed_line(&self, name: &Tok) -> u32 {
        self.d.presumed(name.loc()).1
    }
}

/// Spell a token sequence as a string literal (for # operator).
pub fn stringify(toks: &[Tok]) -> String {
    let mut s = String::from("\"");
    for (i, t) in toks.iter().enumerate() {
        if i > 0 && t.lead {
            s.push(' ');
        }
        if t.k == K::Str || t.k == K::Char {
            for ch in t.text.chars() {
                if ch == '"' || ch == '\\' {
                    s.push('\\');
                }
                s.push(ch);
            }
        } else {
            s.push_str(&t.text);
        }
    }
    s.push('"');
    s
}

/// Lex text that must form exactly one token.
pub fn lex_single(text: &str) -> Option<Tok> {
    let mut dd = Diags::new(Opts::default());
    dd.files.push(crate::diag::FileRec { name: Rc::from(""), text: Rc::new(Vec::new()), linemap: vec![] });
    let mut lx = Lexer::new(text.as_bytes(), 0, false, &mut dd);
    let t = lx.lex(&mut dd);
    if t.k == K::Eof || lx.pos != lx.chars.len() - 1 {
        return None;
    }
    if t.k == K::Other && !text.is_empty() && t.text.len() != text.len() {
        return None;
    }
    if t.k == K::Other && t.text.len() == 1 && text.len() == 1 {
        return None;
    }
    if t.k == K::Other {
        return None;
    }
    Some(t)
}
