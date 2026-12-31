use std::collections::HashSet;
use std::io::Write;
use std::rc::Rc;

#[derive(Clone, Default)]
pub struct Opts {
    pub pedantic: bool,
    pub pedantic_errors: bool,
    pub werror_all: bool,
    pub werror: HashSet<String>,
    pub wall: bool,
    pub wexplicit: HashSet<String>,
    pub wno: HashSet<String>,
    pub std: String,
}

#[derive(Clone, Copy, Debug)]
pub struct Loc {
    pub file: u32,
    pub line: u32,
    pub col: u32,
}

pub struct FileRec {
    pub name: Rc<str>,
    pub text: Rc<Vec<u8>>,
    /// (phys_line_from, presumed_line_at_from, presumed name)
    pub linemap: Vec<(u32, u32, Rc<str>)>,
}

pub struct Diags {
    pub opts: Opts,
    pub files: Vec<FileRec>,
    pub nerrors: u32,
    pub fatal: bool,
    pub out: Vec<u8>,
}

fn default_on(flag: &str) -> bool {
    matches!(
        flag,
        "Wcpp" | "Wtrigraphs" | "Wnull-character" | "Wbackslash-newline-escape"
            | "Wmacro-redefined" | "Wnormalized=" | "Winvalid-pp-token" | "Wdeprecated-declarations"
            | "Wgnu-include-next" | "Wnewline-eof" | "Wunknown-warning-option"
    )
}

fn in_pedantic_group(flag: &str) -> bool {
    matches!(
        flag,
        "Wpedantic" | "Wvariadic-macros" | "Wendif-labels" | "Wgnu-zero-variadic-macro-arguments"
            | "Wcomma" | "Wextra-tokens" | "Wc11-extensions" | "Wc99-extensions" | "Wgnu-line-marker"
            | "Wgnu-folding-constant" | "Wexpansion-to-defined" | "Wdollar-in-identifier-extension"
            | "Wgnu-empty-struct" | "Wkeyword-macro" | "Wgnu-zero-line-directive"
            | "Wunicode" | "Wu-ucn" | "Wgnu" | "Wlanguage-extension-token" | "Wreserved-id-macro"
    )
}

impl Diags {
    pub fn new(opts: Opts) -> Self {
        Diags { opts, files: Vec::new(), nerrors: 0, fatal: false, out: Vec::new() }
    }

    /// Whether warning `flag` (without leading -W) is enabled.
    pub fn enabled(&self, flag: &str) -> bool {
        let key = format!("W{}", flag);
        let o = &self.opts;
        if o.wno.contains(flag) || o.wno.contains(&key) {
            return false;
        }
        if o.wexplicit.contains(flag) || o.wexplicit.contains(&key) {
            return true;
        }
        if default_on(&key) {
            return true;
        }
        if in_pedantic_group(&key) && o.pedantic {
            return true;
        }
        if o.wall && matches!(key.as_str(), "Wmost" | "Wunused-macros" | "Wmissing-include-dirs" | "Wdeprecated" | "Wvariadic-macros" | "Wundef") {
            return key != "Wundef" || true;
        }
        false
    }

    pub fn presumed(&self, loc: Loc) -> (Rc<str>, u32) {
        let f = &self.files[loc.file as usize];
        let mut best: Option<&(u32, u32, Rc<str>)> = None;
        for e in &f.linemap {
            if e.0 <= loc.line {
                best = Some(e);
            }
        }
        match best {
            Some((from, pl, name)) => (name.clone(), pl + (loc.line - from)),
            None => (f.name.clone(), loc.line),
        }
    }

    pub fn line_text(&self, loc: Loc) -> String {
        let f = &self.files[loc.file as usize];
        let t = &f.text;
        let mut ln = 1u32;
        let mut s = 0usize;
        for (i, &b) in t.iter().enumerate() {
            if ln == loc.line {
                s = i;
                break;
            }
            if b == b'\n' {
                ln += 1;
                if ln == loc.line {
                    s = i + 1;
                }
            }
        }
        if ln != loc.line {
            return String::new();
        }
        let mut e = s;
        while e < t.len() && t[e] != b'\n' {
            e += 1;
        }
        String::from_utf8_lossy(&t[s..e]).trim_end_matches('\r').to_string()
    }

    /// Emit one diagnostic. kind: "error", "warning", "fatal error".
    /// flag: warning flag name without -W (None for plain errors).
    pub fn emit(&mut self, kind: &str, loc: Option<Loc>, msg: &str, flag: Option<&str>, range: usize) {
        let mut kind = kind.to_string();
        let mut suffix = String::new();
        if let Some(f) = flag {
            let werr = self.opts.werror_all || self.opts.werror.contains(f) || self.opts.werror.contains(&format!("W{}", f));
            if kind == "warning" && werr {
                kind = "error".into();
                suffix = format!(" [-Werror,-W{}]", f);
            } else {
                suffix = format!(" [-W{}]", f);
            }
        }
        if kind == "error" {
            self.nerrors += 1;
        }
        let mut s = String::new();
        match loc {
            Some(l) => {
                let (name, pl) = self.presumed(l);
                s += &format!("{}:{}:{}: {}: {}{}\n", name, pl, l.col, kind, msg, suffix);
                let text = self.line_text(l);
                let gutter = format!("{:>5} | ", l.line);
                s += &format!("{}{}\n", gutter, text);
                let mut caret = String::new();
                let chars: Vec<char> = text.chars().collect();
                let col = (l.col as usize).saturating_sub(1);
                for i in 0..col {
                    caret.push(if chars.get(i) == Some(&'\t') { '\t' } else { ' ' });
                }
                caret.push('^');
                for _ in 1..range.max(1) {
                    caret.push('~');
                }
                s += &format!("      | {}\n", caret);
            }
            None => {
                s += &format!("{}: {}{}\n", kind, msg, suffix);
            }
        }
        self.out.extend_from_slice(s.as_bytes());
        if kind == "fatal error" {
            self.fatal = true;
        }
    }

    pub fn error(&mut self, loc: Option<Loc>, msg: &str) {
        self.emit("error", loc, msg, None, 1);
    }
    pub fn error_r(&mut self, loc: Option<Loc>, msg: &str, range: usize) {
        self.emit("error", loc, msg, None, range);
    }
    pub fn fatal_err(&mut self, loc: Option<Loc>, msg: &str) {
        self.emit("fatal error", loc, msg, None, 1);
        self.out.extend_from_slice(b"compilation terminated.\n");
        self.fatal = true;
    }
    /// Warning under flag; returns true if printed.
    pub fn warn(&mut self, flag: &str, loc: Option<Loc>, msg: &str) {
        self.warn_r(flag, loc, msg, 1);
    }
    pub fn warn_r(&mut self, flag: &str, loc: Option<Loc>, msg: &str, range: usize) {
        if !self.enabled(flag) {
            return;
        }
        self.emit("warning", loc, msg, Some(flag), range);
    }
    /// Pedantic extension diagnostic: warning under -Wpedantic, error under -pedantic-errors.
    pub fn pedantic(&mut self, flag: &str, loc: Option<Loc>, msg: &str) {
        if self.opts.pedantic_errors {
            self.emit("error", loc, msg, Some(flag), 1);
            return;
        }
        if self.opts.pedantic || self.enabled(flag) {
            self.emit("warning", loc, msg, Some(flag), 1);
        }
    }

    pub fn fatal_err_r(&mut self, loc: Option<Loc>, msg: &str, range: usize) {
        self.emit("fatal error", loc, msg, None, range);
        self.out.extend_from_slice(b"compilation terminated.\n");
        self.fatal = true;
    }

    pub fn flush(&mut self) {
        let mut e = std::io::stderr();
        let _ = e.write_all(&self.out);
        let _ = e.flush();
        self.out.clear();
    }
}
