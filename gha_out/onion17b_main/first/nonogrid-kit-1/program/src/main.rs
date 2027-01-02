mod olsak;
mod parse;
mod solve;
mod xml;

use std::io::{Read, Write};

fn render(inp: &parse::Input, cells: &[u32], ncol: usize) -> String {
    let r = inp.rows.len();
    let c = inp.cols.len();
    let sym = |col: usize| -> String {
        if ncol == 2 {
            if col == 1 { "■".to_string() } else { ".".to_string() }
        } else {
            inp.colors.get(col).map(|ch| ch.to_string()).unwrap_or("?".into())
        }
    };
    let k = inp.rows.iter().map(|v| v.len()).max().unwrap_or(0);
    let hh = inp.cols.iter().map(|v| v.len()).max().unwrap_or(0);
    let blocks: Vec<String> = inp
        .rows
        .iter()
        .map(|v| v.iter().map(|(n, _)| format!("{:<2}", n)).collect::<String>())
        .collect();
    let p = blocks.iter().map(|b| b.chars().count()).max().unwrap_or(0).max(2 * k);
    let mut out = String::new();
    if hh > 0 {
        let prefix = "# ".repeat(k);
        let pad = p.saturating_sub(prefix.chars().count());
        for h in 0..hh {
            out.push_str(&" ".repeat(pad));
            out.push_str(&prefix);
            for cl in &inp.cols {
                let n = cl.len();
                let idx = h as i64 - (hh as i64 - n as i64);
                if idx >= 0 {
                    out.push_str(&format!("{:<2}", cl[idx as usize].0));
                } else {
                    out.push_str("  ");
                }
            }
            out.push('\n');
        }
    }
    for y in 0..r {
        let b = &blocks[y];
        out.push_str(&" ".repeat(p.saturating_sub(b.chars().count())));
        out.push_str(b);
        for x in 0..c {
            let m = cells[y * c + x];
            let col = m.trailing_zeros() as usize;
            out.push_str(&sym(col));
            out.push(' ');
        }
        out.push('\n');
    }
    out
}

fn main() {
    let mut text = String::new();
    let _ = std::io::stdin().read_to_string(&mut text);
    let inp = match parse::parse(&text) {
        Some(i) => i,
        None => std::process::exit(1),
    };
    let g = solve::Grid { r: inp.rows.len(), c: inp.cols.len(), rows: inp.rows.clone(), cols: inp.cols.clone() };
    let ncol = inp.colors.len().max(2);
    let mut so = std::io::stdout();
    match solve::solve(&g, ncol as u32) {
        Some(cells) => {
            let _ = so.write_all(render(&inp, &cells, ncol).as_bytes());
        }
        None => {
            let _ = so.write_all(b"no solution\n");
        }
    }
}
