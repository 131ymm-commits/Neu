//! Примеры из обещания; сжатое сделал zlib.
use inflate::{BadDeflate, inflate};

#[test]
fn stored_block() {
    let found = inflate(&[1, 3, 0, 0xfc, 0xff, b'a', b'b', b'c', b'?'], 100).unwrap();
    assert_eq!((found.bytes.as_slice(), found.used), (&b"abc"[..], 8));
}

#[test]
fn agreed_codes_and_a_repeat_over_itself() {
    let found = inflate(&[0x4b, 0x4c, 0x84, 0x01, 0x00], 10).unwrap();
    assert_eq!((found.bytes.as_slice(), found.used), (&b"aaaaaaaaaa"[..], 5));
}

#[test]
fn own_codes() {
    let data = [
        0x7d, 0xc9, 0x49, 0x01, 0x00, 0x30, 0x08, 0x00, 0xa0, 0xac, 0xe8, 0xdc, 0xd5, 0x3f, 0x80, 0x0d, 0xe4, 0x0b, 0x11, 0x24,
        0x8b, 0x62, 0x73, 0xb8, 0x3c, 0xbe, 0xe1, 0x1a,
    ];
    let found = inflate(&data, 56).unwrap();
    assert_eq!((found.bytes, found.used), (b"aabbaacaadaaeaafaagaahaaiaaj".repeat(2), 28));
}

#[test]
fn spoiled_data_is_refused() {
    assert_eq!(inflate(&[0x4b, 0x4c, 0x84], 100), Err(BadDeflate::Short));
    assert_eq!(inflate(&[1, 3, 0, 0, 0, b'a', b'b', b'c'], 100), Err(BadDeflate::Broken));
    assert_eq!(inflate(&[7], 100), Err(BadDeflate::Broken));
    assert_eq!(inflate(&[0x4b, 0x4c, 0x84, 0x01, 0x00], 9), Err(BadDeflate::TooBig));
    // повтор до первого байта
    assert_eq!(inflate(&[0x03, 0x02, 0x00], 100), Err(BadDeflate::TooFar));
}
