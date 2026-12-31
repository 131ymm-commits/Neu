//! Образец — живой: пакет tar, из которого кусок переварен.
use tarhead::{BLOCK, Kind, parse};

fn fix_sum(block: &mut [u8; BLOCK], signed: bool) {
    block[148..156].fill(b' ');
    let sum: i64 = block.iter().map(|b| if signed { *b as i8 as i64 } else { *b as i64 }).sum();
    block[148..156].copy_from_slice(format!("{:06o}\0 ", sum.max(0)).as_bytes());
}

fn compare(block: &[u8; BLOCK]) -> bool {
    let sample = tar::Header::from_byte_slice(block);
    let ours = parse(block);
    let sum: i64 = block[..148].iter().chain(&block[156..]).map(|b| *b as i64).sum::<i64>() + 256;
    let signed: i64 = block[..148].iter().chain(&block[156..]).map(|b| *b as i8 as i64).sum::<i64>() + 256;
    let summed = sample.cksum().is_ok_and(|c| c as i64 == sum || c as i64 == signed);
    let (Ok(size), Ok(mode), Ok(mtime), true) = (sample.entry_size(), sample.mode(), sample.mtime(), summed) else {
        assert!(ours.is_err());
        return false;
    };
    let ours = ours.unwrap().unwrap();
    assert_eq!(ours.path, sample.path_bytes().as_ref());
    assert_eq!(ours.link.as_deref(), sample.link_name_bytes().as_deref());
    assert_eq!((ours.size, ours.mode, ours.mtime), (size, mode, mtime as i64));
    let kind = sample.entry_type();
    let same = match ours.kind {
        Kind::File => kind.is_file(),
        Kind::HardLink => kind.is_hard_link(),
        Kind::Symlink => kind.is_symlink(),
        Kind::CharDevice => kind.is_character_special(),
        Kind::BlockDevice => kind.is_block_special(),
        Kind::Dir => kind.is_dir(),
        Kind::Fifo => kind.is_fifo(),
        Kind::Contiguous => kind.is_contiguous(),
        Kind::LongName => kind.is_gnu_longname(),
        Kind::LongLink => kind.is_gnu_longlink(),
        Kind::Sparse => kind.is_gnu_sparse(),
        Kind::Pax => kind.is_pax_local_extensions(),
        Kind::PaxGlobal => kind.is_pax_global_extensions(),
        Kind::Other(byte) => kind.as_byte() == byte && !b"01234567LKSxg\0".contains(&byte),
    };
    assert!(same, "{:?} — {kind:?}", ours.kind);
    true
}

#[test]
fn same_as_the_original() {
    let mut seed = 17u64;
    let mut roll = |n: u64| {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) % n
    };
    let mut read = 0;
    for round in 0..6000 {
        let mut head = match round % 3 {
            0 => tar::Header::new_gnu(),
            1 => tar::Header::new_ustar(),
            _ => tar::Header::new_old(),
        };
        let long = roll(3) * 60;
        let path: String = (0..1 + roll(20) + long).map(|i| if i % 9 == 8 { '/' } else { (b'a' + roll(26) as u8) as char }).collect();
        let _ = head.set_path(&path);
        head.set_size(if roll(4) == 0 { roll(1 << 31) << 20 } else { roll(1 << 20) });
        head.set_mode(roll(0o10000) as u32);
        head.set_mtime(roll(1 << 31));
        if roll(3) == 0 {
            head.set_link_name(&path[..path.len().min(90)]).unwrap();
        }
        let mut block = *head.as_bytes();
        block[156] = b"01234567LKSxgZ\0"[roll(15) as usize];
        for _ in 0..roll(3) {
            // испорченные числа и номер образца пакет понимает иначе, чем GNU tar: числа проверяет их кусок, номер — пример
            let at = roll(512) as usize;
            if !matches!(at, 100..108 | 124..156 | 263..265) {
                block[at] = roll(256) as u8;
            }
        }
        if roll(4) != 0 {
            fix_sum(&mut block, roll(4) == 0);
        }
        read += compare(&block) as usize;
    }
    assert!(read > 3000, "мало годных заголовков: {read}");
}
