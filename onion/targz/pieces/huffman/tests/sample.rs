//! Образец: выписать все коды строками из нулей и единиц и искать прочитанное в списке.
use bits::BitReader;
use huffman::{Huffman, NoSymbol};

/// Коды по правилу RFC 1951: короткие раньше длинных, при равной длине — по порядку знаков.
fn sample(lengths: &[u8]) -> Option<Vec<(String, u16)>> {
    let mut codes = Vec::new();
    let mut code = 0u32;
    for len in 1..=15 {
        code <<= 1;
        for (symbol, _) in lengths.iter().enumerate().filter(|(_, l)| **l as usize == len) {
            if code >> len != 0 {
                return None;
            }
            codes.push((format!("{code:0len$b}"), symbol as u16));
            code += 1;
        }
    }
    Some(codes)
}

#[test]
fn same_as_sample() {
    let mut seed = 99u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    let (mut good, mut full) = (0, 0);
    for round in 0..3000 {
        let most = 1 + round / 2 % 15;
        let lengths: Vec<u8> = if round % 2 == 0 {
            (0..1 + roll(20)).map(|_| roll(most + 1) as u8).collect()
        } else {
            // полный набор: начать с двух кодов и делить любой надвое
            let mut lengths = vec![1, 1];
            for _ in 0..roll(40) {
                let split = lengths.remove(roll(lengths.len() as u64) as usize);
                let parts: &[u8] = if split == 0 || split as u64 >= most { &[split, 0] } else { &[split + 1, split + 1] };
                lengths.splice(..0, parts.iter().copied());
            }
            lengths
        };
        let Some(codes) = sample(&lengths) else {
            assert!(Huffman::new(&lengths).is_err(), "{lengths:?}");
            continue;
        };
        let ours = Huffman::new(&lengths).unwrap();
        let busy: f64 = codes.iter().map(|(c, _)| 0.5f64.powi(c.len() as i32)).sum();
        let longest = codes.iter().map(|(c, _)| c.len()).max().unwrap_or(0);
        assert_eq!((ours.is_full(), ours.longest()), (busy == 1.0, longest));
        good += 1;
        full += ours.is_full() as usize;

        let data: Vec<u8> = (0..12).map(|_| roll(256) as u8).collect();
        let text: String = data.iter().flat_map(|b| (0..8).map(move |i| if b >> i & 1 == 1 { '1' } else { '0' })).collect();
        let (mut input, mut at) = (BitReader::new(&data), 0);
        loop {
            let want = match codes.iter().find(|(c, _)| text[at..].starts_with(c.as_str())) {
                Some((c, symbol)) => {
                    at += c.len();
                    Ok(*symbol)
                }
                None if text.len() - at < 15 => Err(NoSymbol::Short),
                None => Err(NoSymbol::Unknown),
            };
            let got = ours.decode(&mut input);
            assert_eq!(got, want, "{lengths:?}, место {at}");
            if got.is_err() {
                break;
            }
        }
    }
    assert!(good > 1000 && full > 1000, "мало годных кодов: {good}, полных {full}");
}
