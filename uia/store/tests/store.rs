//! Сохранность на настоящем хранилище: ум просит что попало, в том числе вредное, работу обрывают где попало, а каждый
//! файл читается прежним.
use std::collections::{HashMap, HashSet};
use std::fs;
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
use uia::codec::{Codec, Effort, LZMA_TEXT};
use uia::forms::AS_IS;
use uia::mind::{Order, Taste, cool, foresee, learn, settle, tick};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};
use uia::core::Entry;
use uia::store::{BRISK, COPY, Choice, Group, HOME, Kind, Note, PAGE, Shared, fetch, read_all};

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

/// Хранилище на диске, который ничего не стоит: решения зависят от работы процессора, а не от того, чем диск занят сейчас.
fn still(dir: &Path) -> Shared {
    let s = Shared::open(dir).unwrap();
    s.rig.still.store(true, Ordering::Relaxed);
    s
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
                    let (evil, step) = (d.roll(5), [HOME, COPY, BRISK][d.roll(3) as usize]);
                    let asked: usize = jobs.iter().map(Vec::len).sum();
                    let desk = shared.desk();
                    let (_, moved) = shared.lay(&jobs, |_| step, |s, j, _| {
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

/// Где живёт нужное группе: страниц нужно; страниц в упаковках, где они живут, поднимать придётся все; что это за дома;
/// из домов ли читают; сколько страниц лежит ещё и в копиях.
fn house(s: &Shared, group: usize) -> (usize, usize, Vec<u8>, bool, usize) {
    let s = s.read();
    let info = |p: u32| s.env.cells.info[p as usize].as_ref().unwrap();
    let need = s.pages_of(&s.groups[group].touched);
    let mut packs: Vec<u32> = need.iter().map(|&i| s.home[i as usize].unwrap().pack).collect();
    packs.sort();
    packs.dedup();
    let mut steps: Vec<u8> = packs.iter().map(|&p| info(p).spec.step).collect();
    steps.sort();
    steps.dedup();
    let direct = need.iter().all(|&i| s.env.table[i as usize] == Entry::At(s.home[i as usize].unwrap()));
    (need.len(), packs.iter().map(|&p| info(p).spec.pages as usize).sum(), steps, direct, s.env.cells.info.iter().flatten().filter(|p| p.spec.step == COPY).map(|p| p.spec.pages as usize).sum())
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
    settle(&shared, 0, taste).unwrap();
    let one = shared.read().nodes.iter().position(|n| n.name == "one").unwrap() as u32;
    learn(&shared, one, (0..20).map(|b| (one, b * 2)).collect(), true, 1000, taste).unwrap();
    learn(&shared, one, vec![(one, 41), (one, 0)], true, 2000, taste).unwrap();
    let steps: Vec<u8> = [1, 10, 100, 1000, 10_000, 100_000].iter().map(|days| { tick(&shared, 2000 + days * 86_400, taste).unwrap(); shared.read().groups[0].step }).collect();
    assert!(steps.windows(2).all(|w| w[0] >= w[1]) && *steps.last().unwrap() == 0, "со временем только спуск, в конце дом: {steps:?}");
    assert_eq!(all(&shared).unwrap(), truth);
    drop(shared);
    let log = fs::read(dir.join("log")).unwrap();
    let (mut tried, mut torn) = (0, 0);
    for k in (0..log.len()).step_by(61).chain(log.len().saturating_sub(300)..log.len()) {
        // места освобождённых упаковок к концу работы уже пусты, поэтому обрыв проверяется на среде без возврата места
        fs::write(cut.join("log"), &log[..k]).unwrap();
        fs::copy(dir.join("packs"), cut.join("packs")).unwrap();
        let s = Shared::open(&cut).unwrap();
        // ни байта не пропало: начало осталось в журнале, оборванный хвост отложен
        let aside = fs::read(cut.join("log.torn")).unwrap_or_default().split_off(torn);
        torn += aside.len();
        assert!(log[..k].ends_with(&aside) && fs::read(cut.join("log")).unwrap().starts_with(&log[..k - aside.len()]), "обрыв на {k}: хвост журнала пропал");
        let files = s.read().nodes.len();
        if files > 1 {
            let now = s.read();
            let live = now.env.table.iter().filter_map(|e| if let uia::core::Entry::At(l) = e { Some(l.pack) } else { None }).all(|p| now.env.cells.info[p as usize].is_some());
            assert!(live, "обрыв на {k}: таблица ссылается на освобождённое");
            assert!(now.home.iter().flatten().all(|l| now.env.cells.info[l.pack as usize].is_some()), "обрыв на {k}: дом в освобождённом");
        }
        tried += 1;
    }
    assert!(tried > 300 && torn > 0);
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
    settle(&shared, 0, taste).unwrap();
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

/// Один испорченный бит в любой упаковке: чтение отказывает, а не отдаёт мусор.
#[test]
fn one_bit_is_noticed() {
    let mut d = Dice(77);
    let (src, dir) = (fresh("bit-src"), fresh("bit"));
    tree(&src, &mut d);
    let truth = truth(&src);
    let shared = Shared::open(&dir).unwrap();
    shared.add(&src).unwrap();
    settle(&shared, 0, Taste { pack: 32, ..Default::default() }).unwrap();
    let packs: Vec<(u64, u64)> = shared.read().env.cells.info.iter().flatten().map(|p| (p.spec.off, p.spec.len as u64)).collect();
    drop(shared);
    let good = fs::read(dir.join("packs")).unwrap();
    for &(off, len) in &packs {
        let mut bad = good.clone();
        bad[(off + d.roll(len)) as usize] ^= 1 << d.roll(8);
        fs::write(dir.join("packs"), bad).unwrap();
        assert_eq!(all(&Shared::open(&dir).unwrap()), None);
    }
    fs::write(dir.join("packs"), good).unwrap();
    assert_eq!(all(&Shared::open(&dir).unwrap()).unwrap(), truth);
    assert!(packs.len() > 10, "упаковок мало: {}", packs.len());
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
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
    let (_, moved) = shared.lay(&[pages.clone()], |_| HOME, |s, _, _| {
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

/// Опору не выбивают: пока на упаковку опирается другая, она цела, хоть из неё самой уже никто не читает. Опора здесь
/// задана прямо: ум выбирает её по данным, и порчу такая проверка ловила бы лишь иногда.
#[test]
fn base_stays() {
    let mut d = Dice(66);
    let (src, dir) = (fresh("base-src"), fresh("base"));
    tree(&src, &mut d);
    let truth = truth(&src);
    let s = Shared::open(&dir).unwrap();
    s.add(&src).unwrap();
    let pages: Vec<u32> = (0..s.read().src.len() as u32).collect();
    let (old, new) = pages.split_at(pages.len() / 2);
    let lay = |what: &[u32], base: Option<(u32, &[u32])>| {
        let (packs, moved) = s.lay(&[what.to_vec()], |_| HOME, |s, _, _| {
            let read = |pages: &[u32]| read_all(&s.env.cells.desk, &s.find(pages)?);
            let under = match base { Some((_, pages)) => read(pages)?, None => vec![] };
            Some(Choice { form: AS_IS, codec: LZMA_TEXT, bytes: LZMA_TEXT.pack(&read(what)?, &under, Effort::Full), base: base.iter().map(|b| b.0).collect() })
        }).unwrap();
        assert_eq!(moved, what.len());
        packs[0]
    };
    let first = lay(old, None);
    let leaning = lay(new, Some((first, old)));
    lay(old, None);
    assert!(!s.read().env.used(|l| l.pack == first), "из опоры ещё читают: проверять нечего");
    assert_eq!(s.retire(&[first]).unwrap(), 0, "опора выбита уборкой");
    s.sweep().unwrap();
    s.desk().clear();
    assert!(s.read().env.cells.info[first as usize].is_some(), "опора выбита подметанием");
    assert_eq!(all(&s), Some(truth.clone()));
    // опираться стало некому: теперь свободна и она
    lay(new, None);
    assert_eq!((s.retire(&[leaning]).unwrap(), s.retire(&[first]).unwrap()), (1, 1));
    s.desk().clear();
    assert_eq!(all(&s), Some(truth));
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
}

/// Пока место страницы держат в руках, оно не исчезнет: упаковку можно и освободить, и подмести за ней, но диску она
/// достанется не раньше, чем её дочитают.
#[test]
fn readers_finish() {
    let (src, dir) = (fresh("held-src"), fresh("held"));
    tree(&src, &mut Dice(77));
    let s = Shared::open(&dir).unwrap();
    s.add(&src).unwrap();
    let pages: Vec<u32> = (0..s.read().src.len() as u32).collect();
    let lay = || s.lay(&[pages.clone()], |_| HOME, |s, _, _| Some(Choice { form: AS_IS, codec: LZMA_TEXT, bytes: LZMA_TEXT.pack(&read_all(&s.env.cells.desk, &s.find(&pages)?)?, &[], Effort::Full), base: vec![] })).unwrap().0[0];
    let first = lay();
    let held = s.read().find(&pages).unwrap();
    let right = read_all(&s.desk(), &held).unwrap();
    lay();
    assert_eq!(s.retire(&[first]).unwrap(), 1);
    s.sweep().unwrap();
    s.desk().clear();
    let full = s.place().unwrap();
    assert!(read_all(&s.desk(), &held) == Some(right), "место исчезло, пока его держали");
    drop(held);
    s.desk().clear();
    // последним упаковку отпускает поток, который её распаковывал, а он ещё может заканчивать
    let began = Instant::now();
    while s.place().unwrap() >= full { assert!(began.elapsed() < Duration::from_secs(20), "дочитанное диску не вернулось"); std::thread::sleep(Duration::from_millis(5)) }
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
}

/// Работу оборвали между укладкой копии и записью о том, чья она: ближайшая ночь ничью копию убирает.
#[test]
fn nobodys_copy() {
    let (src, dir) = (fresh("lost-src"), fresh("lost"));
    tree(&src, &mut Dice(5));
    let truth = truth(&src);
    let s = Shared::open(&dir).unwrap();
    s.add(&src).unwrap();
    settle(&s, 1_800_000_000, Taste::default()).unwrap();
    let pages: Vec<u32> = (0..40).collect();
    let copies = || s.read().env.cells.info.iter().flatten().filter(|p| p.spec.step == COPY).count();
    s.lay(&[pages.clone()], |_| COPY, |s, _, _| Some(Choice { form: AS_IS, codec: LZMA_TEXT, bytes: LZMA_TEXT.pack(&read_all(&s.env.cells.desk, &s.find(&pages)?)?, &[], Effort::Full), base: vec![] })).unwrap();
    assert_eq!(copies(), 1);
    assert!(tick(&s, 1_800_000_000, Taste::default()).unwrap() > 0 && copies() == 0, "ничья копия осталась");
    assert_eq!(all(&s), Some(truth));
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
}

/// Диск изредка замирает на четверть секунды. На какое бы чтение остановка ни пришлась, решения она не меняет.
#[test]
fn one_stall_decides_nothing() {
    let dir = fresh("stall");
    let (src, store, one) = (dir.join("src"), dir.join("store"), dir.join("one"));
    fs::create_dir_all(&src).unwrap();
    fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("program")).unwrap();
    let (now, taste) = (1_800_000_000, Taste::default());
    let (node, guess) = {
        let s = Shared::open(&store).unwrap();
        s.add(&src).unwrap();
        settle(&s, now, taste).unwrap();
        foresee(&s).unwrap();
        let r = s.read();
        (r.groups[0].node, r.groups[0].touched.clone())
    };
    for k in 0.. {
        let _ = fs::remove_dir_all(&one);
        fs::create_dir_all(&one).unwrap();
        for f in ["log", "packs"] { fs::copy(store.join(f), one.join(f)).unwrap(); }
        let s = still(&one);
        *s.rig.reads.lock().unwrap() = [vec![255], vec![0; k]].concat();
        learn(&s, node, guess.clone(), true, now, taste).unwrap();
        let first = s.read().groups[0].step;
        tick(&s, now + 86_400, taste).unwrap();
        assert_eq!((first, s.read().groups[0].step), (1, 1), "остановка на чтении {k}");
        // столько чтений не понадобилось: перебраны все
        if !s.rig.reads.lock().unwrap().is_empty() { assert!(k > 6, "{k}"); break }
    }
    fs::remove_dir_all(dir).unwrap();
}

/// Диск почти полон. Новое ложится прежде, чем освобождается старое, поэтому дома и глубина ждут, пока места не станет
/// довольно, а нужное лежит в быстрых копиях. Кончилось место посреди работы — всё читается, недописанное возвращается
/// диску сразу, а потом работа доделывается.
#[test]
fn full_disk() {
    let dir = fresh("full");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("program")).unwrap();
    let was = HashMap::from([(PathBuf::from("program"), fs::read(src.join("program")).unwrap())]);
    let (now, day, taste) = (1_800_000_000, 86_400, Taste { pack: 32, price: 1, ..Default::default() });
    let s = still(&store);
    s.add(&src).unwrap();
    settle(&s, now, taste).unwrap();
    foresee(&s).unwrap();
    let free = |said: u64, left: u64| *s.rig.free.lock().unwrap() = Some((said, left));
    let sound = |place: u64| { s.desk().clear(); assert!(s.place().unwrap() <= place && all(&s).unwrap() == was, "занято {} вместо {place}", s.place().unwrap()) };
    let (node, cold, much) = (s.read().groups[0].node, s.place().unwrap(), u64::MAX);
    let start: Vec<(u32, u32)> = (0..640).filter(|b| b % 32 < 8).map(|b| (node, b)).collect();
    free(much, 100_000);
    assert!(learn(&s, node, start.clone(), true, now, taste).is_err(), "копии влезли");
    sound(cold + 8192);
    free(much, much);
    learn(&s, node, start, true, now, taste).unwrap();
    let (noon, laid) = (s.place().unwrap(), house(&s, 0));
    assert!(noon > cold + 100_000 && laid.4 > 0);
    free(noon - 1, much);
    assert_eq!(tick(&s, now + day, taste).unwrap(), 0, "работает, хотя места нет");
    assert_eq!((house(&s, 0), s.place().unwrap()), (laid, noon));
    // место кончается то раньше, то позже: на плотном доме, на быстром, в глубине
    for (days, home) in [(1, BRISK), (4000, HOME)] {
        let mut failed = 0;
        for left in (0..).map(|k| k * cold / 6) {
            free(much, left);
            if tick(&s, now + days * day, taste).is_ok() { break }
            // дом, собранный до того, как место кончилось, остаётся, а прежние упаковки держат и то, что из них ушло
            sound(noon + noon / 8);
            failed += 1;
        }
        assert!(failed > 1 && house(&s, 0).2 == [home] && house(&s, 0).4 == 0, "{failed}, {:?}", house(&s, 0));
        free(much, much);
        assert_eq!(tick(&s, now + days * day, taste).unwrap(), 0);
        sound(noon);
    }
    fs::remove_dir_all(dir).unwrap();
}

/// Журналу некуда расти, хвост у него оборван, а в хранилище лежат ничьи упаковки: ни отложить хвост, ни записать, что они
/// свободны, не выйдет. Хранилище всё равно открывается, отдаёт всё, говорит о потерянном хвосте и возвращает диску то, что
/// освободили прежде: на полном диске это место нужнее всего. Появилось место — первое же открытие подметает и возвращает
/// всё сразу, второго не нужно. Упаковки мелкие: блок диска, который они делят, порознь не вернула бы ни одна.
#[test]
fn opens_when_full() {
    let dir = fresh("tight");
    let (src, store) = (dir.join("src"), dir.join("store"));
    tree(&src, &mut Dice(31));
    let truth = truth(&src);
    {
        let s = Shared::open(&store).unwrap();
        s.add(&src).unwrap();
        let pages: Vec<u32> = (0..s.read().src.len() as u32).collect();
        let jobs: Vec<Vec<u32>> = pages.chunks(2).map(<[u32]>::to_vec).collect();
        for _ in 0..2 { s.lay(&jobs, |_| HOME, |s, j, _| Some(Choice { form: AS_IS, codec: LZMA_TEXT, bytes: LZMA_TEXT.pack(&read_all(&s.env.cells.desk, &s.find(&jobs[j])?)?, &[], Effort::Full), base: vec![] })).unwrap(); }
        // первые упаковки теперь ничьи: половину освободили, но место вернуть не успели, об остальных журнал ещё не знает
        assert_eq!(s.retire(&(0..jobs.len() as u32 / 2).collect::<Vec<_>>()).unwrap(), jobs.len() / 2);
    }
    let (log, blocks) = (fs::read(store.join("log")).unwrap(), || fs::metadata(store.join("packs")).unwrap().blocks() * 512);
    let (before, whole) = (blocks(), fs::metadata(store.join("packs")).unwrap().len());
    fs::write(store.join("log"), [&log[..], &[7; 9]].concat()).unwrap();
    // ни один файл не вырастет ни на байт: так запись кончается и на полном диске
    let full = std::process::Command::new("sh").args(["-c", "trap '' XFSZ; ulimit -f 0; exec \"$0\" \"$@\"", env!("CARGO_BIN_EXE_uia"), "check"]).args([&store, &src]).output().unwrap();
    assert!(full.status.success() && fs::read(store.join("log")).unwrap() == log, "{full:?}");
    assert!(String::from_utf8_lossy(&full.stderr).contains("байт: 9, отброшен без копии"), "{full:?}");
    assert!(blocks() + whole / 5 < before, "освобождённое прежде не вернулось: было {before}, стало {}", blocks());
    let look = || { let s = Shared::open(&store).unwrap(); (s.place().unwrap(), all(&s)) };
    let first = look();
    // осталась вторая половина; запас — на неполные блоки по краям и на служебные блоки самой файловой системы
    assert!(blocks() < whole / 2 + 4 * fs::metadata(store.join("packs")).unwrap().blksize(), "вернулось не всё: занято {} из {whole}", blocks());
    assert!(first.1 == Some(truth) && fs::metadata(store.join("log")).unwrap().len() > log.len() as u64);
    assert_eq!(first.0, look().0, "освобождённое вернулось только со второго раза");
    fs::remove_dir_all(dir).unwrap();
}

/// Одной программе быстрые копии положить некуда, а у соседки срок копий вышел: место соседки возвращается, не дожидаясь
/// первой.
#[test]
fn neighbour_gives_back() {
    let mut d = Dice(99);
    let dir = fresh("gives");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    for name in ["first", "second"] {
        let text: Vec<u8> = (0..128 * PAGE).map(|_| b"etaoin shrdlu"[d.roll(13) as usize]).collect();
        fs::write(src.join(name), text).unwrap();
        fs::set_permissions(src.join(name), std::os::unix::fs::PermissionsExt::from_mode(0o755)).unwrap();
    }
    let (taste, now, age) = (Taste { pack: 32, price: 1, ..Default::default() }, 1_800_000_000, 100_000 * 86_400);
    let s = still(&store);
    s.add(&src).unwrap();
    settle(&s, now, taste).unwrap();
    let [first, second] = ["first", "second"].map(|name| (1..).find(|&n| s.read().nodes[n as usize].name == name).unwrap());
    let run = |n: u32, at: u64| learn(&s, n, (0..64).map(|k| (n, 2 * k)).collect(), true, at, taste);
    let copies = |k: usize| s.read().groups[k].packs.len();
    run(first, now).unwrap();
    run(second, now).unwrap();
    cool(&s, now + age, taste).unwrap();
    run(second, now + age).unwrap();
    assert!(copies(0) == 0 && copies(1) > 0);
    *s.rig.free.lock().unwrap() = Some((0, 0));
    assert!(run(first, now + 2 * age).is_err() && cool(&s, now + 2 * age, taste).is_err());
    assert_eq!(copies(1), 0, "копии соседки остались");
    fs::remove_dir_all(dir).unwrap();
}

/// Сколько места свободно, среда узнаёт у самого диска.
#[test]
fn asks_the_disk() {
    let dir = fresh("room");
    let s = Shared::open(&dir).unwrap();
    let df = std::process::Command::new("df").args(["-B1", "--output=avail"]).arg(&dir).output().unwrap().stdout;
    let free: u64 = String::from_utf8(df).unwrap().lines().last().unwrap().trim().parse().unwrap();
    // соседние проверки в это время пишут своё
    assert!(s.room().abs_diff(free) < 1 << 31, "среда говорит {}, диск — {free}", s.room());
    fs::remove_dir_all(dir).unwrap();
}

/// Опечатка в имени: заводит хранилище только `pack`, остальные команды отказываются и ничего не оставляют.
#[test]
fn no_store_here() {
    let dir = fresh("typo");
    let run = |a: &[&str]| std::process::Command::new(env!("CARGO_BIN_EXE_uia")).args(a).current_dir(&dir).output().unwrap().status.success();
    fs::create_dir(dir.join("src")).unwrap();
    fs::write(dir.join("src/a"), "а").unwrap();
    // `mount` последним: заведи он пустое хранилище, он показывал бы его, пока не остановят
    for a in [&["check", "нет"][..], &["check", "нет", "src"], &["unpack", "нет", "новое"], &["tick", "нет", "1"], &["miss", "нет"], &["show", "нет"], &["mount", "нет", "src"]] {
        assert!(!run(a) && !dir.join("нет").exists(), "{a:?}");
    }
    assert!(run(&["pack", "есть", "src"]) && run(&["check", "есть", "src"]) && run(&["show", "есть"]));
    // пустая папка — тоже хранилище, только мерить в нём нечего: отказ, а не падение
    fs::create_dir(dir.join("ничего")).unwrap();
    assert!(run(&["pack", "пустое", "ничего"]) && run(&["check", "пустое", "ничего"]));
    let miss = std::process::Command::new(env!("CARGO_BIN_EXE_uia")).args(["miss", "пустое"]).current_dir(&dir).output().unwrap();
    assert!(miss.status.code() == Some(1) && String::from_utf8_lossy(&miss.stderr).contains("ни одной страницы"), "{miss:?}");
    fs::remove_dir_all(dir).unwrap();
}

/// Программа каждый день просит ещё по странице из каждой упаковки. За раз уходит горстка, но в счёт идут и ушедшие
/// раньше: прежних копий в упаковке всегда меньше шестнадцатой части.
#[test]
fn drop_by_drop() {
    let mut d = Dice(88);
    let dir = fresh("drops");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    let words: Vec<Vec<u8>> = (0..3000).map(|_| (0..3 + d.roll(7)).map(|_| b'a' + d.roll(26) as u8).chain([b' ']).collect()).collect();
    let text: Vec<u8> = (0..400_000).flat_map(|_| words[d.roll(3000) as usize].clone()).take(512 * PAGE).collect();
    fs::write(src.join("program"), &text).unwrap();
    fs::set_permissions(src.join("program"), std::os::unix::fs::PermissionsExt::from_mode(0o755)).unwrap();
    // без образцов: их держат другие
    let (taste, now, day) = (Taste { pack: 64, price: 1, order: Order::File, ..Default::default() }, 1_800_000_000, 86_400);
    let s = still(&store);
    s.add(&src).unwrap();
    settle(&s, now, taste).unwrap();
    let node = (1..).find(|&n| s.read().nodes[n as usize].name == "program").unwrap();
    for t in 0..12 {
        learn(&s, node, (0..8).map(|k| (node, k * 64 + 5 * t as u32)).collect(), true, now + t * day, taste).unwrap();
        assert_eq!(tick(&s, now + t * day, taste).unwrap(), 1);
        let r = s.read();
        let mut live: HashMap<u32, usize> = HashMap::new();
        for l in r.home.iter().flatten() { *live.entry(l.pack).or_default() += 1 }
        for p in r.env.cells.info.iter().flatten() {
            let (all, here) = (p.spec.pages as usize, live.get(&p.id).copied().unwrap_or(0));
            assert!((all - here) * 16 < all, "сутки {t}: в упаковке {} живых {here} из {all}", p.id);
        }
    }
    s.desk().clear();
    assert_eq!(all(&s).unwrap(), HashMap::from([(PathBuf::from("program"), text)]));
    fs::remove_dir_all(dir).unwrap();
}

/// Дом не сносят, пока страницу читают из копии: копию однажды уберут, и вернуться будет некуда. Переезд дома копию не
/// отнимает.
#[test]
fn home_stays() {
    let mut d = Dice(77);
    let (src, dir) = (fresh("home-src"), fresh("home"));
    tree(&src, &mut d);
    let truth = truth(&src);
    let s = Shared::open(&dir).unwrap();
    s.add(&src).unwrap();
    let pages: Vec<u32> = (0..s.read().src.len() as u32).collect();
    let lay = |step: u8| {
        let (packs, moved) = s.lay(&[pages.clone()], |_| step, |s, _, _| Some(Choice { form: AS_IS, codec: Codec::Zstd, bytes: Codec::Zstd.pack(&read_all(&s.env.cells.desk, &s.find(&pages)?)?, &[], Effort::Quick), base: vec![] })).unwrap();
        assert_eq!(moved, pages.len());
        packs[0]
    };
    let from = |p: u32| s.read().env.used(|l| l.pack == p);
    let (first, copy) = (lay(HOME), lay(COPY));
    assert!(!from(first), "из дома ещё читают: проверять нечего");
    assert_eq!(s.retire(&[first]).unwrap(), 0, "дом снесён, пока читали копию");
    let second = lay(BRISK);
    assert!(from(copy) && !from(second), "переезд дома отнял копию");
    assert_eq!((s.retire(&[first]).unwrap(), s.retire(&[copy]).unwrap()), (1, 1));
    assert!(from(second) && s.read().home.iter().all(|l| l.is_some_and(|l| l.pack == second)));
    s.desk().clear();
    assert_eq!(all(&s), Some(truth.clone()));
    drop(s);
    assert_eq!(all(&Shared::open(&dir).unwrap()), Some(truth), "после открытия заново");
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
}

/// Страницы каждой мелкой упаковки расходятся по всем крупным, а на стол влезает половина крупных. Сверка при переезде
/// распаковывает немногим больше, чем есть: каждую крупную один раз, а не заново ради каждой мелкой.
#[test]
fn shuffled_move() {
    let (src, dir) = (fresh("mixed-src"), fresh("mixed"));
    let (small, big) = (16, 12);          // страниц в мелкой, крупных упаковок
    let count = 96 * small;
    let mut d = Dice(41);
    let text: Vec<u8> = (0..count * PAGE).map(|_| d.roll(256) as u8).collect();
    fs::write(src.join("one"), &text).unwrap();
    let s = Shared::open(&dir).unwrap();
    s.add(&src).unwrap();
    let pages: Vec<u32> = (0..count as u32).collect();
    // что укладывается, известно и так: со стола берёт только сверка
    let lay = |jobs: &[Vec<u32>]| s.lay(jobs, |_| HOME, |_, j, _| Some(Choice { form: AS_IS, codec: Codec::Raw, bytes: jobs[j].iter().flat_map(|&i| &text[i as usize * PAGE..][..PAGE]).copied().collect(), base: vec![] })).unwrap().1;
    assert_eq!(lay(&pages.chunks(small).map(<[u32]>::to_vec).collect::<Vec<_>>()), count);
    let desk = s.desk();
    desk.clear();
    desk.room.store(count / 2 * PAGE, Ordering::Relaxed);
    let before = desk.lifted.load(Ordering::Relaxed);
    assert_eq!(lay(&(0..big).map(|k| pages.iter().copied().skip(k).step_by(big).collect()).collect::<Vec<_>>()), count);
    // крупные — раз, мелкие — раз на каждую из четырёх волн; запас вдвое
    let lifted = desk.lifted.load(Ordering::Relaxed) - before;
    assert!(lifted <= 10 * count, "распаковано страниц {lifted}, а их {count}");
    assert!(all(&s) == Some(HashMap::from([(PathBuf::from("one"), text)])), "файл читается не таким, каким его положили");
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
}

/// Среда учится и наводит дневной порядок, пока читают другое: то, что читатель уже поднял, со стола не сметается.
#[test]
fn lesson_aside() {
    let mut d = Dice(47);
    let (src, dir) = (fresh("aside-src"), fresh("aside"));
    tree(&src, &mut d);
    let (s, taste) = (still(&dir), Taste { pack: 32, ..Default::default() });
    s.add(&src).unwrap();
    settle(&s, 0, taste).unwrap();
    let file = |name: &str| { let s = s.read(); let n = s.nodes.iter().position(|n| n.name == name).unwrap() as u32; let Kind::File { pages, .. } = &s.nodes[n as usize].kind else { panic!() }; (n, pages.clone()) };
    let ((_, text), (records, body), desk) = (file("text"), file("records"), s.desk());
    let read = |pages: &[u32]| { let places = s.read().find(pages).unwrap(); assert!(read_all(&desk, &places).is_some()); desk.lifted.load(Ordering::Relaxed) };
    read(&text);
    for now in [1, 2] { learn(&s, records, (0..body.len() as u32).map(|b| (records, b)).collect(), false, now, taste).unwrap() }
    assert!(s.read().groups[0].lift.iter().any(|&t| t > 0) && !s.read().groups[0].place.is_empty(), "урок ничего не мерил");
    cool(&s, 3, taste).unwrap();
    let before = desk.lifted.load(Ordering::Relaxed);
    assert_eq!(read(&text), before, "со стола смели то, что читали");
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
    settle(&shared, 0, taste).unwrap();
    let (places, desk) = { let s = shared.read(); (s.find(&(0..s.src.len() as u32).collect::<Vec<_>>()).unwrap(), s.env.cells.desk.clone()) };
    let right = read_all(&desk, &places).unwrap();
    desk.room.store(40 * PAGE, Ordering::Relaxed);
    // ждать не дольше минуты: вечное ожидание — такая же неудача, как чужая страница
    let (places, right, over) = (Arc::new(places), Arc::new(right), Arc::new(AtomicBool::new(false)));
    let (tell, hear) = std::sync::mpsc::channel();
    { let (desk, over) = (desk.clone(), over.clone()); std::thread::spawn(move || while !over.load(Ordering::Relaxed) { desk.clear(); std::thread::yield_now() }); }
    for k in 0..6u64 {
        let (places, right, desk, tell) = (places.clone(), right.clone(), desk.clone(), tell.clone());
        std::thread::spawn(move || {
            let mut d = Dice(100 + k);
            let wrong = (0..400).map(|_| d.roll(places.len() as u64) as usize).find(|&i| fetch(&desk, &places[i]).is_none_or(|x| x.bytes() != &right[i * PAGE..(i + 1) * PAGE]));
            let _ = tell.send(wrong);
        });
    }
    let end = Instant::now() + Duration::from_secs(60);
    let wrong: Vec<_> = (0..6).map(|_| hear.recv_timeout(end.saturating_duration_since(Instant::now()))).collect();
    over.store(true, Ordering::Relaxed);
    assert!(wrong.iter().all(|w| *w == Ok(None)), "не та страница или вечное ожидание: {wrong:?}");
    for p in [src, dir] { fs::remove_dir_all(p).unwrap() }
}

/// Жизнь программы: догадка по строению, запуск, ночь, забвение, снова запуск. Копировщик её не греет. Днём рядом с
/// плотным домом лежат быстрые копии, а после ночи каждая страница — один раз, на той ступени, какая ей нужна.
#[test]
fn warm_cold_warm() {
    let dir = fresh("life");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("program")).unwrap();
    let was = HashMap::from([(PathBuf::from("program"), fs::read(src.join("program")).unwrap())]);
    let taste = Taste::default();
    let s = still(&store);
    s.add(&src).unwrap();
    settle(&s, 1_800_000_000, taste).unwrap();
    assert_eq!(foresee(&s).unwrap(), 1);
    assert_eq!(foresee(&s).unwrap(), 0, "догадка делается один раз");
    let step = || s.read().groups[0].step;
    let (guess, cold) = (s.read().groups[0].touched.clone(), s.place().unwrap());
    assert!(guess.len() > 5 && s.read().groups[0].last == 0);
    let (now, day) = (1_800_000_000, 86_400);
    let node = s.read().groups[0].node;
    // копировщик прочёл всё, дважды: ничего не изменилось
    let whole: Vec<(u32, u32)> = (0..300).map(|b| (node, b)).collect();
    for _ in 0..2 { learn(&s, node, whole.clone(), false, now, taste).unwrap() }
    assert!(step() == 0 && s.read().groups[0].touched == guess && s.read().groups[0].last == 0);
    // первый запуск, всё угадано: быстрые копии сделаны
    learn(&s, node, guess.clone(), true, now, taste).unwrap();
    assert!(step() != 0 && s.place().unwrap() > cold, "после запуска программа не наготове");
    // тронули ещё много отрезков в разных местах: выучены и они
    let more: Vec<_> = (0..640).filter(|b| b % 32 < 8).map(|b| (node, b)).filter(|t| !guess.contains(t)).collect();
    learn(&s, node, more.clone(), true, now + 60, taste).unwrap();
    assert!(more.len() > 100 && step() != 0 && s.read().groups[0].touched.len() == guess.len() + more.len());
    let (need, lifted, steps, direct, copies) = house(&s, 0);
    assert!(lifted > 2 * need && steps == [HOME] && !direct && copies == need, "{:?}", house(&s, 0));
    let noon = s.place().unwrap();
    // первая же ночь: нужное переехало в быстрый дом, поднимается ровно оно, лишних копий нет
    let calm = Taste { price: 1, ..taste };  // быстрое окупается недели, а не дни: не всё ли равно, насколько быстра машина
    assert_eq!(tick(&s, now + day, calm).unwrap(), 1);
    assert_eq!((house(&s, 0), step()), ((need, need, vec![BRISK], true, 0), 1));
    assert!(s.place().unwrap() < noon - (noon - cold) / 4, "ночь места не вернула: {} было {noon}, до запуска {cold}", s.place().unwrap());
    assert_eq!(tick(&s, now + day, calm).unwrap(), 0, "вторая ночь опять что-то делает");
    // назавтра тронули и новое: копия легла только для него, а ночью переехало и оно
    let news: Vec<_> = (0..640).filter(|b| b % 32 >= 24).map(|b| (node, b)).filter(|t| !guess.contains(t) && !more.contains(t)).collect();
    learn(&s, node, [guess.clone(), news.clone()].concat(), true, now + 2 * day, calm).unwrap();
    assert!(news.len() > 100 && step() != 0 && house(&s, 0).4 == news.len(), "{:?}", house(&s, 0));
    assert_eq!(tick(&s, now + 2 * day, calm).unwrap(), 1);
    let need = need + news.len();
    assert_eq!((house(&s, 0), step()), ((need, need, vec![BRISK], true, 0), 1));
    // без покоя быстрый дом не трогают, как бы давно ни запускали
    assert_eq!(cool(&s, now + 3000 * day, taste).unwrap(), 0);
    // забыли надолго: нужное снова в плотном доме, но в своём; ненужное у программы покрупнее могло уйти и в глубину
    let later = now + 4000 * day;
    assert!(tick(&s, later, taste).unwrap() > 0);
    assert_eq!((house(&s, 0), step()), ((need, need, vec![HOME], true, 0), 0));
    // половина программы теперь в упаковках поменьше, это стоит места, но прежних упаковок не осталось
    assert!(s.place().unwrap() < cold + cold / 4, "переезд занял {} сверх {cold}", s.place().unwrap() - cold);
    // запустили снова, ничего нового не тронув: опять наготове, не дожидаясь ночи
    learn(&s, node, vec![], true, later, taste).unwrap();
    assert!(step() == 1 && house(&s, 0).4 == need && !house(&s, 0).3);
    assert_eq!(all(&s).unwrap(), was);
    drop(s);
    let s = still(&store);
    assert!(s.read().groups[0].step == 1 && all(&s).unwrap() == was, "после открытия заново");
    // покоя нет, но копии, которые не окупаются, уходят и без него
    assert!(cool(&s, later + 1, taste).unwrap() == 0 && s.read().groups[0].step == 1);
    assert!(cool(&s, later + 4000 * day, taste).unwrap() == 1 && s.read().groups[0].step == 0);
    assert_eq!(all(&s).unwrap(), was);
    fs::remove_dir_all(dir).unwrap();
}

/// Программы вперемешку просят и своё, и общее: общее живёт у одной из них, и соседи не отнимают его друг у друга каждую
/// ночь. У родственницы своего — горстка, у близнеца — ничего, а наготове и они. Рядом прочий файл, из которого дважды прочли страницы вразброс: они собраны вместе, но дом у них плотный,
/// а читаются они из копий.
#[test]
fn neighbours() {
    let mut d = Dice(66);
    let dir = fresh("near");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    // страницы из слов одного словаря: плотный кодек ужимает их заметно лучше быстрого
    let words: Vec<Vec<u8>> = (0..3000).map(|_| (0..3 + d.roll(7)).map(|_| b'a' + d.roll(26) as u8).chain([b' ']).collect()).collect();
    let page = |d: &mut Dice| -> Vec<u8> { let mut x = vec![]; while x.len() < PAGE { x.extend(&words[d.roll(3000) as usize]) } x.truncate(PAGE); x };
    let shared: Vec<Vec<u8>> = (0..150).map(|_| page(&mut d)).collect();
    // у каждой пары программ своё общее: по полсотни страниц, рассыпанных среди своих
    for (k, skip) in [("a", 0), ("b", 1), ("c", 2)] {
        let x: Vec<u8> = (0..600).flat_map(|i| if i % 4 == 0 && (i / 4) % 3 != skip { shared[i / 4].clone() } else { page(&mut d) }).collect();
        fs::write(src.join(k), x).unwrap();
        fs::set_permissions(src.join(k), std::os::unix::fs::PermissionsExt::from_mode(0o755)).unwrap();
    }
    for name in ["kin", "twin"] { fs::copy(src.join("c"), src.join(name)).unwrap(); }  // вместе с правами
    let mut x = fs::read(src.join("c")).unwrap();
    for i in (1..600).step_by(50) { x[i * PAGE..][..PAGE].copy_from_slice(&page(&mut d)) }
    fs::write(src.join("kin"), x).unwrap();
    fs::write(src.join("paper"), (0..1200).flat_map(|_| page(&mut d)).collect::<Vec<u8>>()).unwrap();
    let was: HashMap<PathBuf, Vec<u8>> = ["a", "b", "c", "kin", "twin", "paper"].iter().map(|n| (PathBuf::from(n), fs::read(src.join(n)).unwrap())).collect();
    let (taste, now, day) = (Taste::default(), 1_800_000_000, 86_400);
    let s = still(&store);
    s.add(&src).unwrap();
    settle(&s, now, taste).unwrap();
    let node = |name: &str| s.read().nodes.iter().position(|n| n.name == name).unwrap() as u32;
    for name in ["a", "b", "c", "kin"] { let n = node(name); learn(&s, n, (0..400).map(|b| (n, b)).collect(), true, now, taste).unwrap() }
    let paper = node("paper");
    for _ in 0..2 { learn(&s, paper, (0..1200).step_by(12).map(|b| (paper, b)).collect(), false, now, taste).unwrap() }
    let calm = Taste { price: 1, ..taste };
    assert_eq!(tick(&s, now + day, calm).unwrap(), 5);
    assert_eq!(tick(&s, now + day, calm).unwrap(), 0, "вторая ночь опять что-то делает");
    for k in 0..4 { let h = house(&s, k); assert!(h.2 == [BRISK] && h.3, "программа {k}: {h:?}") }
    let (once, laid) = {
        let s = s.read();
        let need: std::collections::HashSet<u32> = (0..4).flat_map(|k| s.pages_of(&s.groups[k].touched)).collect();
        (need.len(), s.env.cells.info.iter().flatten().filter(|p| p.spec.step == BRISK).map(|p| p.spec.pages as usize).sum::<usize>())
    };
    assert!(once < 1200 - 50 && laid == once, "общее лежит не один раз: {laid} вместо {once}");
    let h = house(&s, 4);
    assert_eq!(h, (100, 100, vec![HOME], false, 100), "прочий файл");
    assert_eq!(all(&s).unwrap(), was);
    // близнеца запустили впервые: всё нужное ему уже в быстрых домах, копий он не требует. В первую ночь он, как все, строит
    // и меряет свой дом, а потом покой
    let (twin, place) = (node("twin"), s.place().unwrap());
    learn(&s, twin, (0..400).map(|b| (twin, b)).collect(), true, now + day, taste).unwrap();
    assert!(house(&s, 5) == (400, house(&s, 5).1, vec![BRISK], true, 100) && s.place().unwrap() == place, "{:?}", house(&s, 5));
    assert_eq!((tick(&s, now + day, calm).unwrap(), tick(&s, now + day, calm).unwrap()), (1, 0), "близнец отнимает общее каждую ночь");
    assert!(s.place().unwrap() < place + place / 50 && house(&s, 5).2 == [BRISK] && house(&s, 0).2 == [BRISK]);
    // им одним и пользуются, остальные забыты: остывая, соседи общее с собой не уносят
    learn(&s, twin, vec![(twin, 0)], true, now + 4000 * day, taste).unwrap();
    assert!(tick(&s, now + 4000 * day, taste).unwrap() > 0);
    let h = house(&s, 5);
    assert!(h.2 == [BRISK] && h.3, "у нужной отняли общее: {h:?}");
    for k in 0..2 { assert!(house(&s, k).2.contains(&HOME) && s.read().groups[k].step == 0, "программа {k} не остыла") }
    assert_eq!(tick(&s, now + 4000 * day, taste).unwrap(), 0, "соседи делят общее каждую ночь");
    // забыли все: у каждой свой плотный дом, общее по-прежнему у одной, и снова никто ни у кого не отнимает
    assert!(tick(&s, now + 8000 * day, taste).unwrap() > 0);
    let lifts = s.read().groups.iter().map(|g| (g.step, g.packs.len())).collect::<Vec<_>>();
    assert_eq!(lifts, vec![(0, 0); 6]);
    assert_eq!(tick(&s, now + 8000 * day, taste).unwrap(), 0, "соседи всё ещё делят общее");
    assert_eq!(all(&s).unwrap(), was);
    fs::remove_dir_all(dir).unwrap();
}

/// Программу ни разу не запускали, и она уходит в глубину, как только та возвращает хоть сколько-то места. Страницы, с
/// которых начался бы её запуск, остаются дома: среда угадала их по строению. Как быстра машина, здесь всё равно.
#[test]
fn start_stays_home() {
    let dir = fresh("start");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("program")).unwrap();
    let (taste, now) = (Taste { pack: 32, price: 1_000_000, ..Default::default() }, 1_800_000_000);
    let s = still(&store);
    s.add(&src).unwrap();
    settle(&s, now, Taste { rest: 4, ..taste }).unwrap();
    assert_eq!(foresee(&s).unwrap(), 1);
    assert!(tick(&s, now + 8000 * 86_400, taste).unwrap() > 0);
    let r = s.read();
    let start: std::collections::HashSet<u32> = r.pages_of(&r.groups[0].touched).into_iter().collect();
    let size = |i: usize| r.env.cells.info[r.home[i].unwrap().pack as usize].as_ref().unwrap().spec.pages as usize;
    let (at_start, rest): (Vec<usize>, Vec<usize>) = (0..r.src.len()).partition(|&i| start.contains(&(i as u32)));
    assert!(rest.iter().filter(|&&i| size(i) > 8 * taste.pack).count() > rest.len() / 2, "глубины нет");
    assert!(at_start.len() > 5 && at_start.iter().all(|&i| size(i) <= taste.pack), "начало запуска ушло в глубину");
    drop(r);
    fs::remove_dir_all(dir).unwrap();
}

/// Остывшую папку читают подряд. Похожие файлы лежат в больших упаковках вместе, но соседи по папке далеко друг от друга не
/// разошлись: иначе ради каждого мелкого файла большая упаковка распаковывалась бы заново.
#[test]
fn folder_from_the_deep() {
    let dir = fresh("folder");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    // шестнадцать видов вперемешку: похожи друг на друга только файлы одного вида
    let mut d = Dice(66);
    let words: Vec<Vec<u8>> = (0..16 * 40).map(|_| (0..300).map(|_| d.roll(256) as u8).collect()).collect();
    for n in 0..768 {
        let kind = d.roll(16) * 40;
        fs::write(src.join(format!("{n:03}")), (0..27).flat_map(|_| words[(kind + d.roll(40)) as usize].clone()).collect::<Vec<u8>>()).unwrap();
    }
    let (taste, now) = (Taste { pack: 16, ..Default::default() }, 1_800_000_000);
    let s = still(&store);
    s.add(&src).unwrap();
    settle(&s, now, taste).unwrap();
    let (desk, count, was, cold) = (s.desk(), s.read().src.len(), all(&s).unwrap(), s.place().unwrap());
    // на стол влезают две большие упаковки из шести
    desk.room.store(2 * 16 * taste.pack * PAGE, Ordering::Relaxed);
    assert!(tick(&s, now + 4000 * 86_400, taste).unwrap() > 0);
    let packs = s.read().home.iter().map(|l| l.unwrap().pack).collect::<HashSet<_>>().len();
    assert!(packs < count / taste.pack / 5 && s.place().unwrap() < cold * 2 / 3, "в глубину ушло не всё: упаковок {packs}, место {} из {cold}", s.place().unwrap());
    desk.clear();
    let before = desk.lifted.load(Ordering::Relaxed);
    assert!(all(&s).unwrap() == was, "из глубины читается не то");
    let lifted = desk.lifted.load(Ordering::Relaxed) - before;
    assert!(lifted <= 4 * count, "распаковано страниц {lifted}, а их {count}");
    fs::remove_dir_all(dir).unwrap();
}

/// Глубина: к чему давно не подходили, переезжает в большие упаковки, и место возвращается; нужное программе остаётся дома.
/// Порядок наводится один раз. Прочитанное недавно не переезжает. Понадобившееся программе из глубины возвращается. Где
/// места не выиграть, среда не становится больше.
#[test]
fn deep_and_back() {
    let dir = fresh("deep");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    // программа и три сборника одних и тех же абзацев: в малой упаковке почти все абзацы разные, в большой — почти все знакомые
    let mut d = Dice(55);
    let words: Vec<Vec<u8>> = (0..400).map(|_| (0..1000).map(|_| d.roll(256) as u8).collect()).collect();
    fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("program")).unwrap();
    for name in ["read", "unread", "leafed"] { fs::write(src.join(name), (0..3000).flat_map(|_| words[d.roll(400) as usize].clone()).collect::<Vec<u8>>()).unwrap() }
    let was: HashMap<PathBuf, Vec<u8>> = ["program", "read", "unread", "leafed"].iter().map(|n| (PathBuf::from(n), fs::read(src.join(n)).unwrap())).collect();
    let (taste, now, day) = (Taste { pack: 32, ..Default::default() }, 1_800_000_000, 86_400);
    let s = still(&store);
    s.add(&src).unwrap();
    settle(&s, now, Taste { rest: 4, ..taste }).unwrap();
    foresee(&s).unwrap();
    let node = |name: &str| s.read().nodes.iter().position(|n| n.name == name).unwrap() as u32;
    let (program, read, leafed) = (node("program"), node("read"), node("leafed"));
    let (guess, cold) = (s.read().groups[0].touched.clone(), s.place().unwrap());
    learn(&s, program, guess, true, now, taste).unwrap();
    // один сборник дважды пролистали, по странице из трёх; потом и он уйдёт в глубину и возвращаться каждую ночь не должен
    for _ in 0..2 { learn(&s, leafed, (0..732).step_by(3).map(|b| (leafed, b)).collect(), false, now, taste).unwrap() }
    // самая большая упаковка, в которой живёт хоть одна из этих страниц
    let largest = |pages: Vec<u32>| { let s = s.read(); pages.into_iter().map(|i| s.env.cells.info[s.home[i as usize].unwrap().pack as usize].as_ref().unwrap().spec.pages as usize).max().unwrap() };
    let file = |n: u32| { let Kind::File { pages, .. } = &s.read().nodes[n as usize].kind else { panic!() }; pages.clone() };
    let needed = || { let s = s.read(); s.pages_of(&s.groups[0].touched) };
    // первый взгляд — уже на другой день, а окупится переезд, при месте вчетверо дешевле обычного, суток через десять: запас
    // на машину побыстрее
    tick(&s, now + day, Taste { price: 1, ..taste }).unwrap();
    // быстрый дом программы — в упаковках до двух обычных
    assert!(largest((0..s.read().src.len() as u32).collect()) <= 2 * taste.pack, "рано");
    let (since, until) = { let p = file(node("unread"))[0] as usize; let s = s.read(); s.quiet[&s.home[p].unwrap().pack] };
    assert!(until > since + 1, "ещё и не смотрели");
    // один сборник прочли недавно: переезжают только другие
    learn(&s, read, (0..file(read).len() as u32).map(|b| (read, b)).collect(), false, now + 3999 * day, taste).unwrap();
    assert!(tick(&s, now + 4000 * day, taste).unwrap() > 0);
    assert!(largest(file(node("unread"))) > 8 * taste.pack && largest(file(leafed)) > 8 * taste.pack && largest(needed()) <= taste.pack);
    assert!(largest(file(read)) <= taste.pack, "прочитанное недавно уже в глубине");
    let half = s.place().unwrap();
    assert!(half < cold - cold / 16, "глубина не окупилась: {half} против {cold}");
    assert_eq!(all(&s).unwrap(), was);
    s.desk().clear();          // распакованное раньше второй раз не считается: со стола оно досталось бы даром
    let lifted = s.desk().lifted.load(Ordering::Relaxed);
    assert_eq!(tick(&s, now + 4000 * day, taste).unwrap(), 0, "второй обход опять что-то делает");
    assert_eq!(s.desk().lifted.load(Ordering::Relaxed), lifted, "второй обход опять пробует глубину");
    // прошло ещё столько же: переехал и он
    assert!(tick(&s, now + 8000 * day, taste).unwrap() > 0);
    assert!(largest(file(read)) > 8 * taste.pack && largest(needed()) <= taste.pack && s.place().unwrap() < half);
    // программа попросила то, чего раньше не просила: оно возвращается домой, даже когда держать её наготове дорого и даже
    // когда в глубине осталось малое из большого — страница, потом почти всё, кроме сорока, потом снова по одной
    let mut last = now + 8000 * day;
    for (price, home, but) in [(1_000_000, HOME, 0), (1_000_000, HOME, 40), (1_000_000, HOME, 0), (taste.price, BRISK, 0)] {
        let lives = |i: &u32| { let s = s.read(); let p = s.home[*i as usize].unwrap().pack; (s.env.cells.info[p as usize].as_ref().unwrap().spec.pages as usize, p) };
        let mut deep: Vec<u32> = file(program).into_iter().filter(|i| lives(i).0 > taste.pack).collect();
        // последними — страницы самой большой упаковки: сорок оставшихся одного вида и лягут вместе, какой бы ни была программа
        deep.sort();
        deep.dedup();
        deep.sort_by_key(lives);
        let more = if but > 0 { &deep[..deep.len() - but] } else { &deep[..1] }.iter().map(|&i| { let p = s.read().src[i as usize]; (p.node, p.block) }).collect();
        learn(&s, program, more, true, last + day, taste).unwrap();
        assert!(largest(needed()) > taste.pack, "запуск упаковок дома не трогает");
        last += 2 * day;
        assert!(tick(&s, last, Taste { price, ..taste }).unwrap() > 0);
        assert!(largest(needed()) <= if home == BRISK { 2 * taste.pack } else { taste.pack } && house(&s, 0).2 == [home], "нужное осталось в глубине: {:?}", house(&s, 0));
    }
    assert_eq!(all(&s).unwrap(), was);
    drop(s);
    let s = still(&store);
    assert!(all(&s).unwrap() == was && tick(&s, last, taste).unwrap() == 0, "после открытия заново");
    drop(s);
    // где место не вернуть, среда остаётся как была: шум не ужать, а на прежнюю версию опирается нынешняя, которая нужна вся
    for name in ["noise", "version"] {
        let (src, store) = (dir.join(format!("src-{name}")), dir.join(format!("store-{name}")));
        fs::create_dir_all(&src).unwrap();
        if name == "noise" { fs::write(src.join("a"), (0..3 << 20).map(|_| d.roll(256) as u8).collect::<Vec<u8>>()).unwrap() } else {
            let mut x = fs::read(env!("CARGO_BIN_EXE_uia")).unwrap();
            fs::write(src.join("a"), &x).unwrap();
            for k in (50_000..x.len()).step_by(5000) { x[k] ^= 1 + d.roll(255) as u8 }
            fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("b")).unwrap();
            fs::write(src.join("b"), &x).unwrap();
        }
        let was: HashMap<PathBuf, Vec<u8>> = fs::read_dir(&src).unwrap().map(|e| e.unwrap()).map(|e| (PathBuf::from(e.file_name()), fs::read(e.path()).unwrap())).collect();
        let s = still(&store);
        s.add(&src).unwrap();
        settle(&s, now, taste).unwrap();
        foresee(&s).unwrap();
        if name == "version" {
            let g = s.read().groups[0].clone();
            let Kind::File { pages, .. } = s.read().nodes[g.node as usize].kind.clone() else { panic!() };
            assert!(s.read().env.cells.info.iter().flatten().filter(|p| !p.spec.base.is_empty()).count() * 3 > pages.len() / taste.pack, "нынешняя версия не опирается на прежнюю");
            s.note(Note::Group(0, Group { touched: (0..pages.len() as u32).map(|b| (g.node, b)).collect(), ..g })).unwrap();
        }
        let place = s.place().unwrap();
        for days in [100, 4000] { tick(&s, now + days * day, taste).unwrap(); assert!(s.place().unwrap() <= place + 16384, "{name}, сутки {days}: {} было {place}", s.place().unwrap()) }
        assert_eq!(all(&s).unwrap(), was);
    }
    fs::remove_dir_all(dir).unwrap();
}
