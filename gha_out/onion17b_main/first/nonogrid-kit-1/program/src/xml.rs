// webpbn XML: colour definitions and <clues type="rows|columns"> blocks.
use crate::parse::Input;
use crate::solve::Clue;

fn attr<'a>(tag: &'a str, name: &str) -> Option<&'a str> {
    let pat = format!("{}=\"", name);
    let i = tag.find(&pat)? + pat.len();
    let j = tag[i..].find('"')? + i;
    Some(&tag[i..j])
}

pub fn parse(text: &str) -> Option<Input> {
    // colours
    let mut names: Vec<String> = vec!["white".to_string()];
    let mut syms: Vec<char> = vec!['.'];
    let mut rest = text;
    while let Some(i) = rest.find("<color ") {
        let tag_end = rest[i..].find('>')? + i;
        let tag = &rest[i..tag_end];
        let name = attr(tag, "name").unwrap_or("").to_string();
        let ch = attr(tag, "char").and_then(|c| c.chars().next()).unwrap_or('X');
        if !names.contains(&name) {
            names.push(name);
            syms.push(ch);
        } else {
            let idx = names.iter().position(|n| *n == name)?;
            syms[idx] = ch;
        }
        rest = &rest[tag_end..];
    }
    let mut rows: Option<Vec<Vec<Clue>>> = None;
    let mut cols: Option<Vec<Vec<Clue>>> = None;
    let mut rest = text;
    while let Some(i) = rest.find("<clues ") {
        let tag_end = rest[i..].find('>')? + i;
        let tag = &rest[i..tag_end];
        let body_end = rest[tag_end..].find("</clues>")? + tag_end;
        let body = &rest[tag_end..body_end];
        let mut lines = Vec::new();
        let mut b = body;
        while let Some(li) = b.find("<line>") {
            let le = b[li..].find("</line>").map(|e| e + li).unwrap_or(b.len());
            let line = &b[li..le];
            let mut clues = Vec::new();
            let mut l = line;
            while let Some(ci) = l.find("<count") {
                let ce = l[ci..].find('>')? + ci;
                let tag = &l[ci..ce];
                let close = l[ce..].find("</count>")? + ce;
                let n: u32 = l[ce + 1..close].trim().parse().ok()?;
                let col = match attr(tag, "color") {
                    Some(nm) => names.iter().position(|x| x == nm)?,
                    None => names.iter().position(|x| x == "black").unwrap_or(1),
                };
                if n > 0 {
                    clues.push((n, col as u8));
                }
                l = &l[close..];
            }
            lines.push(clues);
            b = &b[le.min(b.len())..];
            if le >= b.len() + le {
                break;
            }
        }
        if tag.contains("columns") {
            cols = Some(lines);
        } else {
            rows = Some(lines);
        }
        rest = &rest[body_end..];
    }
    let colors = if names.len() == 2 { vec!['.', 'X'] } else { syms };
    Some(Input { rows: rows?, cols: cols?, colors })
}
