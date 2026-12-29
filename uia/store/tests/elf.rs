//! Строение программы: догадка сверяется с чужой программой `readelf`, а испорченный файл не роняет разбор.
use std::collections::HashSet;
use std::process::Command;
use uia::elf::first_pages;

fn pages(x: &[u8]) -> Option<Vec<u32>> { first_pages(x.len() as u64, |a, n| Some(x.get(a as usize..(a + n) as usize)?.to_vec())) }

fn said(how: &str, file: &str) -> Vec<Vec<String>> {
    let out = Command::new("readelf").args([how, file]).output().expect("нужен readelf (binutils)");
    String::from_utf8_lossy(&out.stdout).lines().map(|l| l.split_whitespace().map(String::from).collect()).collect()
}
fn hex(x: &str) -> Option<u64> { u64::from_str_radix(x.trim_start_matches("0x"), 16).ok() }

/// Всякая страница, которую правит загрузчик по словам `readelf`, есть в догадке, и лишнего в ней немного.
#[test]
fn as_readelf_says() {
    let mut checked = 0;
    for file in ["/bin/bash", "/usr/bin/git", "/usr/bin/perl", "/usr/bin/python3", "/bin/ls", env!("CARGO_BIN_EXE_uia")] {
        let Ok(x) = std::fs::read(file) else { continue };
        let loads: Vec<[u64; 3]> = said("-lW", file).iter().filter(|l| l.first().is_some_and(|w| w == "LOAD")).map(|l| [hex(&l[1]).unwrap(), hex(&l[2]).unwrap(), hex(&l[4]).unwrap()]).collect();
        let place = |at: u64| loads.iter().find(|p| at >= p[1] && at < p[1] + p[2]).map(|p| ((p[0] + at - p[1]) / 4096) as u32);
        let fixed: HashSet<u32> = said("-rW", file).iter().filter(|l| l.len() >= 3 && l[0].len() == 16 && l[2].starts_with("R_X86_64")).filter_map(|l| place(hex(&l[0])?)).collect();
        let got = pages(&x).unwrap();
        let guess: HashSet<u32> = got.iter().copied().collect();
        assert_eq!(guess.len(), got.len(), "{file}: повторы");
        assert!(got.iter().all(|&p| (p as usize) < x.len().div_ceil(4096)), "{file}: страница за концом файла");
        assert!(fixed.is_subset(&guess), "{file}: не угаданы {:?}", fixed.difference(&guess).take(5).collect::<Vec<_>>());
        println!("{file}: страниц {}, правит загрузчик {}, в догадке {}", x.len().div_ceil(4096), fixed.len(), got.len());
        checked += (!fixed.is_empty()) as u32;
    }
    assert!(checked >= 3, "сверять было не с чем");
}

/// Чужой файл может быть испорчен как угодно: разбор возвращает ответ или отказ, но не падает и не бежит вечно.
#[test]
fn spoiled_is_harmless() {
    let whole = std::fs::read("/bin/ls").unwrap();
    assert!(pages(b"").is_none() && pages(&whole[..40]).is_none() && pages(&[0; 5000]).is_none());
    let mut r = 88172645463325252u64;
    let mut roll = |n: u64| { r ^= r << 13; r ^= r >> 7; r ^= r << 17; (r >> 11) % n };
    let dynamic = whole.windows(16).position(|w| w == [&5u64.to_le_bytes()[..], &w[8..]].concat() && w[8..].iter().any(|&b| b != 0)).unwrap_or(0);
    let mut fine = 0;
    for _ in 0..3000 {
        let mut x = whole.clone();
        for _ in 0..1 + roll(6) {
            let at = match roll(3) { 0 => roll(64), 1 => 64 + roll(56 * 14), _ => dynamic as u64 + roll(512) } as usize % whole.len();
            x[at] = [0, 1, 0x7f, 0xff, roll(256) as u8][roll(5) as usize];
        }
        if roll(4) == 0 { x.truncate(roll(whole.len() as u64) as usize) }
        if let Some(p) = pages(&x) { fine += 1; assert!(p.iter().all(|&b| (b as usize) < x.len().div_ceil(4096))) }
    }
    println!("из 3000 испорченных разобрано {fine}");
    assert!(fine > 100 && fine < 3000);
}
