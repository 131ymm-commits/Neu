// Сверка записей на AnTT с настоящими функциями клонов: ответы даёт Rust (originals.rs, до его fn main), а проверщик
// сам вычисляет запись и сравнивает. Порождает PointsIds, PointsNumbers, PointsRoman и три испорченных файла, где изменён один ответ.
use std::fmt::Write as _;

struct Dice(u64);
impl Dice {
    fn below(&mut self, n: u64) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0 % n
    }
}

fn list<T>(items: &[T], show: impl Fn(&T) -> String) -> String {
    if items.is_empty() { "[]".into() } else { format!("[ {} ]", items.iter().map(show).collect::<Vec<_>>().join(", ")) }
}
fn bytes(b: &[u8]) -> String { list(b, |x| x.to_string()) }
fn option(x: &Option<u32>) -> String { x.map_or("none".into(), |v| format!("some {v}")) }

/// Одна проверка: входы, запись на AnTT, ответы настоящей функции.
fn claim(out: &mut String, name: &str, input: &str, record: &str, answers: &str) {
    writeln!(out, "\n{name} : map ({record}) {input} ≡ {answers}\n{name} = refl").unwrap();
}

fn main() {
    let folder = std::env::args().nth(1).expect("папка для файлов");
    let mut dice = Dice(20261226);

    // имена дополнений: пустая строка, все знаки ASCII, случайные строки, длины у границы 64, буквы не из ASCII
    let mut ids: Vec<String> = vec![String::new(), "é".into(), "ж".into(), "plug-in_1.0".into(), "имя".into()];
    ids.extend((0..128u8).map(|b| char::from(b).to_string()));
    let good = b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-";
    for i in 0..300 {
        let long = if i % 10 == 0 { 62 + dice.below(5) } else { 1 + dice.below(12) };
        ids.push((0..long).map(|_| if dice.below(12) == 0 { char::from(dice.below(128) as u8) } else { char::from(good[dice.below(65) as usize]) }).collect());
    }
    let head = "from Prim.Native.Nat use ℕ\nfrom Equal.Ids use by_match, by_table, id_with\nfrom std.Bool use Bool, false, true\nfrom std.List use List, [], map, ◌∷◌\nfrom std.Path use refl, ◌≡◌\n";
    let (mut all, mut broken) = (head.to_string(), head.to_string());
    for (k, part) in ids.chunks(40).enumerate() {
        let input = format!("strings-{k}");
        let line = format!("\nabbrev {input} : List (List ℕ)\n{input} = {}\n", list(part, |s| bytes(s.as_bytes())));
        all += &line;
        let v: Vec<bool> = part.iter().map(|s| v_id::valid_id(s)).collect();
        let a: Vec<bool> = part.iter().map(|s| a_id::valid_id(s)).collect();
        claim(&mut all, &format!("vectorcraft-{k}"), &input, "id_with by_match", &list(&v, bool::to_string));
        claim(&mut all, &format!("anicraft-{k}"), &input, "id_with by_table", &list(&a, bool::to_string));
        if k == 3 {
            let mut wrong = v.clone();
            wrong[20] = !wrong[20];
            broken += &line;
            claim(&mut broken, "wrong", &input, "id_with by_match", &list(&wrong, bool::to_string));
        }
    }
    std::fs::write(format!("{folder}/PointsIds.antt"), &all).unwrap();
    std::fs::write(format!("{folder}/PointsIdsBroken.antt"), &broken).unwrap();
    println!("имя дополнения: строк {}, годных {}", ids.len(), ids.iter().filter(|s| v_id::valid_id(s)).count());

    // числа из байтов: от 0 до 8 случайных байтов, место от 0 до 9
    let points: Vec<(Vec<u8>, usize)> = (0..1000).map(|_| { let n = dice.below(9); ((0..n).map(|_| dice.below(256) as u8).collect(), dice.below(10) as usize) }).collect();
    let head = "from Prim.Native.Nat use ℕ\nfrom Equal.Numbers use le_u16, u16_at, u32_at\nfrom std.List use List, [], map, ◌∷◌\nfrom std.Option use Option, none, some\nfrom std.Path use refl, ◌≡◌\n\nabbrev read : (List ℕ → ℕ → Option ℕ) → List ℕ × ℕ → Option ℕ\nread f p = f p.0 p.1\n";
    let (mut all, mut broken) = (head.to_string(), head.to_string());
    let mut read = [0; 3];
    for (k, part) in points.chunks(40).enumerate() {
        let input = format!("bytes-{k}");
        let line = format!("\nabbrev {input} : List (List ℕ × ℕ)\n{input} = {}\n", list(part, |(b, at)| format!("({}, {at})", bytes(b))));
        all += &line;
        let ways: [(&str, &str, Vec<Option<u32>>); 3] = [
            ("lightcraft", "u32_at", part.iter().map(|(b, at)| light::u32_at(b, *at)).collect()),
            ("craft_anything", "le_u16", part.iter().map(|(b, at)| any::le_u16(b, *at).map(u32::from)).collect()),
            ("pdfcraft", "u16_at", part.iter().map(|(b, at)| pdf::u16_at(b, *at).map(u32::from)).collect()),
        ];
        for (i, (who, record, answers)) in ways.iter().enumerate() {
            read[i] += answers.iter().flatten().count();
            claim(&mut all, &format!("{who}-{k}"), &input, &format!("read {record}"), &list(answers, option));
            if k == 3 && i == 2 {
                let mut wrong = answers.clone();
                let at = wrong.iter().position(Option::is_some).unwrap();
                wrong[at] = wrong[at].map(|v| v + 1);
                broken += &line;
                claim(&mut broken, "wrong", &input, &format!("read {record}"), &list(&wrong, option));
            }
        }
    }
    std::fs::write(format!("{folder}/PointsNumbers.antt"), &all).unwrap();
    std::fs::write(format!("{folder}/PointsNumbersBroken.antt"), &broken).unwrap();
    println!("числа из байтов: входов {}, прочитано lightcraft {}, craft-anything {}, pdfcraft {}", points.len(), read[0], read[1], read[2]);

    // римские числа: подряд от 0 до 400, вокруг 50 000 и случайные до 60 000
    let mut numbers: Vec<u32> = (0..=400).chain(49_985..=50_015).collect();
    numbers.extend((0..200).map(|_| 401 + dice.below(59_600) as u32));
    let head = "from Prim.Native.Nat use ℕ\nfrom Equal.Roman use vectorcraft, wordcraft\nfrom std.List use List, [], map, ◌∷◌\nfrom std.Path use refl, ◌≡◌\n";
    let (mut all, mut broken) = (head.to_string(), head.to_string());
    for (k, part) in numbers.chunks(40).enumerate() {
        let input = format!("numbers-{k}");
        let line = format!("\nabbrev {input} : List ℕ\n{input} = {}\n", list(part, u32::to_string));
        all += &line;
        let v: Vec<String> = part.iter().map(|&n| v_roman::roman(n)).collect();
        let w: Vec<String> = part.iter().map(|&n| w_roman::roman(n)).collect();
        claim(&mut all, &format!("vectorcraft-{k}"), &input, "vectorcraft", &list(&v, |s| bytes(s.as_bytes())));
        claim(&mut all, &format!("wordcraft-{k}"), &input, "wordcraft", &list(&w, |s| bytes(s.as_bytes())));
        if k == 3 {
            let mut wrong = w.clone();
            wrong[20].push('i');
            broken += &line;
            claim(&mut broken, "wrong", &input, "wordcraft", &list(&wrong, |s| bytes(s.as_bytes())));
        }
    }
    std::fs::write(format!("{folder}/PointsRoman.antt"), &all).unwrap();
    std::fs::write(format!("{folder}/PointsRomanBroken.antt"), &broken).unwrap();
    println!("римские числа: чисел {}, из них больше 50 000 — {}", numbers.len(), numbers.iter().filter(|&&n| n > 50_000).count());
}
