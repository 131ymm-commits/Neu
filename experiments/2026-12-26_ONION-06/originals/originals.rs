//! Семь функций клонов дословно (издатель storytold, набор ArtCraft; лицензии MIT и Apache-2.0) и счёт по ним.
//! Нужны как мерка: ответы кусков из базы сверяются с ответами настоящих функций, а не с моим пересказом.
//! Тексты взяты из gha_out/onion05_count/pairs.json, адрес каждой функции — над ней.

mod v_id {
    // vectorcraft:crates/plugins/src/manifest.rs
    pub fn valid_id(id: &str) -> bool {
        (1..=64).contains(&id.len()) && id.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b'-'))
    }
}

mod a_id {
    // anicraft:crates/plugins/src/manifest.rs
    pub fn valid_id(id: &str) -> bool {
        (1..=64).contains(&id.len()) && id.bytes().all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b))
    }
}

mod light {
    // lightcraft:crates/denoise-core/src/archive.rs
    pub fn u32_at(b: &[u8], at: usize) -> Option<u32> {
        Some(u32::from_le_bytes(b.get(at..at.checked_add(4)?)?.try_into().ok()?))
    }
}

mod any {
    // craft-anything:crates/formats/src/unreal_sound.rs
    pub fn le_u16(b: &[u8], at: usize) -> Option<u16> {
        Some(u16::from_le_bytes(b.get(at..at.checked_add(2)?)?.try_into().ok()?))
    }
}

mod pdf {
    // pdfcraft:crates/print/src/font_names.rs
    pub fn u16_at(bytes: &[u8], at: usize) -> Option<u16> {
        Some(u16::from_be_bytes(bytes.get(at..at.checked_add(2)?)?.try_into().ok()?))
    }
}

mod v_roman {
    // vectorcraft:crates/doc/src/text/tabs_lists.rs
    pub fn roman(mut n: u32) -> String {
        const DIGITS: [(u32, &str); 13] = [
            (1000, "M"),
            (900, "CM"),
            (500, "D"),
            (400, "CD"),
            (100, "C"),
            (90, "XC"),
            (50, "L"),
            (40, "XL"),
            (10, "X"),
            (9, "IX"),
            (5, "V"),
            (4, "IV"),
            (1, "I"),
        ];
        let mut s = String::new();
        for (value, digits) in DIGITS {
            while n >= value {
                s.push_str(digits);
                n -= value;
            }
        }
        s
    }
}

mod w_roman {
    // wordcraft:crates/doc/src/section.rs
    pub fn roman(mut n: u32) -> String {
        const T: [(u32, &str); 13] = [
            (1000, "m"),
            (900, "cm"),
            (500, "d"),
            (400, "cd"),
            (100, "c"),
            (90, "xc"),
            (50, "l"),
            (40, "xl"),
            (10, "x"),
            (9, "ix"),
            (5, "v"),
            (4, "iv"),
            (1, "i"),
        ];
        let mut s = String::new();
        n = n.min(50_000);
        for (v, r) in T {
            while n >= v {
                s.push_str(r);
                n -= v;
            }
        }
        s
    }
}


fn main() {
    let text = |bytes: &[u8]| -> Option<String> { String::from_utf8(bytes.to_vec()).ok() };
    // Имена дополнений: все строки из одного и двух байтов. Строка в Rust — UTF-8, поэтому байты от 128 сюда не попадают.
    let (mut good, mut differ, mut tried) = (0u32, 0u32, 0u32);
    let mut ids: Vec<Vec<u8>> = vec![vec![], vec![b'a'; 64], vec![b'a'; 65]];
    for a in 0..=255u8 {
        ids.push(vec![a]);
        ids.extend((0..=255u8).map(|b| vec![a, b]));
    }
    for id in &ids {
        if let Some(s) = text(id) {
            tried += 1;
            good += u32::from(v_id::valid_id(&s) && id.len() <= 2);
            differ += u32::from(v_id::valid_id(&s) != a_id::valid_id(&s));
        }
    }
    println!("valid_id: строк {tried}, годных из одного и двух байтов {good}, остаток от деления на 256 — {}, расхождений vectorcraft и anicraft {differ}", good % 256);

    // Числа: одни и те же байты читаются тремя способами.
    let little = [1u8, 2, 0x28, 0, 0, 0];
    let big = [0u8, 7, 0x28, 0];
    println!("u32_at (младший первым, 4 байта, место 2): {:?}; за краем: {:?}", light::u32_at(&little, 2), light::u32_at(&little, 3));
    println!("le_u16 (младший первым, 2 байта, место 0): {:?}", any::le_u16(&little, 0));
    println!("u16_at (старший первым, 2 байта, место 0): {:?}; за краем: {:?}", pdf::u16_at(&big, 0), pdf::u16_at(&big, 3));

    // Римские числа: где кончается сходство.
    let first = (0..=60_000u32).find(|&n| v_roman::roman(n).to_lowercase() != w_roman::roman(n));
    println!("roman: до 60 000 первое расхождение с точностью до величины букв — {first:?}");
    println!("roman(50001): букв у vectorcraft {}, у wordcraft {}", v_roman::roman(50_001).len(), w_roman::roman(50_001).len());
}
