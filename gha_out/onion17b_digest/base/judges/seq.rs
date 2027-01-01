use kit::seq::*;
use std::io::Write;
use std::process::{Command, Stdio};

const PY: &str = r#"
import sys, itertools
def parse(text):
    L = [l.rstrip('\r') for l in text.split('\n')]
    i = 0
    got = ''
    while i < len(L):
        h = L[i]; i += 1
        if not h: continue
        if h[0] not in '>@': return print('ERR')
        parts = h[1:].replace('\t', ' ').split(' ', 1)
        seq = ''; q = None
        while i < len(L) and not (L[i].startswith('+') if h[0] == '@' else L[i][:1] in ('>', '@')):
            seq += L[i]; i += 1
        if h[0] == '@':
            if i >= len(L): return print('ERR')
            i += 1; q = ''
            while len(q) < len(seq):
                if i >= len(L): return print('ERR')
                q += L[i]; i += 1
            if len(q) > len(seq): return print('ERR')
        got += '%s|%s|%s|%s;' % (parts[0], parts[1].strip() if len(parts) > 1 else '', seq, '-' if q is None else q)
    print(got)
for doc in sys.stdin.read().split('\0'): parse(doc)
aas = 'KNKNTTTTRSRSIIMIQHQHPPPPRRRRLLLLEDEDAAAAGGGGVVVV*Y*YSSSS*CWCLFLF'
code = {''.join(c): a for c, a in zip(itertools.product('ACGT', repeat=3), aas)}
print(''.join(code.get(''.join(c), 'X') for c in itertools.product('ACGTN', repeat=3)))
letters = 'ACGTURYSWKMBDHVNacgturyswkmbdhvn-.*XZ'
t = str.maketrans('ACGTURYSWKMBDHVNacgturyswkmbdhvn', 'TGCAAYRSWMKVHDBNtgcaayrswmkvhdbn')
print(letters[::-1].translate(t))
"#;

fn ours(doc: &str) -> String {
    match records(doc.as_bytes()) {
        Err(_) => "ERR".into(),
        Ok(v) => v
            .iter()
            .map(|r| {
                let s = |b: &[u8]| String::from_utf8(b.to_vec()).unwrap();
                format!("{}|{}|{}|{};", r.id, r.desc, s(&r.seq), r.qual.as_deref().map_or("-".into(), s))
            })
            .collect(),
    }
}

#[test]
fn against_python() {
    let mut docs: Vec<String> = [
        "", "\n\n", "x\n", ">a\nACGT\n", ">a  two words \r\nAC\r\nGT\r\n>b\n>c\td\n\nNN", "@r1\nACGT\n+\nIIII\n", "@r1 x\nAC\nGT\n+r1\n@I\n+I\n@r2\nA\n+\n>\n",
        "@r\nACGT\n+\nII\n", "@r\nAC\n+\nIIII\n", "@r\nACGT\n", "@r\n\n+\n\n>z\nA\n", ">\nA\n>a\nC\n@q\nG\n+\nJ\n\n>t\nT",
    ]
    .map(String::from)
    .to_vec();
    let lines = [">s d", "@s", "ACGT", "AC", "+", "IIII", "II", "", "@I", "junk", "\r"];
    let mut r: u64 = 1;
    for i in 0..400 {
        let mut d = String::from(if i % 2 == 0 { ">h\n" } else { "@h\n" });
        for _ in 0..i % 9 {
            r = r.wrapping_mul(6364136223846793005).wrapping_add(1);
            d += lines[(r >> 40) as usize % lines.len()];
            d += "\n";
        }
        docs.push(d);
    }
    let mut c = Command::new("python3").args(["-c", PY]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    c.stdin.take().unwrap().write_all(docs.join("\0").as_bytes()).unwrap();
    let out = String::from_utf8(c.wait_with_output().unwrap().stdout).unwrap();
    let mut want = out.split('\n');
    for d in &docs {
        assert_eq!(ours(d), want.next().unwrap(), "{d:?}");
    }
    let mut codons = Vec::new();
    for a in b"ACGTN" {
        for b in b"ACGTN" {
            for c in b"ACGTN" {
                codons.extend([*a, *b, *c]);
            }
        }
    }
    let protein = want.next().unwrap().as_bytes();
    assert_eq!(translate(&codons), protein);
    codons.make_ascii_lowercase();
    codons.iter_mut().filter(|b| **b == b't').for_each(|b| *b = b'u');
    codons.extend(b"AT");
    assert_eq!(translate(&codons), protein);
    assert_eq!(revcomp(b"ACGTURYSWKMBDHVNacgturyswkmbdhvn-.*XZ"), want.next().unwrap().as_bytes());
}

#[test]
fn writes_like_fold() {
    for len in [0, 1, 9, 10, 11, 25] {
        let s: Vec<u8> = (0..len).map(|i| b"ACGT"[i % 4]).collect();
        for width in [0, 1, 10] {
            let mut out = Vec::new();
            write_fasta(&mut out, "h x", &s, width);
            let mut c = Command::new("fold").args(["-w", &if width == 0 { 1000 } else { width }.to_string()]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
            c.stdin.take().unwrap().write_all(&s).unwrap();
            let mut want = b">h x\n".to_vec();
            want.extend(c.wait_with_output().unwrap().stdout);
            if len > 0 {
                want.push(b'\n');
            }
            assert_eq!(out, want, "{len} {width}");
        }
    }
}
