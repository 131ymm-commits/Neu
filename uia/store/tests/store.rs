//! Сохранность на настоящем хранилище: ум просит что попало, в том числе вредное, работу обрывают где попало, а каждый
//! файл читается прежним.
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use uia::codec::{Codec, Effort, LZMA_TEXT};
use uia::forms::AS_IS;
use uia::mind::{Taste, foresee, learn, settle, tick};
use std::sync::atomic::{AtomicBool, Ordering};
use uia::core::Entry;
use uia::store::{Choice, Group, Kind, Note, PAGE, Shared, fetch, read_all};

struct Dice(u64);
impl Dice {
    fn roll(&mut self, n: u64) -> u64 {
        self.0 ^= self.0 << 13; self.0 ^= self.0 >> 7; self.0 ^= self.0 << 17;
        (self.0 >> 11) % n
    }
}

fn fresh(name: &str) -> PathBuf {
    let d = std::env::temp_dir().join(format!("uia-{}-{name}", std::process::id()));
    let _ = fs::remove_dir_all(&d);
    fs::create_dir_all(&d).unwrap();
    d
}

/// Две похожие «программы» со сдвигом, записи, текст, шум, пустой файл, нули, ссылка, вложенные папки.
fn tree(dir: &Path, d: &mut Dice) {
    fs::create_dir_all(dir.join("bin/deep")).unwrap();
    fs::create_dir_all(dir.join("empty")).unwrap();
    let body: Vec<u8> = (0..200_000).map(|i| if i % 7 < 3 { [0xE8, 0, 0x48, 0x8B][d.roll(4) as usize] } else { (i / 5) as u8 }).collect();
    let mut other = vec![1, 2, 3];
    other.extend(&body);
    let records: Vec<u8> = (0..20_000u64).flat_map(|i| { let mut r = [0; 24]; r[..8].copy_from_slice(&(i * 4096).to_le_bytes()); r[8] = 8; r[16..].copy_from_slice(&(i * 16 + d.roll(2)).to_le_bytes()); r }).collect();
    let text: String = (0..30_000).map(|_| ["мир ", "труд ", "май ", "the ", "end\n"][d.roll(5) as usize]).collect();
    let noise: Vec<u8> = (0..70_001).map(|_| d.roll(256) as u8).collect();
    for (name, data) in [("bin/one", &body), ("bin/two", &other), ("bin/deep/records", &records), ("text", &text.into_bytes()), ("noise", &noise), ("nothing", &vec![]), ("zeros", &vec![0; 50_000]), ("copy", &body)] {
        fs::write(dir.join(name), data).unwrap();
    }
    std::os::unix::fs::symlink("bin/one", dir.join("link")).unwrap();
}

/// Все файлы, как их отдаёт хранилище.
fn all(shared: &Shared) -> Option<HashMap<PathBuf, Vec<u8>>> {
    let s = shared.read();
    (0..s.nodes.len() as u32).filter_map(|n| match &s.nodes[n as usize].kind { Kind::File { size, pages } => Some((n, *size, pages)), _ => None })
        .map(|(n, size, pages)| { let mut x = read_all(&s.env.cells.desk, &s.find(pages)?)?; x.truncate(size as usize); Some((s.path(n), x)) }).collect()
}
fn truth(dir: &Path) -> HashMap<PathBuf, Vec<u8>> {
    ["bin/one", "bin/two", "bin/deep/records", "text", "noise", "nothing", "zeros", "copy"].iter().map(|n| (PathBuf::from(n), fs::read(dir.join(n)).unwrap())).collect()
}

/// Случайные и вредные просьбы. Укладка нарочно портится: чужие байты, чужая сумма длины, мусор вместо сжатого.
#[test]
fn whatever_is_asked() {
    let mut d = Dice(5);
    let mut spoiled = 0;
    for round in 0..12 {
        let (src, dir) = (fresh(&format!("ask-src{round}")), fresh(&format!("ask{round}")));
        tree(&src, &mut d);
        let truth = truth(&src);
        let mut shared = Shared::open(&dir).unwrap();
        shared.add(&src).unwrap();
        let n = shared.read().src.len() as u64;
        for _ in 0..25 {
            match d.roll(6) {
                0 | 1 => {
                    let jobs: Vec<Vec<u32>> = (0..1 + d.roll(4)).map(|_| (0..1 + d.roll(30)).map(|_| d.roll(n) as u32).collect()).collect();
                    let (evil, step) = (d.roll(5), d.roll(3) as u8);
                    let asked: usize = jobs.iter().map(Vec::len).sum();
                    let desk = shared.desk();
                    let (_, moved) = shared.lay(&jobs, step, |s, j, _| {
                        let mut x = read_all(&desk, &s.find(&jobs[j])?)?;
                        if evil == 1 { x.rotate_left(1) }
                        if evil == 2 { let k = x.len() / 2; x[k] ^= 1 }
                        if evil == 3 { x.truncate(PAGE / 2) }
                        let mut bytes = Codec::Zstd.pack(&x, &[], Effort::Full);
                        if evil == 4 { let k = bytes.len() / 2; bytes[k] ^= 16 }
                        Some(Choice { form: AS_IS, codec: Codec::Zstd, bytes, base: vec![] })
                    }).unwrap();
                    if evil == 0 { assert_eq!(moved, asked) } else { spoiled += asked - moved }
                    if evil == 3 { assert_eq!(moved, 0) }
                }
                2 => { let k = shared.read().env.cells.info.len() as u64 + 2; let p: Vec<u32> = (0..d.roll(6)).map(|_| d.roll(k) as u32).collect(); shared.retire(&p).unwrap(); }
                3 => { drop(shared); shared = Shared::open(&dir).unwrap() }
                4 => { let g = Group { node: d.roll(9) as u32, touched: vec![(3, d.roll(40) as u32), (99, 5)], ..Default::default() }; let k = shared.read().groups.len() as u32; shared.note(Note::Group(k, g)).unwrap() }
                _ => shared.desk().clear(),
            }
            assert_eq!(all(&shared).unwrap(), truth);
        }
        for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
    }
    assert!(spoiled > 100, "порчи почти не было: {spoiled}");
}

/// Полная укладка, запуск, остывание — и обрыв журнала на каждом шагу: всегда читается всё, что внесено.
#[test]
fn cut_anywhere() {
    let mut d = Dice(9);
    let (src, dir, cut) = (fresh("cut-src"), fresh("cut"), fresh("cut-try"));
    tree(&src, &mut d);
    let truth = truth(&src);
    let taste = Taste { pack: 32, ..Default::default() };
    let shared = Shared::open(&dir).unwrap();
    shared.add(&src).unwrap();
    settle(&shared, taste).unwrap();
    let one = shared.read().nodes.iter().position(|n| n.name == "one").unwrap() as u32;
    learn(&shared, one, (0..20).map(|b| (one, b * 2)).collect(), true, 1000, taste).unwrap();
    learn(&shared, one, vec![(one, 41), (one, 0)], true, 2000, taste).unwrap();
    let steps: Vec<u8> = [1, 10, 100, 1000, 10_000, 100_000].iter().map(|days| { tick(&shared, 2000 + days * 86_400, taste).unwrap(); shared.read().groups[0].step }).collect();
    assert!(steps.windows(2).all(|w| w[0] >= w[1]) && *steps.last().unwrap() == 0, "со временем только спуск, в конце дом: {steps:?}");
    assert_eq!(all(&shared).unwrap(), truth);
    drop(shared);
    let log = fs::read(dir.join("log")).unwrap();
    let mut tried = 0;
    for k in (0..log.len()).step_by(61).chain(log.len().saturating_sub(300)..log.len()) {
        // места освобождённых упаковок к концу работы уже пусты, поэтому обрыв проверяется на среде без возврата места
        fs::write(cut.join("log"), &log[..k]).unwrap();
        fs::copy(dir.join("packs"), cut.join("packs")).unwrap();
        let s = Shared::open(&cut).unwrap();
        let files = s.read().nodes.len();
        if files > 1 {
            let now = s.read();
            let live = now.env.table.iter().filter_map(|e| if let uia::core::Entry::At(l) = e { Some(l.pack) } else { None }).all(|p| now.env.cells.info[p as usize].is_some());
            assert!(live, "обрыв на {k}: таблица ссылается на освобождённое");
        }
        tried += 1;
    }
    assert!(tried > 300);
    // порча в середине журнала — не обрыв: хвост с целыми записями нельзя молча отбросить
    let mut bad = log.clone();
    bad[40] ^= 1;
    fs::write(cut.join("log"), &bad).unwrap();
    assert!(Shared::open(&cut).is_err());
    for p in [src, dir, cut] { fs::remove_dir_all(p).unwrap() }
}

/// Настоящий обрыв: копия папки хранилища, снятая между любыми двумя просьбами, читается целиком.
#[test]
fn snapshots_read() {
    let mut d = Dice(21);
    let (src, dir, snap) = (fresh("snap-src"), fresh("snap"), fresh("snap-try"));
    tree(&src, &mut d);
    let truth = truth(&src);
    let taste = Taste { pack: 32, ..Default::default() };
    let shared = Shared::open(&dir).unwrap();
    let check = |junk: &[u8]| {
        for f in ["log", "packs"] { let mut x = fs::read(dir.join(f)).unwrap(); x.extend(junk); fs::write(snap.join(f), x).unwrap() }
        assert_eq!(all(&Shared::open(&snap).unwrap()).unwrap(), truth);
    };
    shared.add(&src).unwrap();
    check(&[]);
    settle(&shared, taste).unwrap();
    check(&[7; 5]);
    let one = shared.read().nodes.iter().position(|n| n.name == "one").unwrap() as u32;
    learn(&shared, one, (0..30).map(|b| (one, b)).collect(), true, 1000, taste).unwrap();
    check(&[0; 100]);
    for days in [10, 1000, 100_000] { tick(&shared, 1000 + days * 86_400, taste).unwrap(); check(&[255; 40]) }
    // порча упаковки на диске: чтение отказывает, а не отдаёт мусор
    drop(shared);
    let mut packs = fs::read(dir.join("packs")).unwrap();
    for b in packs.iter_mut().step_by(97) { *b ^= 4 }
    fs::write(dir.join("packs"), packs).unwrap();
    assert_eq!(all(&Shared::open(&dir).unwrap()), None);
    for p in [src, dir, snap] { fs::remove_dir_all(p).unwrap() }
}

/// Страница не ждёт конца упаковки: у оборванной посередине укладки начало прочлось, и переведено только оно.
#[test]
fn beginning_does_not_wait() {
    let mut d = Dice(33);
    let (src, dir) = (fresh("early-src"), fresh("early"));
    tree(&src, &mut d);
    let shared = Shared::open(&dir).unwrap();
    shared.add(&src).unwrap();
    let pages: Vec<u32> = (0..shared.read().src.len() as u32).collect();
    let (_, moved) = shared.lay(&[pages.clone()], 0, |s, _, _| {
        let mut bytes = LZMA_TEXT.pack(&read_all(&s.env.cells.desk, &s.find(&pages)?)?, &[], Effort::Full);
        bytes.truncate(bytes.len() / 2);
        Some(Choice { form: AS_IS, codec: LZMA_TEXT, bytes, base: vec![] })
    }).unwrap();
    let count = pages.len();
    assert!(moved > count / 8 && moved < count, "{moved} из {count}");
    assert!(shared.read().env.table.iter().enumerate().all(|(i, e)| matches!(e, Entry::At(_)) == (i < moved)));
    assert_eq!(all(&shared).unwrap(), truth(&src));
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
}

/// Стол тесен, его то и дело убирают, просят все сразу: каждый дожидается своей страницы, и страница та самая.
#[test]
fn crowded_desk() {
    let mut d = Dice(44);
    let (src, dir) = (fresh("crowd-src"), fresh("crowd"));
    tree(&src, &mut d);
    let taste = Taste { pack: 32, ..Default::default() };
    let shared = Shared::open(&dir).unwrap();
    shared.add(&src).unwrap();
    settle(&shared, taste).unwrap();
    let (places, desk) = { let s = shared.read(); (s.find(&(0..s.src.len() as u32).collect::<Vec<_>>()).unwrap(), s.env.cells.desk.clone()) };
    let right = read_all(&desk, &places).unwrap();
    desk.room.store(40 * PAGE, Ordering::Relaxed);
    let over = AtomicBool::new(false);
    std::thread::scope(|s| {
        s.spawn(|| while !over.load(Ordering::Relaxed) { desk.clear(); std::thread::yield_now() });
        let all: Vec<_> = (0..6u64).map(|k| { let (places, right, desk) = (&places, &right, &desk); s.spawn(move || {
            let mut d = Dice(100 + k);
            for _ in 0..400 {
                let i = d.roll(places.len() as u64) as usize;
                assert!(fetch(desk, &places[i]).unwrap().bytes() == &right[i * PAGE..(i + 1) * PAGE], "страница {i}");
            }
        }) }).collect();
        for t in all { t.join().unwrap() }
        over.store(true, Ordering::Relaxed);
    });
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
}

/// Жизнь программы: догадка по строению, запуск, забвение, снова запуск. Копировщик её не греет.
#[test]
fn warm_cold_warm() {
    let dir = fresh("life");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("program")).unwrap();
    let was = HashMap::from([(PathBuf::from("program"), fs::read(src.join("program")).unwrap())]);
    let taste = Taste { pack: 64, ..Default::default() };
    let s = Shared::open(&store).unwrap();
    s.add(&src).unwrap();
    settle(&s, taste).unwrap();
    assert_eq!(foresee(&s).unwrap(), 1);
    assert_eq!(foresee(&s).unwrap(), 0, "догадка делается один раз");
    let step = || s.read().groups[0].step;
    let (guess, cold) = (s.read().groups[0].touched.clone(), s.place().unwrap());
    assert!(guess.len() > 5 && s.read().groups[0].last == 0);
    let now = 1_800_000_000;
    let node = s.read().groups[0].node;
    // копировщик прочёл всё, дважды: ничего не изменилось
    let whole: Vec<(u32, u32)> = (0..300).map(|b| (node, b)).collect();
    for _ in 0..2 { learn(&s, node, whole.clone(), false, now, taste).unwrap() }
    assert!(step() == 0 && s.read().groups[0].touched == guess && s.read().groups[0].last == 0);
    // первый запуск, всё угадано: быстрые копии сделаны
    learn(&s, node, guess.clone(), true, now, taste).unwrap();
    assert!(step() != 0 && s.place().unwrap() > cold, "после запуска программа не наготове");
    // тронули ещё одну страницу: выучена и она
    let more = (node, (0..).find(|b| !guess.contains(&(node, *b))).unwrap());
    learn(&s, node, vec![more], true, now + 60, taste).unwrap();
    assert!(step() != 0 && s.read().groups[0].touched.len() == guess.len() + 1);
    // забыли надолго: быстрых копий нет, а дом собран — раньше ради нужного поднималось больше лишнего, теперь меньше
    let house = || {
        let s = s.read();
        let need = s.pages_of(&s.groups[0].touched);
        let mut packs: Vec<u32> = need.iter().map(|&i| s.home[i as usize].unwrap().pack).collect();
        packs.sort();
        packs.dedup();
        (need.len(), packs.iter().map(|&p| s.env.cells.info[p as usize].as_ref().unwrap().spec.pages as usize).sum::<usize>())
    };
    let (need, lifted) = house();
    assert!(lifted > 2 * need, "проверка ничего не проверит: {lifted} из-за {need}");
    let later = now + 4000 * 86_400;
    assert_eq!(tick(&s, later, taste).unwrap(), 1);
    assert_eq!(step(), 0);
    assert!(house().0 == need && house().1 < 2 * need, "дом не собран: {:?}", house());
    assert!(s.place().unwrap() < cold + cold / 8, "переезд занял {} сверх {cold}", s.place().unwrap() - cold);
    // запустили снова, ничего нового не тронув: опять наготове, не дожидаясь обхода
    learn(&s, node, vec![], true, later, taste).unwrap();
    let quick = step();
    assert!(quick != 0);
    assert_eq!(all(&s).unwrap(), was);
    drop(s);
    let s = Shared::open(&store).unwrap();
    assert!(s.read().groups[0].step == quick && all(&s).unwrap() == was, "после открытия заново");
    fs::remove_dir_all(dir).unwrap();
}
