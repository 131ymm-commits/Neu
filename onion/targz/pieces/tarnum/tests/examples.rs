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
    assert_eq!(number(&(-5i128).to_be_bytes()[4..]), Ok(-5));
    assert_eq!(number(&[0x80, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]), Ok(0));
}

#[test]
fn not_a_number() {
    assert_eq!(octal(b"0000648\0"), Err(NotNumber));
    assert_eq!(octal(b"        "), Err(NotNumber));
    assert_eq!(octal(b"+000644\0"), Err(NotNumber));
    // двоичное число не помещается в восемь байт: между отметкой и числом стоит не знак
    assert_eq!(number(&[0x80, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]), Err(NotNumber));
}

#[test]
fn no_digits_is_zero() {
    assert_eq!(octal(b"\0\0\0\0\0\0\0\0"), Ok(0));
    assert_eq!(octal(b"       \0"), Ok(0));
    // соседнее поле переполнилось, и его последний ноль попал в начало этого
    assert_eq!(octal(b"\0000644\0"), Ok(0o644));
}
