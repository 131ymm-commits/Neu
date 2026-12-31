//! Примеры из обещания.
use bits::{BitReader, Short};

#[test]
fn low_bit_first() {
    let mut r = BitReader::new(&[0b1011_0010, 0b0000_0001]);
    assert_eq!(r.bits(1), Ok(0));
    assert_eq!(r.bits(3), Ok(0b001));
    assert_eq!(r.bits(6), Ok(0b01_1011));
}

#[test]
fn bytes_start_from_a_whole_byte() {
    let mut r = BitReader::new(&[0xff, 1, 2, 3]);
    assert_eq!(r.bits(3), Ok(7));
    assert_eq!(r.bytes(2), Ok(&[1, 2][..]));
    assert_eq!(r.position(), 3);
}

#[test]
fn refuses_when_data_is_over() {
    let mut r = BitReader::new(&[0xff]);
    assert_eq!(r.bits(9), Err(Short));
    assert_eq!(BitReader::new(&[1]).bytes(2), Err(Short));
}
