//! Образец — живой: пакет flate2, из которого кусок переварен.
use flate2::read::MultiGzDecoder;
use flate2::{Compression, Crc, GzBuilder};
use gzip::gunzip;
use std::io::{Read, Write};

fn sample(data: &[u8], limit: usize) -> Option<Vec<u8>> {
    let mut out = Vec::new();
    MultiGzDecoder::new(data).take(limit as u64 + 1).read_to_end(&mut out).ok()?;
    (out.len() <= limit).then_some(out)
}

#[test]
fn same_as_the_original() {
    let mut seed = 8u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    let (mut good, mut refused) = (0, 0);
    for round in 0..4000 {
        let mut data = Vec::new();
        let mut plain = 0;
        for _ in 0..1 + roll(3) {
            let mut head = GzBuilder::new().mtime(roll(1 << 31) as u32);
            if roll(3) == 0 {
                head = head.extra((0..roll(40)).map(|_| roll(256) as u8).collect::<Vec<_>>());
            }
            if roll(3) == 0 {
                head = head.filename(vec![b'n'; roll(20) as usize]);
            }
            if roll(3) == 0 {
                head = head.comment(vec![b'c'; roll(20) as usize]);
            }
            let text: Vec<u8> = (0..roll(300)).map(|_| b"abcdef\n "[roll(8) as usize]).collect();
            plain += text.len();
            let mut writer = head.write(Vec::new(), Compression::new(roll(10) as u32));
            writer.write_all(&text).unwrap();
            let mut part = writer.finish().unwrap();
            if roll(3) == 0 {
                // сумма заголовка: сам пакет её не пишет, но проверяет
                part[3] |= 2;
                let head = head_len(&part);
                let mut crc = Crc::new();
                crc.update(&part[..head]);
                part.splice(head..head, (crc.sum() as u16).to_le_bytes());
            }
            data.extend(part);
        }
        match roll(5) {
            0 => data.truncate(roll(data.len() as u64 + 1) as usize),
            1 | 2 => {
                let place = roll(data.len() as u64) as usize;
                data[place] ^= 1 << roll(8);
            }
            // одни нули в хвосте пакет не терпит, а программа gzip терпит: про них — пример
            3 => data.extend((0..roll(30)).map(|i| (i == 0) as u8 + roll(3) as u8)),
            _ => {}
        }
        let limit = if roll(6) == 0 { roll(plain as u64 + 1) as usize } else { 2000 };
        let ours = gunzip(&data, limit).ok();
        good += ours.is_some() as usize;
        refused += ours.is_none() as usize;
        assert_eq!(ours, sample(&data, limit), "круг {round}");
    }
    assert!(good > 500 && refused > 1000, "мало разнообразия: годных {good}, отказов {refused}");
}

/// Где кончается заголовок, написанный `GzBuilder`.
fn head_len(part: &[u8]) -> usize {
    let mut at = 10;
    if part[3] & 4 != 0 {
        at += 2 + u16::from_le_bytes([part[10], part[11]]) as usize;
    }
    for flag in [8, 16] {
        if part[3] & flag != 0 {
            at += part[at..].iter().position(|b| *b == 0).unwrap() + 1;
        }
    }
    at
}
