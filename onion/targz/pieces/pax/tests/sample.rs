//! Образец — обратное дело: записать пары по правилу и прочесть их назад.
use pax::{last, records};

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
