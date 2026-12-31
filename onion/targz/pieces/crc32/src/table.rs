//! Таблицы деления. `TABLE[0][b]` — остаток для байта `b`, `TABLE[k][b]` — для него же с `k` нулями следом.

/// Многочлен CRC-32, младший бит первым.
const POLY: u32 = 0xEDB8_8320;

pub(crate) static TABLE: [[u32; 256]; 8] = tables();

const fn tables() -> [[u32; 256]; 8] {
    let mut table = [[0; 256]; 8];
    let mut byte = 0;
    while byte < 256 {
        let mut rest = byte as u32;
        let mut bit = 0;
        while bit < 8 {
            rest = if rest & 1 == 1 { (rest >> 1) ^ POLY } else { rest >> 1 };
            bit += 1;
        }
        table[0][byte] = rest;
        byte += 1;
    }
    let mut k = 1;
    while k < 8 {
        let mut byte = 0;
        while byte < 256 {
            let rest = table[k - 1][byte];
            table[k][byte] = (rest >> 8) ^ table[0][(rest & 0xff) as usize];
            byte += 1;
        }
        k += 1;
    }
    table
}
