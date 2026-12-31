use bits::{BitReader, Short};

/// Самый длинный код в DEFLATE.
const LONGEST: usize = 15;

/// Таких длин у кодов быть не может: их больше, чем помещается, или код длиннее 15 бит.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct BadLengths;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum NoSymbol {
    /// Данные кончились посреди кода.
    Short,
    /// Такого кода нет: набор неполный.
    Unknown,
}

impl From<Short> for NoSymbol {
    fn from(_: Short) -> Self {
        NoSymbol::Short
    }
}

#[derive(Clone, Debug)]
pub struct Huffman {
    /// Сколько кодов каждой длины.
    count: [u16; LONGEST + 1],
    /// Знаки в порядке кодов.
    symbols: Vec<u16>,
    /// Сколько самых длинных кодов осталось незанятыми.
    free: i32,
}

impl Huffman {
    /// `lengths[знак]` — длина его кода, 0 — знак не встречается.
    pub fn new(lengths: &[u8]) -> Result<Huffman, BadLengths> {
        let mut count = [0; LONGEST + 1];
        for &len in lengths {
            *count.get_mut(len as usize).ok_or(BadLengths)? += 1;
        }
        let mut free = 1;
        let mut start = [0; LONGEST + 2];
        for len in 1..=LONGEST {
            free = free * 2 - count[len] as i32;
            if free < 0 {
                return Err(BadLengths);
            }
            start[len + 1] = start[len] + count[len] as usize;
        }
        let mut symbols = vec![0; start[LONGEST + 1]];
        for (symbol, &len) in lengths.iter().enumerate() {
            if len != 0 {
                symbols[start[len as usize]] = symbol as u16;
                start[len as usize] += 1;
            }
        }
        Ok(Huffman { count, symbols, free })
    }

    /// Значит ли что-нибудь любая цепочка бит.
    pub fn is_full(&self) -> bool {
        self.free == 0
    }

    /// Длина самого длинного кода; 0 — кодов нет.
    pub fn longest(&self) -> usize {
        (1..=LONGEST).rfind(|&len| self.count[len] != 0).unwrap_or(0)
    }

    pub fn decode(&self, input: &mut BitReader) -> Result<u16, NoSymbol> {
        let mut code = 0;
        let mut first = 0;
        let mut index = 0;
        for count in &self.count[1..] {
            let count = *count as usize;
            code |= input.bits(1)? as usize;
            if code < first + count {
                return Ok(self.symbols[index + code - first]);
            }
            index += count;
            first = (first + count) << 1;
            code <<= 1;
        }
        Err(NoSymbol::Unknown)
    }
}
