//! Примеры из обещания.
use crc32::{Crc32, crc32};

#[test]
fn check_value() {
    assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
}

#[test]
fn empty_is_zero() {
    assert_eq!(crc32(b""), 0);
}

#[test]
fn parts_equal_whole() {
    let mut crc = Crc32::new();
    crc.update(b"1234");
    crc.update(b"56789");
    assert_eq!((crc.sum(), crc.amount()), (0xCBF4_3926, 9));
}
