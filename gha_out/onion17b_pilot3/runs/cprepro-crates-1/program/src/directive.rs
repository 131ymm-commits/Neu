use crate::diag::{FileRec, Loc};
use crate::lexer::{Lexer, Tok, K};
use crate::pp::{Cond, FileMeta, Macro, Pp, Src, eof_tok};
use std::rc::Rc;

impl Pp {
    fn drain_line(&mut self, what: &str) {
        let mut first = true;
        loop {
            let (t, _) = self.raw_next();
            if t.k == K::Eof {
                break;
            }
            if first {
                first = false;
                let _ = what;
                self.d.warn("extra-tokens", Some(t.loc()), &format!("extra tokens at end of #{} directive", what));
            }
        }
    }

    /// Read rest of directive tokens (without macro expansion).
    fn rest_raw(&mut self) -> Vec<Tok> {
        let mut v = Vec::new();
        loop {
            let (t, _) = self.raw_next();
            if t.k == K::Eof {
                break;
            }
            v.push(t);
        }
        v
    }

    pub fn handle_directive(&mut self, hash: Tok) {
        self.in_directive = true;
        let (name, _) = self.raw_next();
        if name.k == K::Eof {
            self.in_directive = false;
            return;
        }
        let n = name.text.to_string();
        let active = !self.skipping;
        match n.as_str() {
            "if" | "ifdef" | "ifndef" | "elif" | "else" | "endif" => {
                self.cond_directive(&n, &hash, &name);
            }
            _ if !active => {}
            "define" => self.do_define(&hash),
            "undef" => {
                let (t, _) = self.raw_next();
                if t.k != K::Ident {
                    self.d.error(Some(t.loc()), "macro names must be identifiers");
                } else {
                    self.macros.remove(&t.text);
                    self.drain_line("undef");
                }
            }
            "include" | "include_next" | "import" => self.do_include(&hash, &n),
            "line" => self.do_line(&hash),
            "error" | "warning" => {
                let toks = self.rest_raw();
                let msg = join_toks(&toks);
                if n == "error" {
                    self.d.error(Some(hash.loc()), &format!("#error {}", msg).replace("#error ", "").to_string().as_str());
                } else {
                    self.d.warn("cpp", Some(hash.loc()), &msg);
                }
            }
            "pragma" => self.do_pragma(&hash),
            "ident" | "sccs" | "assert" | "unassert" => {
                self.drain_line(&n);
            }
            _ => {
                if name.k == K::Num {
                    // GNU linemarker form
                    let mut t = name.clone();
                    t.line = hash.line;
                    self.do_line_from(&hash, name);
                    let _ = t;
                } else {
                    let loc = name.loc();
                    self.d.error(Some(loc), &format!("invalid preprocessing directive #{}", name.text));
                }
            }
        }
        // consume anything left
        loop {
            let (t, _) = self.raw_next();
            if t.k == K::Eof {
                break;
            }
        }
        self.in_directive = false;
    }

    fn cond_directive(&mut self, n: &str, hash: &Tok, name: &Tok) {
        let src_conds = self.srcs.last().map(|s| s.conds.len()).unwrap_or(0);
        match n {
            "if" | "ifdef" | "ifndef" => {
                let parent_skip = self.skipping;
                let mut val = false;
                if !parent_skip {
                    val = match n {
                        "if" => self.eval_if(name),
                        _ => {
                            let (t, _) = self.raw_next();
                            if t.k != K::Ident {
                                let msg = format!("no macro name given in #{} directive", n);
                                self.d.error(Some(t.loc()), &msg);
                                false
                            } else {
                                let d = self.is_defined(&t.text);
                                if n == "ifdef" { d } else { !d }
                            }
                        }
                    };
                }
                let take = !parent_skip && val;
                self.push_cond(Cond { was_skipping: parent_skip, found_true: take, found_else: false, loc: hash.loc(), kind: if n == "if" { "if" } else { n_static(n) } });
                self.skipping = parent_skip || !val;
                if n != "if" && !parent_skip {
                    self.drain_line(n);
                }
            }
            "elif" => {
                if src_conds == 0 {
                    self.d.error(Some(name.loc()), "#elif without #if");
                    return;
                }
                let (was, found, fe) = {
                    let c = self.srcs.last().unwrap().conds.last().unwrap();
                    (c.was_skipping, c.found_true, c.found_else)
                };
                if fe {
                    self.d.error(Some(name.loc()), "#elif after #else");
                }
                if was || found {
                    self.skipping = true;
                } else {
                    let v = self.eval_if(name);
                    self.skipping = !v;
                    if v {
                        self.srcs.last_mut().unwrap().conds.last_mut().unwrap().found_true = true;
                    }
                }
            }
            "else" => {
                if src_conds == 0 {
                    self.d.error(Some(name.loc()), "#else without #if");
                    return;
                }
                let c = self.srcs.last_mut().unwrap().conds.last_mut().unwrap();
                if c.found_else {
                    let l = name.loc();
                    self.d.error(Some(l), "#else after #else");
                }
                c.found_else = true;
                let was = c.was_skipping;
                let found = c.found_true;
                c.found_true = true;
                self.skipping = was || found;
                self.drain_line("else");
            }
            _ => {
                // endif
                if src_conds == 0 {
                    self.d.error(Some(name.loc()), "#endif without #if");
                    return;
                }
                let c = self.srcs.last_mut().unwrap().conds.pop().unwrap();
                self.skipping = c.was_skipping;
                self.drain_line("endif");
            }
        }
    }

    fn push_cond(&mut self, c: Cond) {
        if let Some(s) = self.srcs.last_mut() {
            s.conds.push(c);
        }
    }

    pub fn is_defined(&self, name: &str) -> bool {
        self.macros.contains_key(name)
    }

    /// Check end of stack: unterminated conditionals at end of file.
    pub fn check_conds(&mut self, conds: Vec<Cond>) {
        for c in conds.iter().rev() {
            let _ = c;
            self.d.error(Some(c.loc), &format!("unterminated {}", if c.kind == "if" { "#if".to_string() } else { format!("#{}", c.kind) }));
        }
    }

    fn do_define(&mut self, hash: &Tok) {
        let _ = hash;
        let (nt, _) = self.raw_next();
        if nt.k != K::Ident {
            if nt.k == K::Eof {
                self.d.error(Some(hash.loc()), "macro name missing");
            } else {
                self.d.error(Some(nt.loc()), "macro names must be identifiers");
            }
            return;
        }
        let name = nt.text.clone();
        if &*name == "defined" {
            self.d.error(Some(nt.loc()), "'defined' cannot be used as a macro name");
            return;
        }
        let mut params: Vec<Rc<str>> = Vec::new();
        let mut variadic = false;
        let mut func = false;
        let (mut t, _) = self.raw_next();
        if t.is("(") && !t.lead {
            func = true;
            loop {
                let (p, _) = self.raw_next();
                if p.is(")") && params.is_empty() {
                    break;
                }
                if p.is("...") {
                    variadic = true;
                    params.push(Rc::from("__VA_ARGS__"));
                    let (c, _) = self.raw_next();
                    if !c.is(")") {
                        self.d.error(Some(c.loc()), "missing ')' in macro parameter list");
                        return;
                    }
                    break;
                }
                if p.k != K::Ident {
                    self.d.error(Some(p.loc()), "expected parameter name, found \"".to_string().as_str());
                    return;
                }
                if params.iter().any(|q| *q == p.text) {
                    self.d.error(Some(p.loc()), &format!("duplicate macro parameter \"{}\"", p.text));
                    return;
                }
                params.push(p.text.clone());
                let (c, _) = self.raw_next();
                if c.is("...") {
                    variadic = true;
                    let (cl, _) = self.raw_next();
                    if !cl.is(")") {
                        self.d.error(Some(cl.loc()), "missing ')' in macro parameter list");
                        return;
                    }
                    break;
                }
                if c.is(")") {
                    break;
                }
                if !c.is(",") {
                    self.d.error(Some(c.loc()), "missing ')' in macro parameter list");
                    return;
                }
            }
            t = self.raw_next().0;
        }
        let mut body: Vec<Tok> = Vec::new();
        let mut first = true;
        while t.k != K::Eof {
            let mut tt = t.clone();
            tt.sol = false;
            if first {
                tt.lead = false;
                first = false;
            }
            body.push(tt);
            t = self.raw_next().0;
        }
        // validate # usage in function-like macros
        if func {
            for i in 0..body.len() {
                if body[i].is("#") {
                    let ok = i + 1 < body.len() && body[i + 1].k == K::Ident && params.contains(&body[i + 1].text);
                    if !ok {
                        self.d.error(Some(body[i].loc()), "'#' is not followed by a macro parameter");
                        return;
                    }
                }
            }
        }
        if !body.is_empty() && (body.first().unwrap().is("##") || body.last().unwrap().is("##")) {
            self.d.error(Some(body[0].loc()), "'##' cannot appear at either end of a macro expansion");
            return;
        }
        if &*name == "__VA_ARGS__" {
            self.d.pedantic("gnu-variadic", Some(nt.loc()), "__VA_ARGS__ can only appear in the expansion of a C99 variadic macro");
        }
        if variadic && self.d.enabled("variadic-macros") && false {
            // placeholder
        }
        if self.macros.contains_key(&name) {
            if let Some(old) = self.macros.get(&name) {
                if old.builtin.is_none() {
                    self.d.warn("macro-redefined", Some(nt.loc()), &format!("'{}' macro redefined", name));
                }
            }
        }
        if self.is_builtin_name(&name) {
            self.d.warn("builtin-macro-redefined", Some(nt.loc()), &format!("redefining builtin macro"));
        }
        self.macros.insert(name, Rc::new(Macro { func, params, variadic, body, builtin: None }));
    }

    fn is_builtin_name(&self, name: &str) -> bool {
        matches!(name, "__FILE__" | "__LINE__" | "__COUNTER__" | "__DATE__" | "__TIME__" | "__BASE_FILE__" | "__INCLUDE_LEVEL__" | "__FILE_NAME__")
    }

    fn do_line(&mut self, hash: &Tok) {
        let (t, _) = self.raw_next();
        self.do_line_from(hash, t);
    }

    fn do_line_from(&mut self, hash: &Tok, first: Tok) {
        // macro-expand the arguments
        let mut t = first;
        let mut toks = vec![];
        if t.k == K::Ident {
            self.pushback.push((t.clone(), false));
            t = self.get_tok();
        }
        toks.push(t);
        loop {
            let t2 = self.get_tok();
            if t2.k == K::Eof {
                break;
            }
            toks.push(t2);
        }
        let num = &toks[0];
        if num.k != K::Num || !num.text.chars().all(|c| c.is_ascii_digit()) {
            let msg = format!("\"{}\" after #line is not a positive integer", num.text);
            self.d.error(Some(num.loc()), &msg);
            return;
        }
        let n: u32 = num.text.parse().unwrap_or(0);
        let mut name: Option<Rc<str>> = None;
        if let Some(s) = toks.get(1) {
            if s.k != K::Str || !s.text.starts_with('"') {
                self.d.error(Some(s.loc()), &format!("invalid filename \"{}\"", s.text));
                return;
            }
            name = Some(Rc::from(&s.text[1..s.text.len() - 1]));
        }
        let fid = hash.file as usize;
        let cur_name = self.d.presumed(hash.loc()).0;
        let nm = name.unwrap_or(cur_name);
        self.d.files[fid].linemap.push((hash.line + 1, n, nm));
    }

    fn do_pragma(&mut self, hash: &Tok) {
        let toks = self.rest_raw();
        let _ = hash;
        let text = join_toks(&toks);
        let first = toks.first().map(|t| t.text.to_string()).unwrap_or_default();
        match first.as_str() {
            "once" => {
                let path = self.fmeta.last().map(|m| m.path.clone()).unwrap_or_default();
                self.once_files.insert(path);
            }
            "GCC" => {
                let second = toks.get(1).map(|t| t.text.to_string()).unwrap_or_default();
                match second.as_str() {
                    "poison" => {
                        for t in &toks[2..] {
                            if t.k == K::Ident {
                                self.poisoned.insert(t.text.to_string());
                                self.macros.remove(&t.text);
                            }
                        }
                    }
                    "warning" => {
                        let m = toks.get(2).map(|t| str_body(&t.text)).unwrap_or_default();
                        self.d.warn("Wpragma-messages", Some(hash.loc()), &m);
                    }
                    "error" => {
                        let m = toks.get(2).map(|t| str_body(&t.text)).unwrap_or_default();
                        self.d.error(Some(hash.loc()), &m);
                    }
                    _ => self.print_pragma(hash, &text),
                }
            }
            _ => self.print_pragma(hash, &text),
        }
    }

    fn print_pragma(&mut self, hash: &Tok, text: &str) {
        let _ = hash;
        if !self.at_bol {
            self.out.push(b'\n');
            self.cur_line += 1;
        }
        self.out.extend_from_slice(format!("#pragma {}\n", text).as_bytes());
        self.at_bol = true;
        self.cur_line = hash.line + 1;
        self.cur_line = hash.line + 1;
    }

    fn do_include(&mut self, hash: &Tok, kind: &str) {
        let (t, fl) = self.raw_next();
        let _ = fl;
        let (fname, angled, range) = if t.k == K::Str && t.text.starts_with('"') {
            (t.text[1..t.text.len() - 1].to_string(), false, t.text.len())
        } else if t.is("<") {
            let s = self.srcs.last_mut().unwrap().lex.read_angled();
            match s {
                Some(s) => {
                    let r = s.len() + 0;
                    (s[1..s.len() - 1].to_string(), true, r)
                }
                None => {
                    self.d.error(Some(t.loc()), "missing terminating > character");
                    return;
                }
            }
        } else {
            // macro-expanded form
            self.pushback.push((t.clone(), false));
            let toks = {
                let mut v = Vec::new();
                loop {
                    let x = self.get_tok();
                    if x.k == K::Eof {
                        break;
                    }
                    v.push(x);
                }
                v
            };
            if let Some(f) = toks.first() {
                if f.k == K::Str && f.text.starts_with('"') {
                    (f.text[1..f.text.len() - 1].to_string(), false, f.text.len())
                } else if f.is("<") {
                    let mut s = String::new();
                    for x in &toks[1..] {
                        if x.is(">") {
                            break;
                        }
                        if x.lead && !s.is_empty() {
                            s.push(' ');
                        }
                        s.push_str(&x.text);
                    }
                    let r = s.len() + 2;
                    (s, true, r)
                } else {
                    self.d.error(Some(hash.loc()), "#include expects \"FILENAME\" or <FILENAME>");
                    return;
                }
            } else {
                self.d.error(Some(hash.loc()), "#include expects \"FILENAME\" or <FILENAME>");
                return;
            }
        };
        if fname.is_empty() {
            self.d.error(Some(t.loc()), "empty filename in #include");
            return;
        }
        if kind == "import" {
            self.d.warn("deprecated", Some(hash.loc()), "#import is a deprecated GCC extension");
        }
        self.drain_line(kind);
        let _ = fl;
        self.push_include(hash, &fname, angled, kind == "include_next", kind == "import", range, t.loc());
    }

    fn push_include(&mut self, hash: &Tok, fname: &str, angled: bool, _next: bool, import: bool, range: usize, tl: Loc) {
        let cur = self.fmeta.len();
        let _ = cur;
        let mut cands: Vec<(String, bool)> = Vec::new();
        let cur_dir = self.srcs.last().map(|s| s.dir.clone()).unwrap_or_default();
        if !angled && !fname.starts_with('/') {
            cands.push((join(&cur_dir, fname), false));
        }
        for (d, sys) in self.incdirs.clone() {
            cands.push((join(&d, fname), sys));
        }
        if fname.starts_with('/') {
            cands = vec![(fname.to_string(), false)];
        }
        let mut found = None;
        for (p, sys) in cands {
            if let Ok(bytes) = std::fs::read(&p) {
                found = Some((p, sys, bytes));
                break;
            }
        }
        let (path, sys, bytes) = match found {
            Some(x) => x,
            None => {
                let msg = format!("{}: No such file or directory", fname);
                self.d.fatal_err_r(Some(tl), &msg, range);
                return;
            }
        };
        if self.srcs.len() > 200 {
            self.d.fatal_err(Some(hash.loc()), "#include nested depth 201 exceeds max recursion depth 200");
            return;
        }
        if self.once_files.contains(&path) {
            return;
        }
        if import {
            if self.once_files.contains(&path) {
                return;
            }
            self.once_files.insert(path.clone());
        }
        let fid = self.d.files.len() as u32;
        let dir = match path.rfind('/') {
            Some(i) => path[..i].to_string(),
            None => String::new(),
        };
        self.d.files.push(FileRec { name: Rc::from(path.as_str()), text: Rc::new(bytes.clone()), linemap: vec![] });
        let lex = Lexer::new(&bytes, fid, self.trig, &mut self.d);
        self.srcs.push(Src { lex, dir, conds: vec![], dir_idx: None });
        let parent_sys = self.fmeta.last().map(|f| f.system).unwrap_or(false);
        self.fmeta.push(FileMeta { depth: self.srcs.len() as u32 - 1, system: sys, path: path.clone() });
        if !self.quiet {
            let (pname, pl, pfid) = if hash.line == 0 {
                (Rc::from("<command-line>"), 0u32, None)
            } else {
                let (hn, hl) = self.d.presumed(hash.loc());
                self.move_to(hl, &hn);
                (hn, hl + 1, Some(hash.file))
            };
            self.enter_info.push((pname, pl, parent_sys, pfid));
            let flag = if sys { " 1 3" } else { " 1" };
            let name: Rc<str> = Rc::from(path.as_str());
            self.linemarker_pub(1, &name, flag);
            self.cur_name = name;
            self.cur_file = Some(fid);
            self.pending_leave = false;
        }
        if self.dump_h {
            let depth = self.srcs.len() - 1;
            self.d.out.extend_from_slice(format!("{} {}\n", ".".repeat(depth), path).as_bytes());
        }
    }

    /// Called when an included file ends.
    pub fn leave_include(&mut self) {
        let s = self.srcs.pop().unwrap();
        let conds = s.conds;
        self.check_conds(conds);
        self.fmeta.pop();
        self.skipping = false;
        if !self.quiet {
            if let Some((pname, pl, psys, pfid)) = self.enter_info.pop() {
                let flag = if psys { " 2 3" } else { " 2" };
                self.linemarker_pub(pl, &pname, flag);
                self.cur_name = pname;
                if let Some(f) = pfid {
                    self.cur_file = Some(f);
                }
            }
        }
        self.pending_leave = false;
    }
}

fn n_static(n: &str) -> &'static str {
    match n {
        "ifdef" => "ifdef",
        "ifndef" => "ifndef",
        _ => "if",
    }
}

pub fn join(dir: &str, f: &str) -> String {
    if dir.is_empty() {
        f.to_string()
    } else {
        format!("{}/{}", dir.trim_end_matches('/'), f)
    }
}

pub fn join_toks(toks: &[Tok]) -> String {
    let mut s = String::new();
    for (i, t) in toks.iter().enumerate() {
        if i > 0 && t.lead {
            s.push(' ');
        }
        s.push_str(&t.text);
    }
    s
}

fn str_body(t: &str) -> String {
    if t.len() >= 2 && t.starts_with('"') {
        t[1..t.len() - 1].to_string()
    } else {
        t.to_string()
    }
}
#[allow(dead_code)]
fn _unused() -> Tok { eof_tok() }

impl Pp {
    pub fn push_include_pub(&mut self, hash: &Tok, f: &str) {
        let tl = hash.loc();
        self.push_include(hash, f, false, false, false, 1, tl);
    }
}
