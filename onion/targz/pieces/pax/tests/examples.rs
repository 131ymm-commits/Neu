//! Примеры из обещания.
use pax::{BadRecord, last, records};

#[test]
fn two_records() {
    let found = records(b"12 path=a/b\n11 size=10\n").unwrap();
    assert_eq!(found, [(&b"path"[..], &b"a/b"[..]), (b"size", b"10")]);
}

#[test]
fn newline_inside_a_value() {
    assert_eq!(records(b"14 path=a\nb\nc\n").unwrap()[0].1, b"a\nb\nc");
}

#[test]
fn last_record_wins() {
    let found = records(b"9 path=a\n9 path=b\n").unwrap();
    assert_eq!((last(&found, "path"), last(&found, "size")), (Some(&b"b"[..]), None));
}

#[test]
fn broken_records_are_refused() {
    for bad in [&b"99 path=a\n"[..], b"9 path=ab\n", b"x path=a\n", b"6 abc\n", b"9path=a\n"] {
        assert_eq!(records(bad), Err(BadRecord), "{}", String::from_utf8_lossy(bad));
    }
}
