//! Образец — живой: пакет miniz_oxide, из которого кусок переварен.
use inflate::inflate;
use miniz_oxide::deflate::compress_to_vec;
use miniz_oxide::inflate::TINFLStatus;
use miniz_oxide::inflate::core::inflate_flags::TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF;
use miniz_oxide::inflate::core::{DecompressorOxide, decompress};

/// Распакованное и сколько байт входа занял поток.
fn sample(data: &[u8], limit: usize) -> Option<(Vec<u8>, usize)> {
    let mut out = vec![0; limit];
    let (status, used, len) =
        decompress(&mut DecompressorOxide::new(), data, &mut out, 0, TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF);
    out.truncate(len);
    (status == TINFLStatus::Done).then_some((out, used))
}

#[test]
fn same_as_the_original() {
    let mut seed = 42u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    let (mut good, mut refused) = (0, 0);
    for round in 0..4000 {
        // буквы поровну; а в последнем случае каждая следующая вдвое реже прежней: у редких тогда самые длинные коды
        let letters = [2, 4, 30, 256, 0][round % 5];
        let len = if roll(20) == 0 { roll(60_000) } else { roll(600) };
        let mut letter = || if letters == 0 { (roll(1 << 30) as u32 | 1 << 30).trailing_zeros() as u8 } else { roll(letters) as u8 };
        let mut plain: Vec<u8> = (0..len).map(|_| letter()).collect();
        if len > 50 && roll(2) == 0 {
            // далёкие и длинные повторы
            let from = roll(len - 40) as usize;
            let part = plain[from..(from + 1 + roll(400) as usize).min(len as usize)].to_vec();
            plain.extend(part);
        }
        let mut data = compress_to_vec(&plain, [0, 1, 6, 9][roll(4) as usize]);
        match roll(5) {
            0 => data.truncate(roll(data.len() as u64 + 1) as usize),
            1 | 2 => {
                // ошибки чаще в начале: там описаны коды
                let place = roll(data.len().min(80) as u64) as usize;
                data[place] ^= 1 << roll(8);
            }
            3 => data.extend_from_slice(b"tail"),
            _ => {}
        }
        let limit = if roll(6) == 0 { roll(len + 1) as usize } else { plain.len() + 300 };
        let ours = inflate(&data, limit).ok().map(|found| (found.bytes, found.used));
        good += ours.is_some() as usize;
        refused += ours.is_none() as usize;
        assert_eq!(ours, sample(&data, limit), "круг {round}");
    }
    assert!(good > 1500 && refused > 500, "мало разнообразия: годных {good}, отказов {refused}");
}

/// Блок без сжатия во всё окно, а за ним — случайные знаки кодов, о которых договорились заранее:
/// среди них есть повторы на любое расстояние и любой длины.
#[test]
fn every_length_and_distance_same_as_the_original() {
    let mut seed = 6u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    let window: Vec<u8> = (0..32_768).map(|_| roll(256) as u8).collect();
    let mut good = 0;
    for round in 0..1500 {
        let mut data = vec![0, 0x00, 0x80, 0xff, 0x7f];
        data.extend(&window);
        data.push(0b011 | (roll(32) as u8) << 3);
        data.extend((0..300).map(|_| roll(256) as u8));
        let ours = inflate(&data, 60_000).ok().map(|found| (found.bytes, found.used));
        good += ours.is_some() as usize;
        assert_eq!(ours, sample(&data, 60_000), "круг {round}");
    }
    assert!(good > 200, "мало годных: {good}");
}
