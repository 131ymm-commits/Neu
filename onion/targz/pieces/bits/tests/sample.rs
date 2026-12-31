//! Образец: разложить все данные в список бит и брать из него по порядку.
use bits::BitReader;

struct Sample {
    bits: Vec<bool>,
    at: usize,
}

impl Sample {
    fn new(data: &[u8]) -> Self {
        Sample { bits: data.iter().flat_map(|b| (0..8).map(move |i| b >> i & 1 == 1)).collect(), at: 0 }
    }

    fn bits(&mut self, n: usize) -> Option<u32> {
        let part = self.bits.get(self.at..self.at + n)?;
        self.at += n;
        Some(part.iter().rev().fold(0, |value, &bit| value << 1 | bit as u32))
    }

    fn bytes(&mut self, n: usize) -> Option<Vec<u8>> {
        self.at = self.at.div_ceil(8) * 8;
        (0..n).map(|_| self.bits(8).map(|b| b as u8)).collect()
    }
}

#[test]
fn same_as_sample() {
    let mut seed = 12345u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    for _ in 0..300 {
        let data: Vec<u8> = (0..roll(60)).map(|_| roll(256) as u8).collect();
        let (mut ours, mut sample) = (BitReader::new(&data), Sample::new(&data));
        loop {
            if roll(8) == 0 {
                let n = roll(5) as usize;
                let (a, b) = (ours.bytes(n).ok().map(<[u8]>::to_vec), sample.bytes(n));
                assert_eq!(a, b);
                if b.is_none() {
                    break;
                }
            } else {
                let n = roll(33) as usize;
                let (a, b) = (ours.bits(n as u32).ok(), sample.bits(n));
                assert_eq!(a, b, "{n} бит");
                if b.is_none() {
                    break;
                }
            }
            assert_eq!(ours.position(), sample.at.div_ceil(8));
        }
    }
}
