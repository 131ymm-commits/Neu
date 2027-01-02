// olsak format: "#d" header, colour definitions, ": rows"/": columns" sections.
use crate::parse::Input;
use crate::solve::Clue;

pub fn parse(lines: &[&str]) -> Option<Input> {
    let mut keys: Vec<char> = vec!['0'];
    let mut syms: Vec<char> = vec!['.'];
    let mut rows: Vec<Vec<Clue>> = Vec::new();
    let mut cols: Vec<Vec<Clue>> = Vec::new();
    let mut mode = 0;
    let mut in_defs = false;
    for l in lines {
        let t = l.trim();
        if t == "#d" {
            in_defs = true;
            continue;
        }
        if t == ": rows" {
            mode = 1;
            in_defs = false;
            continue;
        }
        if t == ": columns" {
            mode = 2;
            continue;
        }
        if t.is_empty() {
            if mode == 1 {
                rows.push(Vec::new());
            } else if mode == 2 {
                cols.push(Vec::new());
            }
            continue;
        }
        if mode == 0 {
            if in_defs {
                if let Some(pos) = l.find(':') {
                    let key = l[..pos].trim();
                    let sym = l[pos + 1..].trim_start().chars().next().unwrap_or('X');
                    if let Some(ch) = key.chars().next() {
                        if key.chars().count() == 1 && ch != '0' && !keys.contains(&ch) {
                            keys.push(ch);
                            syms.push(sym);
                        }
                    }
                }
            }
            continue;
        }
        let mut line_clues = Vec::new();
        for tok in t.split_whitespace() {
            let digits: String = tok.chars().take_while(|c| c.is_ascii_digit()).collect();
            let rest: String = tok.chars().skip(digits.len()).collect();
            let n: u32 = digits.parse().ok()?;
            let ch = rest.chars().next().unwrap_or('g');
            let idx = keys.iter().position(|&k| k == ch).unwrap_or(1);
            if n > 0 {
                line_clues.push((n, idx as u8));
            }
        }
        if mode == 1 {
            rows.push(line_clues);
        } else {
            cols.push(line_clues);
        }
    }
    Some(Input { rows, cols, colors: syms })
}
