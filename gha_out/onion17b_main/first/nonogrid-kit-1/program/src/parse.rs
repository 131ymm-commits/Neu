// Input format detection and parsing. Each parser returns
// (row clues, column clues, colour letters per colour index).
use crate::solve::Clue;

pub struct Input {
    pub rows: Vec<Vec<Clue>>,
    pub cols: Vec<Vec<Clue>>,
    pub colors: Vec<char>, // colour index -> clue letter (index 0 = white)
}

fn nums(s: &str) -> Vec<Clue> {
    s.split(|c: char| c == ',' || c.is_whitespace())
        .filter(|t| !t.is_empty())
        .filter_map(|t| t.parse::<u32>().ok())
        .filter(|&v| v > 0)
        .map(|v| (v, 1u8))
        .collect()
}

fn bin(v: Vec<Vec<Clue>>) -> Vec<Vec<Clue>> {
    v
}

fn toml(text: &str) -> Option<Input> {
    let mut cols = None;
    let mut rows = None;
    let lines: Vec<&str> = text.lines().collect();
    let mut i = 0;
    while i < lines.len() {
        let l = lines[i].trim();
        let (key, rest) = if let Some(r) = l.strip_prefix("columns") {
            (1, r)
        } else if let Some(r) = l.strip_prefix("rows") {
            (2, r)
        } else {
            i += 1;
            continue;
        };
        let rest = rest.trim().trim_start_matches('=').trim();
        let value: String;
        if let Some(body) = rest.strip_prefix("\"\"\"") {
            let mut buf = String::new();
            let mut cur = body.to_string();
            loop {
                if let Some(p) = cur.find("\"\"\"") {
                    buf.push_str(&cur[..p]);
                    break;
                }
                buf.push_str(&cur);
                buf.push('\n');
                i += 1;
                if i >= lines.len() {
                    break;
                }
                cur = lines[i].to_string();
            }
            value = buf;
        } else {
            value = rest.trim_matches('"').to_string();
        }
        let list: Vec<Vec<Clue>> = value.split(|c| c == ',' || c == '\n').filter(|g| !g.trim().is_empty()).map(|g| nums(g)).collect();
        if key == 1 {
            cols = Some(list);
        } else {
            rows = Some(list);
        }
        i += 1;
    }
    Some(Input { rows: rows?, cols: cols?, colors: vec!['.', 'X'] })
}

fn nin(lines: &[&str]) -> Option<Input> {
    // lines after "rows" until "columns", then after "columns"
    let mut rows = Vec::new();
    let mut cols = Vec::new();
    let mut mode = 0;
    for l in lines {
        let t = l.trim();
        if t == "rows" {
            mode = 1;
            continue;
        }
        if t == "columns" {
            mode = 2;
            continue;
        }
        if t.is_empty() {
            continue;
        }
        match mode {
            1 => rows.push(nums(t)),
            2 => cols.push(nums(t)),
            _ => {}
        }
    }
    Some(Input { rows: bin(rows), cols: bin(cols), colors: vec!['.', 'X'] })
}

fn dims(lines: &[&str], w: usize, h: usize) -> Option<Input> {
    let ls: Vec<&str> = lines.iter().map(|s| s.trim()).filter(|s| !s.is_empty()).collect();
    if ls.len() < w + h + 1 {
        return None;
    }
    let rows = ls[1..1 + h].iter().map(|s| nums(s)).collect();
    let cols = ls[1 + h..1 + h + w].iter().map(|s| nums(s)).collect();
    Some(Input { rows, cols, colors: vec!['.', 'X'] })
}

fn blank_sep(lines: &[&str]) -> Option<Input> {
    let mut groups: Vec<Vec<Vec<Clue>>> = vec![vec![]];
    for l in lines {
        let t = l.trim();
        if t.is_empty() {
            if !groups.last().unwrap().is_empty() {
                groups.push(vec![]);
            }
        } else {
            groups.last_mut().unwrap().push(nums(t));
        }
    }
    groups.retain(|g| !g.is_empty());
    if groups.len() != 2 {
        return None;
    }
    let mut it = groups.into_iter();
    let rows = it.next()?;
    let cols = it.next()?;
    Some(Input { rows, cols, colors: vec!['.', 'X'] })
}

fn hash_lists(lines: &[&str]) -> Option<Input> {
    // "# row clues" / "# column clues" blocks of comma lists
    let mut rows = Vec::new();
    let mut cols = Vec::new();
    let mut mode = 0;
    for l in lines {
        let t = l.trim();
        if t.starts_with('#') {
            let lower = t.to_ascii_lowercase();
            if lower.contains("column") {
                mode = 2;
            } else if lower.contains("row") {
                mode = 1;
            }
            continue;
        }
        if t.is_empty() {
            continue;
        }
        match mode {
            1 => rows.push(nums(t)),
            2 => cols.push(nums(t)),
            _ => {}
        }
    }
    Some(Input { rows, cols, colors: vec!['.', 'X'] })
}

pub fn parse(text: &str) -> Option<Input> {
    let lines: Vec<&str> = text.lines().collect();
    if text.contains("[clues]") {
        return toml(text);
    }
    if text.contains("<puzzle") {
        return crate::xml::parse(text);
    }
    if lines.iter().any(|l| l.trim() == "rows") && lines.iter().any(|l| l.trim() == "columns") {
        return nin(&lines);
    }
    if lines.iter().any(|l| l.trim() == "#d") {
        return crate::olsak::parse(&lines);
    }
    if lines.iter().any(|l| l.trim().starts_with("# row") || l.trim().starts_with("# column")) {
        return hash_lists(&lines);
    }
    if lines.iter().any(|l| l.starts_with('*')) {
        return star(&lines);
    }
    let has_blank = {
        let body: Vec<&str> = lines.iter().map(|s| s.trim()).collect();
        let b = body.iter().position(|s| s.is_empty());
        matches!(b, Some(i) if i > 0 && i + 1 < body.len())
    };
    if !has_blank {
    let first: Vec<&str> = lines.first().map(|s| s.split_whitespace().collect()).unwrap_or_default();
    if first.len() == 2 {
        if let (Ok(w), Ok(h)) = (first[0].parse::<usize>(), first[1].parse::<usize>()) {
            if let Some(r) = dims(&lines, w, h) {
                return Some(r);
            }
        }
    }
    }
    blank_sep(&lines)
}

fn star(lines: &[&str]) -> Option<Input> {
    let mut rows = Vec::new();
    let mut cols = Vec::new();
    let mut seen_amp = false;
    for l in lines {
        let t = l.trim();
        if t.starts_with('*') || t.is_empty() {
            continue;
        }
        if t == "&" {
            seen_amp = true;
            continue;
        }
        if seen_amp {
            cols.push(nums(t));
        } else {
            rows.push(nums(t));
        }
    }
    Some(Input { rows, cols, colors: vec!['.', 'X'] })
}
