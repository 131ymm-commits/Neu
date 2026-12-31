use crate::kind::Kind;
use std::ops::Range;
use tarnum::{NotNumber, number, octal};

pub const BLOCK: usize = 512;

const NAME: Range<usize> = 0..100;
const MODE: Range<usize> = 100..108;
const SIZE: Range<usize> = 124..136;
const MTIME: Range<usize> = 136..148;
const SUM: Range<usize> = 148..156;
const KIND: usize = 156;
const LINK: Range<usize> = 157..257;
const MAGIC: Range<usize> = 257..265;
const PREFIX: Range<usize> = 345..500;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BadHeader {
    /// Контрольная сумма не сошлась.
    Sum,
    /// В размере или сумме не число.
    Number,
}

impl From<NotNumber> for BadHeader {
    fn from(_: NotNumber) -> Self {
        BadHeader::Number
    }
}

/// Каким образцом написан заголовок.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Flavor {
    /// До стандарта: ни продолжений, ни отдельной отметки «это папка».
    Old,
    Posix,
    Gnu,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Header {
    pub kind: Kind,
    pub path: Vec<u8>,
    pub link: Option<Vec<u8>>,
    pub size: u64,
    /// Права и время, если они записаны числом.
    pub mode: Option<u32>,
    pub mtime: Option<u64>,
    pub flavor: Flavor,
}

/// Разобрать заголовок; `None` — блок из одних нулей, конец архива.
pub fn parse(block: &[u8; BLOCK]) -> Result<Option<Header>, BadHeader> {
    if block.iter().all(|b| *b == 0) {
        return Ok(None);
    }
    check_sum(block)?;
    let flavor = match &block[MAGIC] {
        b"ustar\x0000" => Flavor::Posix,
        b"ustar  \0" => Flavor::Gnu,
        _ => Flavor::Old,
    };
    let mut path = Vec::new();
    if flavor == Flavor::Posix && block[PREFIX.start] != 0 {
        path.extend_from_slice(text(&block[PREFIX]));
        path.push(b'/');
    }
    path.extend_from_slice(text(&block[NAME]));
    let link = text(&block[LINK]);
    Ok(Some(Header {
        kind: Kind::new(block[KIND]),
        path,
        link: (!link.is_empty()).then(|| link.to_vec()),
        size: number(&block[SIZE])?,
        mode: octal(&block[MODE]).ok().map(|mode| mode as u32),
        mtime: number(&block[MTIME]).ok(),
        flavor,
    }))
}

/// Сумма всех байт заголовка; само поле суммы считается за восемь пробелов.
fn check_sum(block: &[u8; BLOCK]) -> Result<(), BadHeader> {
    let written = octal(&block[SUM])?;
    let rest = || block[..SUM.start].iter().chain(&block[SUM.end..]);
    let sum = rest().map(|b| *b as u64).sum::<u64>() + 8 * b' ' as u64;
    if sum == written {
        return Ok(());
    }
    // старые программы складывали байты со знаком, и GNU tar такое принимает
    let signed = rest().map(|b| *b as i8 as i64).sum::<i64>() + 8 * b' ' as i64;
    if signed == written as i64 && !cfg!(feature = "strict-sum") {
        return Ok(());
    }
    Err(BadHeader::Sum)
}

/// Текст до первого нуля.
fn text(field: &[u8]) -> &[u8] {
    let end = field.iter().position(|b| *b == 0).unwrap_or(field.len());
    &field[..end]
}
