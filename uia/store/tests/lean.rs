//! Сверка с доказанной моделью. Файл `lean.txt` печатает программа из `uia/lean` (`lake exe vectors`): те самые определения,
//! о которых доказаны теоремы, на случайных задачах. Здесь те же задачи решает код хранилища.
use uia::core::{Cells, Entry, Env, hold, late, rule};

struct Toy(Vec<Option<u64>>);
impl Cells for Toy {
    type Loc = usize;
    type Plain = u64;
    type Page = u64;
    fn cell(&self, l: usize) -> Option<u64> { self.0[l] }
    fn plain(&self, p: u64) -> Option<u64> { Some(p) }
}

fn nums(s: &str) -> Vec<u64> {
    s.split(',').filter(|x| !x.is_empty()).map(|x| x.parse().unwrap()).collect()
}

fn rule_line(f: &[&str]) -> String {
    let (s, b, t) = (nums(f[0]), nums(f[1]), f[2].parse().unwrap());
    let k = rule(&s, &b, t);
    let paid: u64 = (1..=t).map(|u| s[rule(&s, &b, u)]).sum::<u64>() + b[k];
    format!("{k} {} {paid}", hold(&s, &b, k, t))
}

fn late_line(f: &[&str]) -> String {
    let work: Vec<_> = nums(f[0].trim_end_matches(';')).into_iter().zip(nums(f[1].trim_end_matches(';'))).collect();
    let (mut done, mut wait) = (0u64, 0u64);  // прямой счёт ожидания, как `waitFrom` в Lean
    for &(b, t) in &work {
        done += b;
        wait += done.saturating_sub(t + wait);
    }
    format!("{} {wait}", late(&work))
}

fn env_line(f: &[&str]) -> String {
    let mut e = Env { cells: Toy(vec![None; 6]), table: nums(f[0]).into_iter().map(Entry::Plain).collect() };
    for ask in f[1].trim_end_matches(';').split('/').filter(|a| !a.is_empty()) {
        let v = nums(&ask[1..]);
        match &ask[..1] {
            "w" => for l in 0..6 { e.cells.0[l] = e.cells.0[l].or((v[l] != 3).then_some(v[l])) },
            "m" => { e.move_to(v[0] as usize, v[1] as usize); }
            _ => for l in 0..6 { if v[l] == 1 && !e.used(|m| m == l) { e.cells.0[l] = None } },
        }
    }
    let cells: Vec<_> = e.cells.0.iter().map(|c| c.map_or("-".into(), |v| v.to_string())).collect();
    let table: Vec<_> = e.table.iter().map(|t| match t { Entry::At(l) => format!("@{l}"), Entry::Plain(v) => format!("={v}") }).collect();
    format!("{} {}", cells.join(","), table.join(","))
}

#[test]
fn as_proved() {
    let text = include_str!("lean.txt");
    let mut seen = [0; 3];
    for line in text.lines() {
        let f: Vec<&str> = line.split(' ').collect();
        let (kind, mine, said) = match f[0] {
            "rule" => (0, rule_line(&f[1..4]), f[4..].join(" ")),
            "late" => (1, late_line(&f[1..3]), f[3..].join(" ")),
            _ => (2, env_line(&f[1..3]), f[3..].join(" ")),
        };
        assert_eq!(mine, said, "{line}");
        seen[kind] += 1;
    }
    assert!(seen.iter().all(|&n| n >= 1000), "{seen:?}");
}
