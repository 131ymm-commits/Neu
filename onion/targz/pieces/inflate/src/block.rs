use crate::codes::{DISTANCE, LENGTH, ORDER};
use crate::output::Output;
use bits::{BitReader, Short};
use huffman::{Huffman, NoSymbol};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BadDeflate {
    /// Данные кончились раньше последнего блока.
    Short,
    /// Поток нарушает RFC 1951.
    Broken,
    /// Повтор начинается раньше самих данных.
    TooFar,
    /// Распакованное больше разрешённого.
    TooBig,
}

impl From<Short> for BadDeflate {
    fn from(_: Short) -> Self {
        BadDeflate::Short
    }
}

impl From<NoSymbol> for BadDeflate {
    fn from(why: NoSymbol) -> Self {
        match why {
            NoSymbol::Short => BadDeflate::Short,
            NoSymbol::Unknown => BadDeflate::Broken,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Inflated {
    pub bytes: Vec<u8>,
    /// Сколько байт входа занял поток.
    pub used: usize,
}

/// Распаковать поток DEFLATE с начала `data`; больше `limit` байт не выдавать.
pub fn inflate(data: &[u8], limit: usize) -> Result<Inflated, BadDeflate> {
    let mut input = BitReader::new(data);
    let mut out = Output::new(limit);
    loop {
        let last = input.bits(1)? == 1;
        match input.bits(2)? {
            0 => stored(&mut input, &mut out)?,
            1 => {
                let (symbols, distances) = fixed();
                compressed(&mut input, &mut out, &symbols, &distances)?;
            }
            2 => {
                let (symbols, distances) = dynamic(&mut input)?;
                compressed(&mut input, &mut out, &symbols, &distances)?;
            }
            _ => return Err(BadDeflate::Broken),
        }
        if last {
            return Ok(Inflated { bytes: out.into_bytes(), used: input.position() });
        }
    }
}

/// Блок без сжатия: длина, она же наоборот, и сами байты.
fn stored(input: &mut BitReader, out: &mut Output) -> Result<(), BadDeflate> {
    let head = input.bytes(4)?;
    let len = u16::from_le_bytes([head[0], head[1]]);
    let check = u16::from_le_bytes([head[2], head[3]]);
    if len != !check {
        return Err(BadDeflate::Broken);
    }
    out.extend(input.bytes(len as usize)?)
}

/// Коды, о которых договорились заранее.
fn fixed() -> (Huffman, Huffman) {
    let mut lengths = [8; 288];
    lengths[144..256].fill(9);
    lengths[256..280].fill(7);
    (code(&lengths), code(&[5; 32]))
}

fn code(lengths: &[u8]) -> Huffman {
    Huffman::new(lengths).expect("длины из стандарта годные")
}

/// Коды, записанные в начале блока, — сами сжатые.
fn dynamic(input: &mut BitReader) -> Result<(Huffman, Huffman), BadDeflate> {
    let symbols = input.bits(5)? as usize + 257;
    let distances = input.bits(5)? as usize + 1;
    let given = input.bits(4)? as usize + 4;
    if symbols > 286 || distances > 30 {
        return Err(BadDeflate::Broken);
    }
    let mut lengths = [0; 19];
    for &place in &ORDER[..given] {
        lengths[place] = input.bits(3)? as u8;
    }
    let code = checked(&lengths, 0)?;

    let mut lengths = Vec::with_capacity(symbols + distances);
    while lengths.len() < symbols + distances {
        let (value, times) = match code.decode(input)? {
            16 => (*lengths.last().ok_or(BadDeflate::Broken)?, 3 + input.bits(2)?),
            17 => (0, 3 + input.bits(3)?),
            18 => (0, 11 + input.bits(7)?),
            len => (len as u8, 1),
        };
        lengths.extend(std::iter::repeat_n(value, times as usize));
    }
    if lengths.len() != symbols + distances {
        return Err(BadDeflate::Broken);
    }
    Ok((checked(&lengths[..symbols], 1)?, checked(&lengths[symbols..], 1)?))
}

/// Неполный набор кодов годится, только если в нём нет кода длиннее `longest`.
fn checked(lengths: &[u8], longest: usize) -> Result<Huffman, BadDeflate> {
    let code = Huffman::new(lengths).map_err(|_| BadDeflate::Broken)?;
    if !code.is_full() && (longest == 0 || code.longest() > longest) {
        return Err(BadDeflate::Broken);
    }
    Ok(code)
}

fn compressed(input: &mut BitReader, out: &mut Output, symbols: &Huffman, distances: &Huffman) -> Result<(), BadDeflate> {
    loop {
        let symbol = symbols.decode(input)?;
        match symbol {
            0..=255 => out.extend(&[symbol as u8])?,
            256 => return Ok(()),
            _ => {
                let &(start, extra) = LENGTH.get(symbol as usize - 257).ok_or(BadDeflate::Broken)?;
                let len = start as u32 + input.bits(extra)?;
                let &(start, extra) = DISTANCE.get(distances.decode(input)? as usize).ok_or(BadDeflate::Broken)?;
                let distance = start as u32 + input.bits(extra)?;
                out.repeat(distance as usize, len as usize)?;
            }
        }
    }
}
