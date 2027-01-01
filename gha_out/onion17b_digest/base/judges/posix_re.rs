use kit::posix_re::*;
use std::process::Command;

const CORPUS: &str = "abc abd aabbcc\nfoo.bar foo1bar (x) [y] {z}\na+b a?b a|b a*b *a ^a a$ $a b^\n  \tindented_x9 \nAAaa 123 45.6 -7\naaaaaa ababab\n\\ back\\slash \"q\" 'q' `q`\n<tag> a{2} a{,} x{y }\n]-[ a-z ~&# :digit:\n\nxyzzy foo foofoo barfoo\n";

#[test]
fn against_grep() {
    let dir = std::env::temp_dir().join(format!("kit_posix_re_{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let file = dir.join("corpus");
    std::fs::write(&file, CORPUS).unwrap();
    let both = [
        "abc", ".", "a.c", "a*", "ab*c", "a**", "^a", "c$", "^$", "*a", "[abc]", "[^a-z ]", "[]x]", "[^]a-y]", "[a-]", "[-z]",
        "[[]", "[\\]", "[a&&b]", "[~~#]", "[[:digit:]]*", "[[:alpha:][:punct:]]*", "[^[:space:]]*", "[[.-.]]", "[[=a=]b]",
        "\\.", "\\*", "\\[y]", "\\\\", "\\w*", "\\W", "\\s*", "\\S*", "\\bfoo", "foo\\b", "\\Boo", "\\<foo", "foo\\>", "\\`a", "q\\'",
        "a$b", "x{y", "<tag>", "\"q\"", "a-z", "&#", "\\$a", "b\\^", "\\]", "\\-", ":digit:",
    ];
    let bre = [
        "a+b", "a?b", "a|b", "(x)", "{z}", "\\(ab\\)*", "\\(a\\|x\\)b*", "a\\{2\\}", "a\\{2,\\}", "a\\{,2\\}", "a\\{1,3\\}", "ab\\+",
        "ab\\?c", "\\(^a\\)", "\\(c$\\)", "foo\\|^x", "c$\\|zz", "^*a", "\\(*a\\)", "a$", "$a", "a^", "b^", "a*\\{2\\}", "\\(fo*\\)\\{2\\}",
        "\\+a", "x\\|*a", "a{2}",
    ];
    let ere = [
        "a+b", "a?b", "a\\|b", "\\(x\\)", "(ab)*", "(x|y)b*", "a{2}", "a{2,}", "a{,2}", "a{1,3}", "ab+", "ab?c", "(^a)", "(c$)", "foo|^x",
        "a+?", "a*+", "(a|b)+c", "(fo*){2}", "a{,}", "x{y", "a{2", "a{x}", "z)", "a\\{2\\}", "x\\{", "()z", "a^", "$a",
    ];
    let cases = both.iter().flat_map(|p| [(*p, false), (*p, true)]).chain(bre.map(|p| (p, false))).chain(ere.map(|p| (p, true)));
    for (pat, ext) in cases {
        for icase in [false, true] {
            if icase && !pat.contains('a') {
                continue;
            }
            let mut c = Command::new("grep");
            c.env("LC_ALL", "C").args(["-n", "-o", if ext { "-E" } else { "-G" }]);
            if icase {
                c.arg("-i");
            }
            let o = c.arg("-e").arg(pat).arg(&file).output().unwrap();
            let re = compile(pat, ext, icase);
            if o.status.code() == Some(2) {
                assert!(re.is_err(), "grep rejects {pat:?} {ext}");
                continue;
            }
            let re = re.unwrap_or_else(|e| panic!("{pat:?} {ext}: {e}"));
            let mut ours = String::new();
            for (n, line) in CORPUS.lines().enumerate() {
                for m in re.find_iter(line.as_bytes()).filter(|m| !m.is_empty()) {
                    ours += &format!("{}:{}\n", n + 1, std::str::from_utf8(m.as_bytes()).unwrap());
                }
            }
            assert_eq!(ours, String::from_utf8_lossy(&o.stdout), "{pat:?} extended={ext} icase={icase}");
        }
    }
    std::fs::remove_dir_all(dir).unwrap();
}

#[test]
fn messages_against_grep() {
    let cases = [
        ("\\(a", false), ("a\\)", false), ("(a", true), ("[a", false), ("[[:alpha:]", true), ("[[:nope:]]", false), ("a\\", false),
        ("[z-a]", true), ("a\\{2,1\\}", false), ("a\\{x\\}", false), ("a{3,1}", true), ("[[:alpha", false),
    ];
    for (pat, ext) in cases {
        let o = Command::new("grep").env("LC_ALL", "C").args([if ext { "-E" } else { "-G" }, "-e", pat, "/dev/null"]).output().unwrap();
        let err = translate(pat, ext).expect_err(pat);
        assert_eq!(format!("grep: {err}\n"), String::from_utf8_lossy(&o.stderr), "{pat}");
    }
    assert!(translate("\\(a\\)\\1", false).is_err());
}
