//! Take it when: a compression or binary format reads and writes bit fields or Huffman codes.
//! Call: `bits::Writer::new(msb)`: `put(v, n)`, `code(c, len)`, `align()`, `finish()`; `Reader::new(data, msb)`: `get(n) -> Option<u32>`, `align()`; `lengths(&freqs, max) -> Vec<u8>`; `codes(&lengths)`; `Decoder::new(&lengths)?.read(&mut r)`.
//! Promises: LSB-first (DEFLATE, GIF) or MSB-first (bzip2, JPEG) order, 0..=32 bits a call; `finish` zero-pads the last byte;
//!   `code` sends a Huffman code highest bit first in either order; `lengths` is optimal under the limit (0 for unused, 1 for a
//!   lone symbol); `codes` is canonical as RFC 1951; `Decoder` takes incomplete codes, rejects over-subscribed ones (None).
//! Does not promise: the same lengths as a given program on ties, streaming input, speed for huge alphabets.
//! Example:
//!   let mut w = kit::bits::Writer::new(false);
//!   w.put(5, 3);
//!   assert_eq!(w.finish(), [5]);
//! From: RFC 1951 and the package-merge algorithm.
//! Checked: inflating python3 zlib streams with `Reader` and `Decoder`, round trips, exhaustive search for the cost of `lengths`.

pub struct Writer {
    out: Vec<u8>,
    msb: bool,
    /// bits used in the last byte, 0..8
    used: u32,
}

impl Writer {
    pub fn new(msb: bool) -> Writer {
        Writer { out: Vec::new(), msb, used: 0 }
    }
    fn bit(&mut self, b: u32) {
        if self.used == 0 {
            self.out.push(0);
        }
        let shift = if self.msb { 7 - self.used } else { self.used };
        *self.out.last_mut().unwrap() |= (b as u8 & 1) << shift;
        self.used = (self.used + 1) % 8;
    }
    /// the low `n` bits of `v`
    pub fn put(&mut self, v: u32, n: u32) {
        for i in 0..n {
            self.bit(v >> if self.msb { n - 1 - i } else { i });
        }
    }
    pub fn code(&mut self, code: u32, len: u8) {
        (0..len).rev().for_each(|i| self.bit(code >> i));
    }
    pub fn align(&mut self) {
        self.used = 0;
    }
    pub fn finish(self) -> Vec<u8> {
        self.out
    }
}

pub struct Reader<'a> {
    data: &'a [u8],
    msb: bool,
    /// position in bits
    pub pos: usize,
}

impl<'a> Reader<'a> {
    pub fn new(data: &'a [u8], msb: bool) -> Reader<'a> {
        Reader { data, msb, pos: 0 }
    }
    fn bit(&mut self) -> Option<u32> {
        let byte = *self.data.get(self.pos / 8)?;
        let shift = if self.msb { 7 - self.pos % 8 } else { self.pos % 8 };
        self.pos += 1;
        Some(u32::from(byte >> shift) & 1)
    }
    /// None when the data ends first
    pub fn get(&mut self, n: u32) -> Option<u32> {
        let mut v = 0;
        for i in 0..n {
            let b = self.bit()?;
            v |= b << if self.msb { n - 1 - i } else { i };
        }
        Some(v)
    }
    pub fn align(&mut self) {
        self.pos = self.pos.div_ceil(8) * 8;
    }
}

pub fn lengths(freqs: &[u64], max: u8) -> Vec<u8> {
    let mut out = vec![0; freqs.len()];
    let mut leaves: Vec<(u64, Vec<usize>)> = (0..freqs.len()).filter(|&i| freqs[i] > 0).map(|i| (freqs[i], vec![i])).collect();
    leaves.sort_by_key(|l| l.0);
    if leaves.len() < 2 {
        leaves.iter().for_each(|l| out[l.1[0]] = 1);
        return out;
    }
    assert!(leaves.len() as u64 <= 1u64 << max.min(63), "too many symbols for the limit");
    let mut list = leaves.clone();
    for _ in 1..max {
        let mut next = leaves.clone();
        next.extend(list.chunks_exact(2).map(|p| (p[0].0 + p[1].0, [&p[0].1[..], &p[1].1[..]].concat())));
        next.sort_by_key(|l| l.0);
        list = next;
    }
    list.iter().take(2 * leaves.len() - 2).flat_map(|l| &l.1).for_each(|&s| out[s] += 1);
    out
}

fn counts(lengths: &[u8]) -> [u32; 33] {
    let mut count = [0; 33];
    lengths.iter().filter(|&&l| l > 0).for_each(|&l| count[l as usize] += 1);
    count
}

pub fn codes(lengths: &[u8]) -> Vec<u32> {
    let count = counts(lengths);
    let mut next = [0u32; 33];
    for l in 1..33 {
        next[l] = next[l - 1].wrapping_add(count[l - 1]) << 1;
    }
    lengths
        .iter()
        .map(|&l| {
            if l == 0 {
                return 0;
            }
            next[l as usize] += 1;
            next[l as usize] - 1
        })
        .collect()
}

pub struct Decoder {
    count: [u32; 33],
    /// symbols in code order
    symbols: Vec<u16>,
}

impl Decoder {
    pub fn new(lengths: &[u8]) -> Option<Decoder> {
        let count = counts(lengths);
        let mut free = 1u64;
        for &c in &count[1..] {
            free = (free * 2).min(1 << 40).checked_sub(u64::from(c))?;
        }
        let mut symbols: Vec<u16> = (0..lengths.len() as u16).filter(|&s| lengths[s as usize] > 0).collect();
        symbols.sort_by_key(|&s| lengths[s as usize]);
        Some(Decoder { count, symbols })
    }
    /// None at the end of data or on a code that is not used
    pub fn read(&self, r: &mut Reader) -> Option<u16> {
        let (mut code, mut first, mut index) = (0u64, 0u64, 0u64);
        for &count in &self.count[1..] {
            code |= u64::from(r.get(1)?);
            let count = u64::from(count);
            if code - first < count {
                return Some(self.symbols[(index + code - first) as usize]);
            }
            index += count;
            first = (first + count) << 1;
            code <<= 1;
        }
        None
    }
}
