//! Любой вид и любой кодек обязан вернуть те же байты, а мусор вместо сжатого — не уронить программу.
use uia::codec::{Codec, Effort::Full, LZMA_CODE, LZMA_FOURS, LZMA_TEXT};
use uia::forms::{AS_IS, CALLS, Form, Run, guesses, row};

pub struct Dice(pub u64);
impl Dice {
    pub fn roll(&mut self, n: u64) -> u64 {
        self.0 ^= self.0 << 13; self.0 ^= self.0 >> 7; self.0 ^= self.0 << 17;
        (self.0 >> 11) % n
    }
}

/// Данные, похожие на код, записи, картинку или шум.
fn data(d: &mut Dice, n: usize) -> Vec<u8> {
    let kind = d.roll(5);
    (0..n).map(|i| match kind {
        0 => d.roll(256) as u8,
        1 => [0xE8, 0xE9, 0, 0xFF, 7, 0x40][d.roll(6) as usize],
        2 => if i % 24 < 3 { d.roll(4) as u8 } else { (i / 24) as u8 },
        3 => ((i % 640) * (i / 640) / 9 + d.roll(3) as usize) as u8,
        _ => b"the quick brown fox "[i % 20],
    }).collect()
}

#[test]
fn forms_come_back() {
    let mut d = Dice(7);
    for round in 0..3000 {
        let n = d.roll(3000) as usize;
        let x = data(&mut d, n);
        let mut runs = Vec::new();
        let mut left = n;
        while left > 0 {
            let len = (1 + d.roll(1500) as usize).min(left);
            runs.push(Run { len: len as u32, base: [0, 77, 1 << 20, 1 << 29, 1 << 31, 1 << 40][d.roll(6) as usize] });
            left -= len;
        }
        let w = 1 << d.roll(4);
        let f = Form { calls: d.roll(2) == 1, w, a: (d.roll(12) * w as u64) as u16, b: (d.roll(200) * w as u64) as u32, planes: 1 + d.roll(40) as u16 };
        for f in [f, CALLS, AS_IS] {
            let mut y = x.clone();
            f.apply(&mut y, &runs);
            f.undo(&mut y, &runs);
            assert_eq!(x, y, "{round} {f:?}");
        }
    }
}

#[test]
fn codecs_come_back() {
    let mut d = Dice(11);
    for _ in 0..60 {
        let n = d.roll(60000) as usize;
        let x = data(&mut d, n);
        for c in [Codec::Raw, Codec::Zstd, LZMA_CODE, LZMA_TEXT, LZMA_FOURS, Codec::Ppm] {
            let base = if c.takes_base() && d.roll(2) == 1 { let k = d.roll(50000) as usize; data(&mut d, k) } else { vec![] };
            let mut y = c.pack(&x, &base, Full);
            assert_eq!(c.unpack(&y, n, &base).as_ref(), Some(&x), "{c:?} {n}");
            if y.is_empty() { continue }
            let i = d.roll(y.len() as u64) as usize;  // порча: можно вернуть другое или отказаться, но не упасть
            y[i] ^= 1 << d.roll(8);
            let _ = c.unpack(&y, n, &base);
            let _ = c.unpack(&y[..i], n, &base);
            let _ = c.unpack(&y, n, &x[..n / 2]);
        }
    }
}

/// Архив обязан сам увидеть записи по 24 байта и строки картинки.
#[test]
fn sees_the_shape() {
    let mut d = Dice(3);
    let records: Vec<u8> = (0..4000u64).flat_map(|i| { let mut r = [0; 24]; r[..8].copy_from_slice(&(i * 4096 + d.roll(9)).to_le_bytes()); r[8..16].copy_from_slice(&(8 + (d.roll(3) << 32)).to_le_bytes()); r[16..].copy_from_slice(&(i * 16).to_le_bytes()); r }).collect();
    let size = |f: Form, x: &[u8]| { let mut y = x.to_vec(); f.apply(&mut y, &[Run { len: x.len() as u32, base: 0 }]); Codec::Zstd.pack(&y, &[], Full).len() };
    let best = guesses(&records).into_iter().min_by_key(|&f| size(f, &records)).unwrap();
    assert_eq!((best.a, best.planes), (24, 24), "{best:?}");
    assert!(size(best, &records) * 2 < size(AS_IS, &records));
    let picture: Vec<u8> = (0..300_000usize).flat_map(|i| { let (r, c) = (i / 750, i % 750); (((r * c) / 7 + 40 * ((c / 60) % 2) + d.roll(3) as usize) as u16).to_le_bytes() }).collect();
    assert_eq!(row(&picture, Form { w: 2, a: 2, planes: 2, ..AS_IS }), Some(1500));
}

/// Со сдвинутым и слегка изменённым образцом упаковка меньше в разы.
#[test]
fn base_helps() {
    let mut d = Dice(5);
    let base: Vec<u8> = (0..100_000).map(|_| d.roll(256) as u8).collect();
    let mut x = base[777..90_000].to_vec();
    for i in (0..x.len()).step_by(900) { x[i] ^= 1 }
    assert!(LZMA_CODE.pack(&x, &base, Full).len() * 20 < LZMA_CODE.pack(&x, &[], Full).len());
}
