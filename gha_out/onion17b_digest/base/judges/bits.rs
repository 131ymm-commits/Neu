use kit::bits::*;
use std::io::Write;
use std::process::{Command, Stdio};

fn rand(r: &mut u64) -> u64 {
    *r = r.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    *r >> 33
}

/// raw DEFLATE decoder built on the piece
fn inflate(data: &[u8]) -> Option<Vec<u8>> {
    const LB: [u32; 29] = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
    const DB: [u32; 30] = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
    let mut r = Reader::new(data, false);
    let mut out = Vec::new();
    loop {
        let last = r.get(1)?;
        let kind = r.get(2)?;
        if kind == 0 {
            r.align();
            let n = r.get(16)?;
            r.get(16)?;
            for _ in 0..n {
                out.push(r.get(8)? as u8);
            }
        } else {
            let (lit, dist) = if kind == 1 {
                let l: Vec<u8> = (0..288).map(|i| if i < 144 { 8 } else if i < 256 { 9 } else if i < 280 { 7 } else { 8 }).collect();
                (l, vec![5; 30])
            } else {
                let (hl, hd, hc) = (r.get(5)? + 257, r.get(5)? + 1, r.get(4)? + 4);
                let mut cl = [0u8; 19];
                for &i in &[16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15][..hc as usize] {
                    cl[i] = r.get(3)? as u8;
                }
                let d = Decoder::new(&cl)?;
                let mut all = Vec::new();
                while all.len() < (hl + hd) as usize {
                    match d.read(&mut r)? {
                        16 => {
                            let p = *all.last()?;
                            all.extend(std::iter::repeat_n(p, 3 + r.get(2)? as usize));
                        }
                        17 => all.extend(std::iter::repeat_n(0, 3 + r.get(3)? as usize)),
                        18 => all.extend(std::iter::repeat_n(0, 11 + r.get(7)? as usize)),
                        s => all.push(s as u8),
                    }
                }
                let dist = all.split_off(hl as usize);
                (all, dist)
            };
            let (lit, dist) = (Decoder::new(&lit)?, Decoder::new(&dist)?);
            loop {
                let s = lit.read(&mut r)? as usize;
                if s < 256 {
                    out.push(s as u8);
                    continue;
                }
                if s == 256 {
                    break;
                }
                let i = s - 257;
                let len = LB[i] + r.get(if i < 8 || i == 28 { 0 } else { (i as u32 - 4) / 4 })?;
                let d = dist.read(&mut r)? as usize;
                let back = DB[d] + r.get((d as u32 / 2).saturating_sub(1))?;
                for _ in 0..len {
                    out.push(out[out.len() - back as usize]);
                }
            }
        }
        if last == 1 {
            return Some(out);
        }
    }
}

#[test]
fn inflates_zlib_streams() {
    let mut r = 5;
    let mut inputs: Vec<Vec<u8>> = vec![vec![], b"a".to_vec(), b"abcabcabcabc hello hello".to_vec(), vec![0; 5000]];
    inputs.push((0..3000).map(|_| rand(&mut r) as u8).collect());
    inputs.push((0..20000).map(|_| b"etaoin shrdlu"[(rand(&mut r) % 13 * rand(&mut r) % 13) as usize]).collect());
    for data in &inputs {
        for level in ["0", "1", "9"] {
            let script = "import sys,zlib\nc=zlib.compressobj(int(sys.argv[1]),zlib.DEFLATED,-15)\nsys.stdout.buffer.write(c.compress(sys.stdin.buffer.read())+c.flush())";
            let mut c = Command::new("python3").args(["-c", script, level]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
            c.stdin.take().unwrap().write_all(data).unwrap();
            let z = c.wait_with_output().unwrap().stdout;
            assert_eq!(inflate(&z).as_ref(), Some(data), "level {level}, {} bytes", data.len());
        }
    }
}

#[test]
fn round_trips_both_orders() {
    for msb in [false, true] {
        let mut r = 11;
        let items: Vec<(u32, u32)> = (0..500).map(|i| (rand(&mut r) as u32, i % 33)).collect();
        let mask = |v: u32, n: u32| if n == 32 { v } else { v & ((1 << n) - 1) };
        let mut w = Writer::new(msb);
        items.iter().for_each(|&(v, n)| w.put(v, n));
        w.align();
        w.put(0xab, 8);
        w.code(0b110, 3);
        let data = w.finish();
        let mut rd = Reader::new(&data, msb);
        for &(v, n) in &items {
            assert_eq!(rd.get(n), Some(mask(v, n)));
        }
        rd.align();
        assert_eq!(rd.get(8), Some(0xab));
        assert_eq!([rd.get(1), rd.get(1), rd.get(1)], [Some(1), Some(1), Some(0)]);
        assert_eq!(rd.get(6), None);
    }
    let mut w = Writer::new(true);
    w.put(5, 3);
    assert_eq!(w.finish(), [0xa0]);
}

/// least cost over every multiset of lengths that satisfies Kraft, longest codes to rarest symbols
fn best(f: &[u64], max: u8, min: u8, room: u64) -> u64 {
    let Some((&x, rest)) = f.split_first() else { return 0 };
    (min..=max)
        .filter(|&l| (1u64 << (max - l)) <= room)
        .map(|l| best(rest, max, l, room - (1 << (max - l))).saturating_add(x * u64::from(l)))
        .min()
        .unwrap_or(u64::MAX)
}

#[test]
fn lengths_are_optimal_and_decodable() {
    let mut r = 3;
    for case in 0..300 {
        let n = 2 + case % 8;
        let max = [4, 5, 7, 15][case % 4].max((usize::BITS - (n - 1).leading_zeros()) as u8);
        let f: Vec<u64> = (0..n).map(|_| 1 + rand(&mut r) % if case % 2 == 0 { 10 } else { 1000 } * (1 + rand(&mut r) % 30).pow(2)).collect();
        let l = lengths(&f, max);
        let cost: u64 = f.iter().zip(&l).map(|(&f, &l)| f * u64::from(l)).sum();
        let mut sorted = f.clone();
        sorted.sort_by(|a, b| b.cmp(a));
        assert_eq!(cost, best(&sorted, max, 1, 1 << max), "{f:?} {max} {l:?}");
        assert!(l.iter().all(|&l| l <= max));
        let (c, d) = (codes(&l), Decoder::new(&l).unwrap());
        for msb in [false, true] {
            let mut w = Writer::new(msb);
            (0..n).for_each(|i| w.code(c[i], l[i]));
            let data = w.finish();
            let mut rd = Reader::new(&data, msb);
            for i in 0..n {
                assert_eq!(d.read(&mut rd), Some(i as u16));
            }
        }
    }
    assert_eq!(lengths(&[0, 7, 0], 15), [0, 1, 0]);
    assert_eq!(lengths(&[0, 0], 15), [0, 0]);
    // RFC 1951 section 3.2.2
    assert_eq!(codes(&[3, 3, 3, 3, 3, 2, 4, 4]), [2, 3, 4, 5, 6, 0, 14, 15]);
    assert!(Decoder::new(&[1, 1, 1]).is_none());
    assert!(Decoder::new(&[2, 2, 2, 2, 2]).is_none());
    let d = Decoder::new(&[2, 0]).unwrap();
    assert_eq!(d.read(&mut Reader::new(&[0xff; 8], false)), None);
    assert_eq!(d.read(&mut Reader::new(&[], false)), None);
}
