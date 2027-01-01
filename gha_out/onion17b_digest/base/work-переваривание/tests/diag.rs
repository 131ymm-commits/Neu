use kit::diag::LineMap;
use std::process::Command;

#[test]
fn against_gcc() {
    let pads = ["", " ", "\t", "  \t ", "\t\t", "/* é€ */ ", "/*\t*/\t", "       ", "        "];
    let mut src = String::new();
    let mut marks = Vec::new();
    for (i, before) in pads.iter().enumerate() {
        for (j, mid) in pads.iter().enumerate() {
            src += &format!("{before}int v{i}_{j} ={mid} ");
            let name = format!("u{}_{i}_{j}", "x".repeat((i + j) % 5));
            marks.push((src.len(), name.len()));
            src += &name;
            src += if j % 3 == 0 { " ;\t// é\r\n" } else { ";\n" };
        }
    }
    let file = std::env::temp_dir().join(format!("kit_diag_{}.c", std::process::id()));
    std::fs::write(&file, &src).unwrap();
    let o = Command::new("gcc")
        .env("LC_ALL", "C.UTF-8")
        .args(["-fsyntax-only", "-fdiagnostics-color=never"])
        .arg(&file)
        .output()
        .unwrap();
    std::fs::remove_file(&file).unwrap();
    let err = String::from_utf8(o.stderr).unwrap();
    let path = format!("{}:", file.display());
    let map = LineMap::new(&src);
    let blocks: Vec<&str> = err.split(&path).filter(|b| b.contains(" error: ")).collect();
    assert_eq!(blocks.len(), marks.len(), "{err}");
    for (&(off, len), block) in marks.iter().zip(blocks) {
        let (line, col) = (map.position(off).0, map.column(off));
        assert!(block.starts_with(&format!("{line}:{col}: error")), "{line}:{col} {block}");
        let got = map.snippet(off, len);
        let want: String = block.lines().skip(1).take(2).map(|l| format!("{l}\n")).collect();
        // gcc keeps the carriage return out of the shown line
        assert_eq!(got, want.replace('\r', ""));
    }
}

#[test]
fn edges() {
    let m = LineMap::new("é\tab\r\ncd");
    assert_eq!(m.position(3), (1, 3));
    assert_eq!(m.column(3), 9);
    assert_eq!(m.position(1), (1, 1));
    assert_eq!((m.position(99), m.position(7)), ((2, 3), (2, 1)));
    assert_eq!((m.text(0), m.text(1), m.text(2), m.text(3)), ("", "é\tab", "cd", ""));
    assert_eq!(m.snippet(4, 50), "    1 | é       ab\n      |          ^\n");
    assert_eq!(m.snippet(7, 0), "    2 | cd\n      | ^\n");
    assert_eq!(m.snippet(99, 5), "    2 | cd\n      |   ^\n");
}
