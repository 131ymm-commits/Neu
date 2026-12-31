//! Образец: поле читают по байту слева направо, как это делает GNU tar, и складывают в число, которому нигде не тесно.
use tarnum::{number, octal};

fn sample_octal(field: &[u8]) -> Option<u64> {
    let space = |b: u8| b == 32 || (9..14).contains(&b);
    let mut at = (field[0] == 0) as usize;
    while space(*field.get(at)?) {
        at += 1;
    }
    let mut value = 0u128;
    while at < field.len() && (48..56).contains(&field[at]) {
        value = value * 8 + (field[at] - 48) as u128;
        at += 1;
    }
    let stop = at == field.len() || field[at] == 0 || space(field[at]);
    if stop { u64::try_from(value).ok() } else { None }
}

/// Двоичное число во всё поле: у неотрицательного в первом байте одна отметка, отрицательное — дополнение до целого поля.
fn sample_number(field: &[u8]) -> Option<i64> {
    let whole = field.iter().fold(0i128, |sum, digit| sum * 256 + *digit as i128);
    let value = match field[0] {
        0x80 => whole - (0x80 << 88),
        0xff => whole - (1 << 96),
        _ => sample_octal(field)? as i128,
    };
    i64::try_from(value).ok()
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
        let mut field: Vec<u8> = (0..12).map(|_| b'0' + roll(8) as u8).collect();
        for _ in 0..roll(4) {
            field[roll(12) as usize] = b"\0 \t\x0b\r\x08\x0e+89a\xc3\x80\xff"[roll(14) as usize];
        }
        field[..roll(3) as usize * roll(7) as usize].fill(b' ');
        if roll(3) == 0 {
            let value = (roll(1 << 31) as i64) << roll(33);
            field = (if roll(2) == 0 { value } else { -value } as i128).to_be_bytes()[4..].to_vec();
            field[0] = if roll(8) == 0 { roll(256) as u8 } else { field[0] | 0x80 };
            if roll(8) == 0 {
                field[roll(12) as usize] = roll(256) as u8;
            }
        }
        assert_eq!(octal(&field).ok(), sample_octal(&field), "{field:?}");
        assert_eq!(number(&field).ok(), sample_number(&field), "{field:?}");
        read += number(&field).is_ok() as usize;
    }
    assert!(read > 5_000, "мало годных чисел: {read}");
}
