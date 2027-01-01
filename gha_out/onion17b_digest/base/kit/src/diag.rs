//! Take it when: a compiler, linter or interpreter reports `line:column` for byte offsets, with gcc-style source carets.
//! Call: `let m = diag::LineMap::new(src)`; `m.position(off) -> (line, col)`; `m.column(off)` (display); `m.text(line)`; `m.snippet(off, len) -> String`.
//! Promises: lines and columns from 1; `position` counts characters, `column` counts tabs to the next multiple of 8 (gcc's
//!   number); `\r\n` ends a line too; `snippet` is gcc's two lines `    3 | text` / `      |     ^~~`, tabs expanded, the
//!   underline cut at the end of the line and at least one `^`; an offset past the end is the end.
//! Does not promise: double width of East Asian characters, ranges over several lines, labels, colour, the message line itself.
//! Example:
//!   let m = kit::diag::LineMap::new("a\n  bad x\n");
//!   assert_eq!((m.position(4), m.snippet(4, 3)), ((2, 3), "    2 |   bad x\n      |   ^~~\n".to_string()));
//! From: gcc's default text diagnostics.
//! Checked: `gcc -fsyntax-only` positions and snippets on generated lines with tabs, UTF-8 and names of many lengths.

pub struct LineMap<'a> {
    src: &'a str,
    /// byte offset of each line
    starts: Vec<usize>,
}

impl<'a> LineMap<'a> {
    pub fn new(src: &'a str) -> LineMap<'a> {
        let starts = std::iter::once(0).chain(src.match_indices('\n').map(|m| m.0 + 1)).collect();
        LineMap { src, starts }
    }

    /// line number and the part of that line before `off`
    fn split(&self, off: usize) -> (usize, &'a str) {
        let off = self.src.floor_char_boundary(off);
        let line = self.starts.partition_point(|&s| s <= off);
        (line, &self.src[self.starts[line - 1]..off])
    }

    pub fn position(&self, off: usize) -> (usize, usize) {
        let (line, before) = self.split(off);
        (line, 1 + before.chars().count())
    }

    pub fn column(&self, off: usize) -> usize {
        1 + expand(self.split(off).1).chars().count()
    }

    /// line `n` without its end; empty when there is none
    pub fn text(&self, n: usize) -> &'a str {
        let Some(&start) = n.checked_sub(1).and_then(|i| self.starts.get(i)) else { return "" };
        let line = self.src[start..].split('\n').next().unwrap_or("");
        line.strip_suffix('\r').unwrap_or(line)
    }

    pub fn snippet(&self, off: usize, len: usize) -> String {
        let (line, before) = self.split(off);
        let text = expand(self.text(line));
        let col = expand(before).chars().count();
        let end = self.src.floor_char_boundary(off.saturating_add(len));
        let (last, upto) = self.split(end);
        let stop = if last == line { expand(upto).chars().count() } else { text.chars().count() };
        let width = stop.saturating_sub(col).max(1);
        format!("{line:>5} | {text}\n      | {:col$}^{}\n", "", "~".repeat(width - 1))
    }
}

fn expand(s: &str) -> String {
    let mut out = String::new();
    let mut col = 0;
    for c in s.chars() {
        if c == '\t' {
            let n = 8 - col % 8;
            out.extend(std::iter::repeat_n(' ', n));
            col += n;
        } else {
            out.push(c);
            col += 1;
        }
    }
    out
}
