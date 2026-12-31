//! Образец: сложить число по цифрам столбиком.
use tarnum::{number, octal};

/// Только цифры; по краям — пробелы, перед цифрами — может быть `+`, в конце — ноль.
fn sample_octal(field: &[u8]) -> Option<u64> {
    let text: Vec<u8> = field.iter().copied().take_while(|b| *b != 0).collect();
    let space = |b: &u8| *b == b' ' || *b == b'\t';
    let mut first = text.iter().position(|b| !space(b))?;
    let last = text.iter().rposition(|b| !space(b))?;
    if text[first] == b'+' && first < last {
        first += 1;
    }
    let mut value = 0u128;
    for digit in &text[first..=last] {
        if !(b'0'..=b'7').contains(digit) {
            return None;
        }
        value = value * 8 + (digit - b'0') as u128;
    }
    u64::try_from(value).ok()
}

fn sample_number(field: &[u8]) -> Option<u64> {
    if field[0] < 128 {
        return sample_octal(field);
    }
    let digits = if field.len() == 8 { field.to_vec() } else { field[field.len() - 8..].to_vec() };
    let mut value = 0u128;
    for (i, digit) in digits.iter().enumerate() {
        let digit = if field.len() == 8 && i == 0 { digit - 128 } else { *digit };
        value = value * 256 + digit as u128;
    }
    Some(value as u64)
}

#[test]
fn same_as_sample() {
    let mut seed = 5u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    let mut read = 0;
    for _ in 0..20_000 {
        let len = [8, 12, 24][roll(3) as usize];
        let mut field: Vec<u8> = (0..len).map(|_| b'0' + roll(8) as u8).collect();
        for _ in 0..roll(4) {
            let i = roll(len) as usize;
            field[i] = b"\0 \t+89a\xc3\x80\xff"[roll(10) as usize];
        }
        if roll(3) == 0 {
            field.iter_mut().for_each(|b| *b = roll(256) as u8);
            field[0] |= 0x80;
        }
        assert_eq!(octal(&field).ok(), sample_octal(&field), "{field:?}");
        assert_eq!(number(&field).ok(), sample_number(&field), "{field:?}");
        read += number(&field).is_ok() as usize;
    }
    assert!(read > 5_000, "мало годных чисел: {read}");
}
