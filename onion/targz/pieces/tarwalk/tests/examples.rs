//! Примеры из обещания.
use tarwalk::{BadArchive, Kind, walk};

/// Запись архива: заголовок нового образца и данные, дополненные до целого блока.
fn member(kind: u8, name: &str, data: &[u8]) -> Vec<u8> {
    let mut block = vec![0; 512];
    block[..name.len()].copy_from_slice(name.as_bytes());
    block[100..108].copy_from_slice(b"0000644\0");
    block[124..136].copy_from_slice(format!("{:011o}\0", data.len()).as_bytes());
    block[136..148].copy_from_slice(b"00000000001\0");
    block[148..156].fill(b' ');
    block[156] = kind;
    block[257..265].copy_from_slice(b"ustar\x0000");
    let sum: u32 = block.iter().map(|b| *b as u32).sum();
    block[148..156].copy_from_slice(format!("{sum:06o}\0 ").as_bytes());
    block.extend_from_slice(data);
    block.resize(block.len().next_multiple_of(512), 0);
    block
}

#[test]
fn files_in_order() {
    let archive = [member(b'0', "a", b"one"), member(b'5', "d/", b""), member(b'0', "d/b", &[7; 600]), vec![0; 1024]].concat();
    let found: Vec<_> = walk(&archive).map(Result::unwrap).collect();
    let short: Vec<_> = found.iter().map(|e| (e.kind, e.path.as_slice(), e.data.len())).collect();
    assert_eq!(short, [(Kind::File, &b"a"[..], 3), (Kind::Dir, b"d/", 0), (Kind::File, b"d/b", 600)]);
    assert_eq!((found[0].data, found[0].mode, found[0].mtime), (&b"one"[..], Some(0o644), Some(1)));
}

#[test]
fn long_name_and_pax_describe_the_next_entry() {
    let long = "x/".repeat(80) + "end\0";
    let archive = [
        member(b'L', "././@LongLink", long.as_bytes()),
        member(b'0', "cut", b"1"),
        member(b'x', "pax", b"17 path=from/pax\n9 size=2\n"),
        member(b'0', "cut", b"22"),
        vec![0; 1024],
    ]
    .concat();
    let found: Vec<_> = walk(&archive).map(Result::unwrap).collect();
    assert_eq!(found[0].path, long.trim_end_matches('\0').as_bytes());
    assert_eq!((found[1].path.as_slice(), found[1].data), (&b"from/pax"[..], &b"22"[..]));
}

#[test]
fn broken_archives_are_refused() {
    let whole = member(b'0', "a", b"one");
    let refused = |archive: &[u8]| walk(archive).last().unwrap().unwrap_err();
    assert_eq!(refused(&whole[..514]), BadArchive::Short);
    // оборван только хвост после данных: запись цела, отказ приходит следом
    let cut: Vec<_> = walk(&whole[..700]).map(|e| e.map(|e| e.data)).collect();
    assert_eq!(cut, [Ok(&b"one"[..]), Err(BadArchive::Short)]);
    assert_eq!(refused(&member(b'L', "l", b"name\0")), BadArchive::Order);
    assert_eq!(refused(&[member(b'x', "x", b"nonsense"), whole.clone()].concat()), BadArchive::Pax);
    assert_eq!(refused(&member(b'S', "s", b"")), BadArchive::Sparse);
    assert!(walk(&[]).next().is_none());
}
