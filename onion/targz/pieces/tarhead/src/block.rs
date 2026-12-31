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
const MAGIC: Range<usize> = 257..263;
const PREFIX: Range<usize> = 345..500;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BadHeader {
    /// Контрольная сумма не сошлась.
    Sum,
    /// В размере, сумме, правах или времени не число.
    Number,
}

impl From<NotNumber> for BadHeader {
    fn from(_: NotNumber) -> Self {
        BadHeader::Number
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Header {
    pub kind: Kind,
    pub path: Vec<u8>,
    pub link: Option<Vec<u8>>,
    pub size: u64,
    pub mode: u32,
    /// Секунды от начала 1970 года; бывает и меньше нуля.
    pub mtime: i64,
}

/// Разобрать заголовок; `None` — блок из одних нулей, конец архива.
pub fn parse(block: &[u8; BLOCK]) -> Result<Option<Header>, BadHeader> {
    if block.iter().all(|b| *b == 0) {
        return Ok(None);
    }
    check_sum(block)?;
    let mut path = Vec::new();
    // приставка есть только в заголовках POSIX: у GNU на этом месте другое
    if block[MAGIC] == *b"ustar\0" && block[PREFIX.start] != 0 {
        path.extend_from_slice(text(&block[PREFIX]));
        path.push(b'/');
    }
    path.extend_from_slice(text(&block[NAME]));
    let link = text(&block[LINK]);
    Ok(Some(Header {
        kind: Kind::new(block[KIND]),
        path,
        link: (!link.is_empty()).then(|| link.to_vec()),
        size: number(&block[SIZE])?.try_into().map_err(|_| BadHeader::Number)?,
        mode: octal(&block[MODE])? as u32,
        mtime: number(&block[MTIME])?,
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
