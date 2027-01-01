use kit::json::*;
use std::io::Write;
use std::process::{Command, Stdio};

const PY: &str = r#"
import sys, json
for doc in sys.stdin.buffer.read().decode().split('\0'):
    try:
        v = json.loads(doc, parse_int=str, parse_float=str)
    except json.JSONDecodeError as e:
        sys.stdout.write(str(e) + '\0'); continue
    # numbers were kept as strings; mark them to print them bare
    def num(s): return N(s)
    class N(str): pass
    v = json.loads(doc, parse_int=N, parse_float=N)
    def clean(s): return ''.join('\ufffd' if '\ud800' <= c <= '\udfff' else c for c in s)
    def fix(v):
        if isinstance(v, N): return v
        if isinstance(v, str): return clean(v)
        if isinstance(v, list): return [fix(x) for x in v]
        if isinstance(v, dict): return {clean(k): fix(x) for k, x in v.items()}
        return v
    v = fix(v)
    def dump(v, comma, colon, ascii, sort, ind, lvl=0):
        if isinstance(v, N): return str(v)
        if isinstance(v, (list, dict)):
            o, c = '[]' if isinstance(v, list) else '{}'
            if not v: return o + c
            if isinstance(v, list): items = [dump(x, comma, colon, ascii, sort, ind, lvl+1) for x in v]
            else: items = [json.dumps(k, ensure_ascii=ascii) + colon + dump(v[k], comma, colon, ascii, sort, ind, lvl+1) for k in (sorted(v) if sort else v)]
            if ind is None: return o + comma.join(items) + c
            nl = '\n' + ' ' * ind * (lvl + 1)
            return o + nl + (comma + nl).join(items) + '\n' + ' ' * ind * lvl + c
        return json.dumps(v, ensure_ascii=ascii)
    out = [dump(v, ',', ':', False, False, None), dump(v, ', ', ': ', True, False, None), dump(v, ',', ': ', False, False, 2), dump(v, ',', ': ', False, True, 3)]
    sys.stdout.write('\1'.join(out) + '\0')
"#;

fn ours(doc: &str) -> String {
    match parse(doc) {
        Err(e) => e.to_string(),
        Ok(v) => {
            let mut sorted = Style::pretty(3);
            sorted.sort_keys = true;
            [Style::compact(), Style::python(), Style::pretty(2), sorted].map(|s| v.write(&s)).join("\u{1}")
        }
    }
}

#[test]
fn against_python() {
    let mut docs: Vec<String> = [
        "null", " true ", "false", "0", "-0", "12.50e+3", "1E-7", "-", "01", "1.", "1.e5", "2e", "2e+", ".5", "+1", "tru", "nul", "",
        "  ", "[]", "{}", "[ ]", "{ }", "[1,]", "{\"a\":1,}", "[1 2]", "[1", "{\"a\"}", "{\"a\" 1}", "{a:1}", "{\"a\":}", "{\"a\":1 \"b\"}",
        "{,}", "[,]", "1 2", "[1]]", "\"abc", "\"\\", "\"\\x\"", "\"\\é\"", "\"\\u12\"", "\"\\u12g4\"", "\"\\u+123\"", "\"a\tb\"",
        "\"a\nb\"", "[\n  1,\n  é]", "[\"éé\", x]", "\"\\\"\\\\\\/\\b\\f\\n\\r\\t\"", "\"\\u0041\\u00e9\\u20ac\\ud83d\\ude00\"",
        "\"é€😀\u{7f}\u{1}\"", "\"\u{7f}~ \"", "\"\\u0001\\u001f\\u007f\"", "{\"b\":1,\"a\":2,\"b\":3}", "[[[]],{\"x\":{\"y\":[{}]}}]",
        "{\"é\":\"\\n\",\"Z\":null,\"a\":[true,false]}", "\"\\ud83d\\u0041\"", "\"\\ud83d\\uzz\"", "[-1.5,0.0,100]", "\r\n\t[\r1\t]\n",
    ]
    .map(String::from)
    .to_vec();
    // every prefix of a rich document is a broken document
    let rich = "{\"k\": [1.5e3, \"s\\u00e9\\n\", {\"n\": null, \"t\": true}], \"é\": -2}";
    docs.extend(rich.char_indices().map(|(i, _)| rich[..i].to_string()));
    let mut c = Command::new("python3").args(["-c", PY]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    c.stdin.take().unwrap().write_all(docs.join("\0").as_bytes()).unwrap();
    let out = String::from_utf8(c.wait_with_output().unwrap().stdout).unwrap();
    let want: Vec<&str> = out.split_terminator('\0').collect();
    assert_eq!(want.len(), docs.len());
    for (d, w) in docs.iter().zip(want) {
        assert_eq!(ours(d), w, "{d:?}");
    }
}

#[test]
fn streams_depth_and_get() {
    let v = parse_stream(" 1 {\"a\":2}[]\n").unwrap();
    assert_eq!(v.len(), 3);
    assert_eq!(v[1].get("a"), Some(&Value::Num("2".into())));
    assert_eq!((v[1].get("b"), v[0].get("a")), (None, None));
    assert_eq!(parse_stream("  ").unwrap(), []);
    let e = parse_stream("1 ]").unwrap_err();
    assert_eq!((e.pos, e.line, e.col), (2, 1, 3));
    let nest = |n| "[".repeat(n) + &"]".repeat(n);
    assert!(parse(&nest(500)).is_ok());
    assert!(parse(&nest(501)).is_err());
    assert!(parse(&format!("[{}]", vec!["[]"; 600].join(","))).is_ok());
}
