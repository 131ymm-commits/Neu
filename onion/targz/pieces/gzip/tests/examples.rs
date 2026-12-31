//! Примеры из обещания; сжатое сделала программа gzip.
use gzip::{BadGzip, gunzip};
use inflate::BadDeflate;

/// `printf hello | gzip -n`.
const HELLO: [u8; 25] = [
    0x1f, 0x8b, 8, 0, 0, 0, 0, 0, 0, 3, 0xcb, 0x48, 0xcd, 0xc9, 0xc9, 0x07, 0, 0x86, 0xa6, 0x10, 0x36, 5, 0, 0, 0,
];

#[test]
fn one_part_and_two() {
    assert_eq!(gunzip(&HELLO, 100).unwrap(), b"hello");
    assert_eq!(gunzip(&[HELLO, HELLO].concat(), 10).unwrap(), b"hellohello");
}

#[test]
fn name_and_comment_are_skipped() {
    let mut data = HELLO.to_vec();
    data[3] = 8 | 16;
    data.splice(10..10, *b"a.txt\0note\0");
    assert_eq!(gunzip(&data, 100).unwrap(), b"hello");
    // длина имени ничем не ограничена
    data.splice(10..10, [b'n'; 70_000]);
    assert_eq!(gunzip(&data, 100).unwrap(), b"hello");
}

#[test]
fn zeros_after_the_end_are_padding() {
    assert_eq!(gunzip(&[&HELLO[..], &[0; 487]].concat(), 100).unwrap(), b"hello");
    assert!(gunzip(&[&HELLO[..], &[0; 487], b"x"].concat(), 100).is_err());
    assert!(gunzip(&[0; 512], 100).is_err());
}

#[test]
fn spoiled_data_is_refused() {
    let spoiled = |place: usize| {
        let mut data = HELLO;
        data[place] ^= 1;
        gunzip(&data, 100).unwrap_err()
    };
    assert_eq!((spoiled(0), spoiled(2)), (BadGzip::Header, BadGzip::Header));
    assert_eq!((spoiled(17), spoiled(21)), (BadGzip::Sum, BadGzip::Sum));
    assert_eq!(gunzip(&HELLO[..24], 100), Err(BadGzip::Short));
    assert_eq!(gunzip(&HELLO, 4), Err(BadGzip::Body(BadDeflate::TooBig)));
    assert_eq!(gunzip(&[&HELLO[..], b"tail"].concat(), 100), Err(BadGzip::Short));
}
