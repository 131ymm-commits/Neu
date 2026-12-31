//! Примеры из обещания.
use bits::BitReader;
use huffman::{BadLengths, Huffman, NoSymbol};

/// Пример из RFC 1951, §3.2.2: длины 3,3,3,3,3,2,4,4 дают коды 010,011,100,101,110,00,1110,1111.
#[test]
fn example_from_the_standard() {
    let code = Huffman::new(&[3, 3, 3, 3, 3, 2, 4, 4]).unwrap();
    assert_eq!((code.is_full(), code.longest()), (true, 4));
    // 00 | 010 | 1111 | 110, биты кода идут от старшего, байт заполняется с младшего
    let mut input = BitReader::new(&[0b1110_1000, 0b0000_0111]);
    let read: Vec<_> = (0..4).map(|_| code.decode(&mut input).unwrap()).collect();
    assert_eq!(read, [5, 0, 7, 4]);
}

#[test]
fn too_many_codes() {
    assert_eq!(Huffman::new(&[1, 1, 1]).unwrap_err(), BadLengths);
    assert_eq!(Huffman::new(&[16]).unwrap_err(), BadLengths);
}

#[test]
fn incomplete_code() {
    let code = Huffman::new(&[0, 1]).unwrap();
    assert_eq!((code.is_full(), code.longest()), (false, 1));
    assert_eq!(code.decode(&mut BitReader::new(&[0])), Ok(1));
    assert_eq!(code.decode(&mut BitReader::new(&[0xff, 0xff])), Err(NoSymbol::Unknown));
    assert_eq!(code.decode(&mut BitReader::new(&[])), Err(NoSymbol::Short));
}
