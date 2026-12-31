//! Образец: деление столбиком, бит за битом. Медленно, зато ясно.
use crc32::{Crc32, crc32};

fn sample(data: &[u8]) -> u32 {
    let mut rest = u32::MAX;
    for &byte in data {
        rest ^= byte as u32;
        for _ in 0..8 {
            rest = if rest & 1 == 1 { (rest >> 1) ^ 0xEDB8_8320 } else { rest >> 1 };
        }
    }
    !rest
}

fn noise(n: usize, mut seed: u64) -> Vec<u8> {
    let mut step = || {
        seed ^= seed << 13;
        seed ^= seed >> 7;
        seed ^= seed << 17;
        (seed >> 32) as u8
    };
    (0..n).map(|_| step()).collect()
}

#[test]
fn same_as_sample() {
    for n in 0..200 {
        let data = noise(n, 1 + n as u64);
        assert_eq!(crc32(&data), sample(&data), "длина {n}");
    }
}

#[test]
fn any_split_is_the_same() {
    let data = noise(100, 7);
    for cut in 0..=data.len() {
        let mut crc = Crc32::new();
        crc.update(&data[..cut]);
        crc.update(&data[cut..]);
        assert_eq!((crc.sum(), crc.amount()), (sample(&data), 100), "разрез {cut}");
    }
}
