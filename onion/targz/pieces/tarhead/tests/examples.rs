//! Примеры из обещания.
use tarhead::{BLOCK, BadHeader, Flavor, Kind, parse};

/// Заголовок с суммой: поля — это место в блоке и что туда записать.
fn block(fields: &[(usize, &[u8])]) -> [u8; BLOCK] {
    let mut block = [0; BLOCK];
    for (at, bytes) in fields {
        block[*at..at + bytes.len()].copy_from_slice(bytes);
    }
    block[148..156].fill(b' ');
    let sum: u32 = block.iter().map(|b| *b as u32).sum();
    block[148..156].copy_from_slice(format!("{sum:06o}\0 ").as_bytes());
    block
}

#[test]
fn file_with_a_prefix() {
    let head = parse(&block(&[
        (0, b"notes.txt"),
        (100, b"0000644\0"),
        (124, b"00000001750\0"),
        (136, b"14710000000\0"),
        (156, b"0"),
        (257, b"ustar\x0000"),
        (345, b"home/me"),
    ]))
    .unwrap()
    .unwrap();
    assert_eq!((head.kind, head.path.as_slice(), head.link), (Kind::File, &b"home/me/notes.txt"[..], None));
    assert_eq!((head.size, head.mode, head.mtime), (1000, Some(0o644), Some(0o14710000000)));
    assert_eq!(head.flavor, Flavor::Posix);
}

#[test]
fn old_symlink() {
    let head = parse(&block(&[(0, b"latest"), (124, b"0\0"), (156, b"2"), (157, b"v1.2")])).unwrap().unwrap();
    assert_eq!((head.kind, head.link.as_deref()), (Kind::Symlink, Some(&b"v1.2"[..])));
    assert_eq!((head.mode, head.mtime, head.flavor), (None, None, Flavor::Old));
}

#[test]
fn zeros_end_the_archive() {
    assert_eq!(parse(&[0; BLOCK]), Ok(None));
}

#[test]
fn spoiled_header_is_refused() {
    let mut spoiled = block(&[(0, b"a"), (124, b"0\0")]);
    spoiled[0] = b'b';
    assert_eq!(parse(&spoiled), Err(BadHeader::Sum));
    assert_eq!(parse(&block(&[(0, b"a"), (124, b"9\0")])), Err(BadHeader::Number));
}
