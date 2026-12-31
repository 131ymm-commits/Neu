//! Примеры из обещания.
use tarhead::{BLOCK, BadHeader, Kind, parse};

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
    assert_eq!((head.size, head.mode, head.mtime), (1000, 0o644, 0o14710000000));
}

#[test]
fn fields_filled_to_the_last_byte() {
    // конец одного поля вплотную к началу другого: граница, сдвинутая хоть на байт, меняет ответ
    let (name, link, prefix) = ([b'n'; 100], [b'l'; 100], [b'p'; 155]);
    let head = parse(&block(&[
        (0, &name),
        (100, b"00000755"),
        (108, b"77777777"),
        (116, b"77777777"),
        (124, b"000000001750"),
        (136, b"014710000000"),
        (156, b"2"),
        (157, &link),
        (257, b"ustar\x0000"),
        (345, &prefix),
        (500, &[b'7'; 12]),
    ]))
    .unwrap()
    .unwrap();
    assert_eq!(head.path, [&prefix[..], b"/", &name].concat());
    assert_eq!(head.link.unwrap(), link);
    assert_eq!((head.size, head.mode, head.mtime), (1000, 0o755, 0o14710000000));
}

#[test]
fn prefix_only_in_posix_headers() {
    let path = |magic: &[u8]| parse(&block(&[(0, b"n"), (257, magic), (345, b"pp")])).unwrap().unwrap().path;
    assert_eq!(path(b"ustar\x0000"), b"pp/n");
    // номер образца бывает и пустым
    assert_eq!(path(b"ustar\0  "), b"pp/n");
    assert_eq!(path(b"ustar  \0"), b"n");
    assert_eq!(path(b""), b"n");
}

#[test]
fn old_symlink() {
    let head = parse(&block(&[(0, b"latest"), (124, b"0\0"), (156, b"2"), (157, b"v1.2")])).unwrap().unwrap();
    assert_eq!((head.kind, head.link.as_deref()), (Kind::Symlink, Some(&b"v1.2"[..])));
    assert_eq!((head.mode, head.mtime), (0, 0));
}

#[test]
fn time_before_1970() {
    let head = parse(&block(&[(0, b"a"), (136, &(-5i128).to_be_bytes()[4..])])).unwrap().unwrap();
    assert_eq!((head.mtime, head.size), (-5, 0));
}

#[test]
fn properties_as_solaris_wrote_them() {
    assert_eq!(parse(&block(&[(0, b"a"), (156, b"X")])).unwrap().unwrap().kind, Kind::Pax);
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
    for (at, bytes) in [(124, &b"9\0"[..]), (100, b"9\0"), (136, b"9\0"), (124, &(-5i128).to_be_bytes()[4..])] {
        assert_eq!(parse(&block(&[(0, b"a"), (at, bytes)])), Err(BadHeader::Number));
    }
}
