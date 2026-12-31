//! Образец — обратное дело: записать по правилу и прочесть назад.
use pax::{last, records, time};

fn write(key: &[u8], value: &[u8]) -> Vec<u8> {
    let rest = key.len() + value.len() + 3;
    let len = (rest..).find(|len| rest + len.to_string().len() == *len).unwrap();
    [len.to_string().as_bytes(), b" ", key, b"=", value, b"\n"].concat()
}

#[test]
fn reads_what_was_written() {
    let mut seed = 3u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    for _ in 0..2000 {
        let pairs: Vec<(Vec<u8>, Vec<u8>)> = (0..roll(5))
            .map(|_| {
                let key = [&b"path"[..], b"size", b"mtime", b"SCHILY.xattr.user.a"][roll(4) as usize].to_vec();
                let value = (0..roll(120)).map(|_| b"ab/=\n 1\xc3\xa9"[roll(9) as usize]).collect();
                (key, value)
            })
            .collect();
        let data: Vec<u8> = pairs.iter().flat_map(|(k, v)| write(k, v)).collect();
        let found = records(&data).unwrap();
        assert!(found.iter().zip(&pairs).all(|(a, b)| (a.0, a.1) == (&b.0[..], &b.1[..])) && found.len() == pairs.len());
        for key in ["path", "size"] {
            let want = pairs.iter().rev().find(|(k, _)| k == key.as_bytes()).map(|(_, v)| &v[..]);
            assert_eq!(last(&found, key), want);
        }
        if !data.is_empty() {
            assert!(records(&data[..data.len() - 1]).is_err(), "обрезанная запись принята");
        }
    }
}

#[test]
fn reads_the_time_that_was_written() {
    let mut seed = 4u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    for _ in 0..5000 {
        // время в миллиардных долях секунды, от 1970 года в обе стороны
        let (whole, digits) = (roll(1 << 31) >> roll(31), roll(10) as usize);
        let part = roll(1 << 31) % 10u64.pow(digits as u32);
        let sign = if roll(2) == 0 { "-" } else { "" };
        let text = if digits == 0 { format!("{sign}{whole}") } else { format!("{sign}{whole}.{part:0digits$}") };
        let nanos = whole as i128 * 1_000_000_000 + part as i128 * 10i128.pow(9 - digits as u32);
        let nanos = if sign == "-" { -nanos } else { nanos };
        let (seconds, rest) = time(text.as_bytes()).unwrap();
        assert!(rest < 1_000_000_000, "{text}: {rest}");
        assert_eq!(seconds as i128 * 1_000_000_000 + rest as i128, nanos, "{text}");
    }
}
