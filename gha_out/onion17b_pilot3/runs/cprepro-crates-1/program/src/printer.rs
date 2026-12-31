use crate::lexer::{K, Lexer, Tok};
use crate::pp::Pp;
use std::rc::Rc;

fn needs_space(prev: &Tok, cur: &Tok) -> bool {
    if prev.k == K::Str || prev.k == K::Char || cur.k == K::Str || cur.k == K::Char {
        return false;
    }
    let mut text = prev.text.to_string();
    text.push_str(&cur.text);
    let mut dd = crate::diag::Diags::new(Default::default());
    dd.files.push(crate::diag::FileRec { name: Rc::from(""), text: Rc::new(Vec::new()), linemap: vec![] });
    let mut lx = Lexer::new(text.as_bytes(), 0, false, &mut dd);
    let t = lx.lex(&mut dd);
    if t.k == K::Eof {
        return true;
    }
    t.text.len() != prev.text.len()
}

impl Pp {
    /// Bring the output to line `hl` (named `name`) as clang does before a file change.
    pub fn move_to(&mut self, hl: u32, name: &Rc<str>) {
        if hl > self.cur_line && hl - self.cur_line < 8 {
            self.emit_newlines_to(hl);
        } else if hl != self.cur_line {
            self.linemarker(hl, name, "");
        } else if !self.at_bol {
            self.out.push(b'\n');
            self.at_bol = true;
        }
    }

    pub fn linemarker_pub(&mut self, line: u32, name: &Rc<str>, flag: &str) {
        self.linemarker(line, name, flag);
    }

    fn emit_newlines_to(&mut self, target: u32) {
        while self.cur_line < target {
            self.out.push(b'\n');
            self.cur_line += 1;
        }
        self.at_bol = true;
    }

    fn linemarker(&mut self, line: u32, name: &str, flag: &str) {
        if !self.at_bol {
            self.out.push(b'\n');
            self.at_bol = true;
        }
        let esc = name.replace('\\', "\\\\").replace('"', "\\\"");
        self.out.extend_from_slice(format!("# {} \"{}\"{}\n", line, esc, flag).as_bytes());
        self.cur_line = line;
        self.at_bol = true;
    }

    pub fn print_tok(&mut self, t: &Tok) {
        let (name, pl) = self.d.presumed(t.loc());
        if *name != *self.cur_name || self.pending_leave {
            let flag = if self.pending_leave {
                " 2"
            } else if self.cur_file.is_some() && self.cur_file != Some(t.file) && self.d.files.len() > t.file as usize && self.is_entering(t.file) {
                " 1"
            } else {
                ""
            };
            self.linemarker(pl, &name, flag);
            self.cur_name = name.clone();
            self.cur_file = Some(t.file);
            self.pending_leave = false;
        } else if pl != self.cur_line {
            if pl > self.cur_line && pl - self.cur_line < 8 {
                self.emit_newlines_to(pl);
                self.at_bol = true;
                self.nl_pending = true;
            } else {
                self.linemarker(pl, &name, "");
            }
        }
        if self.at_bol {
            if t.col > 1 && (t.sol || self.nl_pending) {
                for _ in 1..t.col {
                    self.out.push(b' ');
                }
            }
        } else {
            let sp = match &self.prev {
                Some(p) => t.lead || needs_space(p, t),
                None => t.lead,
            };
            if sp {
                self.out.push(b' ');
            }
        }
        self.nl_pending = false;
        self.out.extend_from_slice(t.text.as_bytes());
        self.at_bol = false;
        self.prev = Some(t.clone());
    }

    fn is_entering(&self, file: u32) -> bool {
        // a file id larger than the one currently printed is a newly entered file
        match self.cur_file {
            Some(c) => file > c,
            None => true,
        }
    }

    /// Main loop: preprocess the whole main source and print it.
    pub fn run_print(&mut self) {
        loop {
            let t = self.get_tok();
            if t.k == K::Eof {
                break;
            }
            self.print_tok(&t);
        }
        if !self.at_bol {
            self.out.push(b'\n');
        }
    }
}
