//! Примеры из обещания.
use tarnum::{NotNumber, number, octal};

#[test]
fn octal_digits() {
    assert_eq!(octal(b"0000644\0"), Ok(0o644));
    assert_eq!(octal(b"  17 \0\0\0"), Ok(0o17));
    assert_eq!(number(b"00000001750\0"), Ok(1000));
}

#[test]
fn big_number_in_binary() {
    assert_eq!(number(&[0x80, 0, 0, 0, 0, 0, 0, 2, 0x54, 0x0b, 0xe4, 0]), Ok(10_000_000_000));
    assert_eq!(number(&[0x80, 0, 0, 0, 0, 0, 1, 0]), Ok(256));
}

#[test]
fn not_a_number() {
    assert_eq!(octal(b"\0\0\0\0\0\0\0\0"), Err(NotNumber));
    assert_eq!(octal(b"0000648\0"), Err(NotNumber));
    assert_eq!(octal(b"\xff\xff"), Err(NotNumber));
}
