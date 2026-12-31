//! Примеры из обещания. Ответ в спорных случаях — программы GNU tar 1.35.
use tarwalk::{BadArchive, BadHeader, Entry, Kind, walk};

/// Запись архива: заголовок POSIX и данные, дополненные до целого блока.
fn member(kind: u8, name: &str, data: &[u8]) -> Vec<u8> {
    let mut block = vec![0; 512];
    for (at, bytes) in [
        (0, name.as_bytes()),
        (100, b"0000644\0"),
        (124, format!("{:011o}\0", data.len()).as_bytes()),
        (136, b"00000000001\0"),
        (156, &[kind]),
        (257, b"ustar\x0000"),
    ] {
        block[at..at + bytes.len()].copy_from_slice(bytes);
    }
    block.extend_from_slice(data);
    block.resize(block.len().next_multiple_of(512), 0);
    summed(block)
}

/// Та же запись, но в одном месте заголовка другое.
fn with(mut member: Vec<u8>, at: usize, bytes: &[u8]) -> Vec<u8> {
    member[at..at + bytes.len()].copy_from_slice(bytes);
    summed(member)
}

fn summed(mut member: Vec<u8>) -> Vec<u8> {
    member[148..156].fill(b' ');
    let sum: u32 = member[..512].iter().map(|b| *b as u32).sum();
    member[148..156].copy_from_slice(format!("{sum:06o}\0 ").as_bytes());
    member
}

/// Свойства PAX: у каждого впереди своя длина вместе с нею самой.
fn pax(kind: u8, pairs: &[(&str, &str)]) -> Vec<u8> {
    let record = |(key, value): &(&str, &str)| {
        let len = key.len() + value.len() + 3;
        let len = (1..4).map(|digits| len + digits).find(|len| len.to_string().len() + key.len() + value.len() + 3 == *len);
        format!("{} {key}={value}\n", len.unwrap())
    };
    member(kind, "pax", pairs.iter().map(record).collect::<String>().as_bytes())
}

fn read(archive: &[u8]) -> Vec<Entry<'_>> {
    walk(archive).map(Result::unwrap).collect()
}

fn names(archive: &[Vec<u8>]) -> Vec<String> {
    read(&archive.concat()).iter().map(|entry| String::from_utf8(entry.path.clone()).unwrap()).collect()
}

fn refused(archive: &[u8]) -> BadArchive {
    walk(archive).last().unwrap().unwrap_err()
}

#[test]
fn files_in_order() {
    let archive = [member(b'0', "a", b"one"), member(b'5', "d/", b""), member(b'0', "d/b", &[7; 600]), vec![0; 1024]].concat();
    let found = read(&archive);
    let short: Vec<_> = found.iter().map(|e| (e.kind, e.path.as_slice(), e.data.len())).collect();
    assert_eq!(short, [(Kind::File, &b"a"[..], 3), (Kind::Dir, b"d/", 0), (Kind::File, b"d/b", 600)]);
    assert_eq!((found[0].data, found[0].mode, found[0].mtime), (&b"one"[..], 0o644, (1, 0)));
}

#[test]
fn long_name_and_pax_describe_the_next_entry() {
    let long = "x/".repeat(80) + "end\0";
    let archive = [
        member(b'L', "././@LongLink", long.as_bytes()),
        member(b'0', "cut", b"1"),
        pax(b'x', &[("path", "from/pax"), ("size", "2"), ("mtime", "-1.5")]),
        member(b'0', "cut", b"22"),
        member(b'0', "own", b"3"),
    ]
    .concat();
    let found = read(&archive);
    assert_eq!(found[0].path, long.trim_end_matches('\0').as_bytes());
    assert_eq!((found[1].path.as_slice(), found[1].data, found[1].mtime), (&b"from/pax"[..], &b"22"[..], (-2, 500_000_000)));
    assert_eq!((found[2].path.as_slice(), found[2].mtime), (&b"own"[..], (1, 0)));
}

#[test]
fn common_properties_hold_until_the_next_common_ones() {
    let archive = [
        pax(b'g', &[("mtime", "7.25"), ("path", "common")]),
        member(b'0', "a", b""),
        pax(b'x', &[("mtime", "8"), ("path", "own")]),
        member(b'0', "b", b""),
        member(b'0', "c", b""),
        pax(b'g', &[("comment", "a80ee0d8")]),
        member(b'0', "d", b""),
    ]
    .concat();
    let found = read(&archive);
    let short: Vec<_> = found.iter().map(|e| (e.path.as_slice(), e.mtime)).collect();
    assert_eq!(short, [(&b"common"[..], (7, 250_000_000)), (b"own", (8, 0)), (b"common", (7, 250_000_000)), (b"d", (1, 0))]);
}

#[test]
fn who_gives_the_name() {
    let (file, long) = (|| member(b'0', "short", b""), |name: &str| member(b'L', "././@LongLink", name.as_bytes()));
    let own = |name| pax(b'x', &[("path", name)]);
    // свойства PAX главнее длинного имени GNU, в каком бы порядке они ни шли
    assert_eq!(names(&[long("L\0"), own("x"), file()]), ["x"]);
    assert_eq!(names(&[own("x"), long("L\0"), file()]), ["x"]);
    // из повторённых действует последнее, и новые свойства отменяют прежние целиком
    assert_eq!(names(&[long("one\0"), long("two\0"), file()]), ["two"]);
    assert_eq!(names(&[own("x"), pax(b'x', &[("comment", "z")]), file()]), ["short"]);
    // общие свойства между именем и записью имени не отменяют
    assert_eq!(names(&[long("L\0"), pax(b'g', &[("comment", "z")]), file()]), ["L"]);
    // имя кончается первым нулём; пустое в свойствах — всё равно что никакого, и общего тоже
    assert_eq!(names(&[long("cut\0here\0"), file()]), ["cut"]);
    assert_eq!(names(&[pax(b'g', &[("path", "common")]), own(""), file()]), ["short"]);
    // отметка образца в заголовке самого имени не важна
    let old = |member| with(member, 257, &[0; 8]);
    assert_eq!(names(&[old(long("L\0")), file()]), ["L"]);
    assert_eq!(names(&[old(own("x")), file()]), ["x"]);
    assert_eq!(names(&[old(pax(b'g', &[("path", "common")])), file()]), ["common"]);
}

#[test]
fn long_address_of_a_link() {
    let link = || with(member(b'2', "s", b""), 157, b"short");
    let long = || member(b'K', "././@LongLink", b"long\0");
    let address = |archive: &[Vec<u8>]| read(&archive.concat())[0].link.clone().unwrap();
    assert_eq!(address(&[link()]), b"short");
    assert_eq!(address(&[long(), link()]), b"long");
    assert_eq!(address(&[pax(b'x', &[("linkpath", "own")]), long(), link()]), b"own");
}

#[test]
fn only_files_have_data() {
    // в размере ссылки, папки, устройства или канала бывает что угодно, но данных за ними нет
    for kind in *b"123456" {
        let archive = [with(member(kind, "a", b""), 124, b"00000001000\0"), member(b'0', "b", b"")].concat();
        assert_eq!(read(&archive).len(), 2, "{}", kind as char);
        assert_eq!(read(&archive)[0].data, b"");
    }
    // незнакомая запись и «непрерывный» файл — с данными
    for kind in *b"7ZN" {
        assert_eq!(read(&member(kind, "a", b"data"))[0].data, b"data", "{}", kind as char);
    }
}

#[test]
fn slash_at_the_end_means_a_folder() {
    let kind = |kind, name| read(&member(kind, name, b""))[0].kind;
    assert_eq!((kind(b'0', "d/"), kind(0, "d/"), kind(b'7', "d/")), (Kind::Dir, Kind::Dir, Kind::Dir));
    assert_eq!((kind(b'0', "d"), kind(b'7', "d"), kind(b'2', "d/")), (Kind::File, Kind::Contiguous, Kind::Symlink));
}

#[test]
fn broken_archives_are_refused() {
    let whole = member(b'0', "a", b"one");
    assert_eq!(refused(&whole[..514]), BadArchive::Short);
    assert_eq!(refused(&whole[..100]), BadArchive::Short);
    // оборван только хвост после данных: запись цела, отказ приходит следом
    let cut: Vec<_> = walk(&whole[..700]).map(|e| e.map(|e| e.data)).collect();
    assert_eq!(cut, [Ok(&b"one"[..]), Err(BadArchive::Short)]);
    assert_eq!(refused(&[member(b'x', "x", b"nonsense"), whole.clone()].concat()), BadArchive::Pax);
    assert_eq!(refused(&[member(b'g', "g", b"nonsense"), whole.clone()].concat()), BadArchive::Pax);
    for (key, value) in [("mtime", "abc"), ("mtime", ""), ("size", "+3"), ("size", "")] {
        assert_eq!(refused(&[pax(b'x', &[(key, value)]), whole.clone()].concat()), BadArchive::Pax, "{key}={value}");
    }
    assert_eq!(refused(&with(whole.clone(), 100, b"rw-r--r-")), BadArchive::Header(BadHeader::Number));
    // после отказа записей нет, даже если дальше они есть
    let after: Vec<_> = walk(&[with(whole.clone(), 124, b"x"), whole.clone()].concat()).map(|e| e.is_ok()).collect();
    assert_eq!(after, [false]);
    assert!(walk(&[]).next().is_none());
}

#[test]
fn name_without_the_entry_is_a_cut_archive() {
    for kind in *b"LKx" {
        let lone = if kind == b'x' { pax(kind, &[("path", "x")]) } else { member(kind, "l", b"name\0") };
        assert_eq!(refused(&lone), BadArchive::Short);
        assert_eq!(refused(&[lone, vec![0; 1024]].concat()), BadArchive::Short);
    }
    // общие свойства могут стоять и последними
    assert!(read(&pax(b'g', &[("comment", "z")])).is_empty());
}

#[test]
fn what_it_cannot_do_it_refuses() {
    for kind in *b"SDMV" {
        assert_eq!(refused(&member(kind, "a", b"")), BadArchive::Unsupported, "{}", kind as char);
    }
    for kind in *b"xg" {
        let sparse = [pax(kind, &[("GNU.sparse.major", "1"), ("GNU.sparse.minor", "0")]), member(b'0', "a", b"1\n0\n2\n")];
        assert_eq!(refused(&sparse.concat()), BadArchive::Unsupported);
    }
}
