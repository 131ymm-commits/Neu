//! Случайная жизнь. Проверку написал независимый читатель, не видя собственных проверок среды: программы с общими
//! страницами, прочие файлы, привычки, ночи, долгие перерывы, закрытия — всё наугад, а обещания каждый раз те же.
//! Жизней больше и длиннее: `SEED=1 SEEDS=40 STEPS=60 SIZE=200 cargo test --release --test life -- --nocapture`.
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::Ordering;
use uia::mind::{Taste, cool, foresee, learn, settle, tick};
use uia::store::{COPY, Kind, PAGE, Shared, read_all};

struct Dice(u64);
impl Dice {
    fn roll(&mut self, n: u64) -> u64 {
        self.0 ^= self.0 << 13; self.0 ^= self.0 >> 7; self.0 ^= self.0 << 17;
        (self.0 >> 11) % n
    }
}

fn env(name: &str, or: u64) -> u64 { std::env::var(name).ok().and_then(|x| x.parse().ok()).unwrap_or(or) }

/// Хранилище на диске, который ничего не стоит: решения не зависят от того, чем диск занят сейчас.
fn open(dir: &Path) -> Shared {
    let s = Shared::open(dir).unwrap();
    s.rig.still.store(true, Ordering::Relaxed);
    s
}

fn all(shared: &Shared) -> Option<HashMap<PathBuf, Vec<u8>>> {
    let s = shared.read();
    (0..s.nodes.len() as u32).filter_map(|n| match &s.nodes[n as usize].kind { Kind::File { size, pages } => Some((n, *size, pages)), _ => None })
        .map(|(n, size, pages)| { let mut x = read_all(&s.env.cells.desk, &s.find(pages)?)?; x.truncate(size as usize); Some((s.path(n), x)) }).collect()
}

/// Несколько программ с общими страницами и пара прочих файлов.
fn tree(src: &Path, d: &mut Dice, programs: usize, size: usize, common: usize) -> HashMap<PathBuf, Vec<u8>> {
    let words: Vec<Vec<u8>> = (0..3000).map(|_| (0..3 + d.roll(7)).map(|_| b'a' + d.roll(26) as u8).chain([b' ']).collect()).collect();
    let page = |d: &mut Dice| -> Vec<u8> { let mut x = vec![]; while x.len() < PAGE { x.extend(&words[d.roll(3000) as usize]) } x.truncate(PAGE); x };
    let shared: Vec<Vec<u8>> = (0..common.max(1)).map(|_| page(d)).collect();
    fs::create_dir_all(src).unwrap();
    (0..programs + 2).map(|k| {
        let (program, n) = (k < programs, size / 2 + d.roll(size as u64) as usize);
        let x: Vec<u8> = (0..n).flat_map(|_| if program && common > 0 && d.roll(4) == 0 { shared[d.roll(common as u64) as usize].clone() } else { page(d) }).collect();
        let name = format!("{k}");
        fs::write(src.join(&name), &x).unwrap();
        fs::set_permissions(src.join(&name), std::os::unix::fs::PermissionsExt::from_mode(if program { 0o755 } else { 0o644 })).unwrap();
        (name.into(), x)
    }).collect()
}

/// После ночи: копий нет ни ничьих, ни у программ, а в упаковке, на которую никто не опирается, ушедших страниц меньше
/// шестнадцатой части.
fn tidy(shared: &Shared, seed: u64, step: u64) {
    let s = shared.read();
    let owned: HashSet<u32> = s.groups.iter().filter(|g| !s.runs_as_program(g.node)).flat_map(|g| g.packs.clone()).collect();
    let leaned: HashSet<u32> = s.env.cells.info.iter().flatten().flat_map(|p| p.spec.base.clone()).collect();
    let mut live: HashMap<u32, usize> = HashMap::new();
    for l in s.home.iter().flatten() { *live.entry(l.pack).or_default() += 1 }
    for p in s.env.cells.info.iter().flatten() {
        if p.spec.step == COPY { assert!(owned.contains(&p.id), "зерно {seed}, шаг {step}: копия ничья или осталась у программы"); continue }
        let (pages, here) = (p.spec.pages as usize, live.get(&p.id).copied().unwrap_or(0));
        assert!(leaned.contains(&p.id) || (pages - here) * 16 < pages, "зерно {seed}, шаг {step}: из {pages} страниц упаковки живых {here}");
    }
}

#[test]
fn random_life() {
    let day = 86_400;
    for seed in env("SEED", 1)..env("SEED", 1) + env("SEEDS", 3) {
        let mut d = Dice(seed * 7919 + 13);
        let dir = std::env::temp_dir().join(format!("uia-{}-life{seed}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let (src, store) = (dir.join("src"), dir.join("store"));
        let (programs, size, common) = (2 + d.roll(4) as usize, [40, 90, env("SIZE", 60)][d.roll(3) as usize] as usize, [0, 40, 200][d.roll(3) as usize]);
        let was = tree(&src, &mut d, programs, size, common);
        let taste = Taste { pack: [32, 64, 256][d.roll(3) as usize], price: [1, 4, 40][d.roll(3) as usize], rest: [180, 8][d.roll(2) as usize], ..Default::default() };
        let (mut s, mut now) = (open(&store), 1_800_000_000);
        s.add(&src).unwrap();
        settle(&s, now, taste).unwrap();
        foresee(&s).unwrap();
        let start = s.place().unwrap();
        let nodes: Vec<(u32, bool, u32)> = { let r = s.read(); (1..r.nodes.len() as u32).map(|n| (n, r.runs_as_program(n), match &r.nodes[n as usize].kind { Kind::File { pages, .. } => pages.len() as u32, _ => 0 })).collect() };
        let mut habits: HashMap<u32, Vec<(u32, u32)>> = HashMap::new();
        for step in 0..env("STEPS", 30) {
            match d.roll(10) {
                // открыли что-нибудь: по привычке, с новым, изредка задев и чужое
                0..=5 => {
                    let (n, program, len) = nodes[d.roll(nodes.len() as u64) as usize];
                    let h = habits.entry(n).or_default();
                    if h.is_empty() || d.roll(3) == 0 {
                        let (at, k, stride) = (d.roll(len as u64) as u32, 1 + d.roll((len as u64 / 3).max(1)) as u32, 1 + d.roll(9) as u32);
                        h.extend((0..k).map(|j| (n, (at + j * stride) % len)));
                    }
                    let mut touched = h.clone();
                    if d.roll(5) == 0 { let o = nodes[d.roll(nodes.len() as u64) as usize]; touched.push((o.0, d.roll(o.2 as u64) as u32)) }
                    now += d.roll(7200);
                    learn(&s, n, touched, program && d.roll(8) > 0, now, taste).unwrap();
                }
                6 | 7 => {
                    now += [0, 1, 3, 30, 400, 3000][d.roll(6) as usize] * day + d.roll(3600);
                    assert!((0..5).any(|_| tick(&s, now, taste).unwrap() == 0), "зерно {seed}, шаг {step}: ночь не успокаивается");
                    tidy(&s, seed, step);
                    assert!(s.place().unwrap() < start * 5 / 2, "зерно {seed}, шаг {step}: место {} из {start}", s.place().unwrap());
                }
                8 => { now += d.roll(3 * day); cool(&s, now, taste).unwrap(); }
                _ => { drop(s); s = open(&store) }
            }
            if step % 7 == 0 { s.desk().clear(); assert!(all(&s).as_ref() == Some(&was), "зерно {seed}, шаг {step}: байты не те") }
        }
        assert!((0..5).any(|_| tick(&s, now + 10_000 * day, taste).unwrap() == 0), "зерно {seed}: не успокоилась в конце");
        s.desk().clear();
        assert!(all(&s).as_ref() == Some(&was), "зерно {seed}: байты не те в конце");
        println!("зерно {seed}: программ {programs}, страниц {size}, общих {common}, {taste:?}: место {start} → {}", s.place().unwrap());
        fs::remove_dir_all(dir).unwrap();
    }
}
