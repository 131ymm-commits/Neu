//! Примеры из обещания.
use pax::{BadRecord, decimal, last, records, time};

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
    for bad in [&b"99 path=a\n"[..], b"9 path=ab\n", b"x path=a\n", b"6 abc\n", b"9path=a\n", b"+9 path=\n", b" path=a\n"] {
        assert_eq!(records(bad), Err(BadRecord), "{}", String::from_utf8_lossy(bad));
    }
}

/// Ответы — программы GNU tar 1.35.
#[test]
fn time_with_a_fraction() {
    for (text, answer) in [
        ("1500000000.25", (1_500_000_000, 250_000_000)),
        ("1500000000", (1_500_000_000, 0)),
        ("1500000000.", (1_500_000_000, 0)),
        ("1500000000.1234567899", (1_500_000_000, 123_456_789)),
        ("0", (0, 0)),
        ("-1.5", (-2, 500_000_000)),
        ("-1", (-1, 0)),
    ] {
        assert_eq!(time(text.as_bytes()), Ok(answer), "{text}");
    }
    for bad in ["", "-", ".5", "+5", "abc", "1e9", " 1500000000", "1.5s", "9223372036854775808"] {
        assert_eq!(time(bad.as_bytes()), Err(BadRecord), "{bad}");
    }
}

#[test]
fn whole_number_is_digits_only() {
    assert_eq!((decimal(b"0"), decimal(b"18446744073709551615")), (Ok(0), Ok(u64::MAX)));
    for bad in [&b""[..], b"+2", b"2 ", b"18446744073709551616", b"18446744073709551620"] {
        assert_eq!(decimal(bad), Err(BadRecord), "{}", String::from_utf8_lossy(bad));
    }
}
