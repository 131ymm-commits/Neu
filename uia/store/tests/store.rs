//! Сохранность на настоящем хранилище: ум просит что попало, в том числе вредное, работу обрывают где попало, а каждый
//! файл читается прежним.
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use uia::codec::{Codec, Effort, LZMA_TEXT};
use uia::forms::AS_IS;
use uia::mind::{Taste, cool, foresee, learn, settle, tick};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};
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
    settle(&shared, 0, taste).unwrap();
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
        let (packs, moved) = s.lay(&[what.to_vec()], 0, |s, _, _| {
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

/// Жизнь программы: догадка по строению, запуск, сбор дома в покое, забвение, снова запуск. Копировщик её не греет.
#[test]
fn warm_cold_warm() {
    let dir = fresh("life");
    let (src, store) = (dir.join("src"), dir.join("store"));
    fs::create_dir_all(&src).unwrap();
    fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("program")).unwrap();
    let was = HashMap::from([(PathBuf::from("program"), fs::read(src.join("program")).unwrap())]);
    let taste = Taste { pack: 32, ..Default::default() };
    let s = Shared::open(&store).unwrap();
    s.add(&src).unwrap();
    settle(&s, 1_800_000_000, taste).unwrap();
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
    // тронули ещё десяток страниц в разных местах: выучены и они
    let more: Vec<_> = (0..640).step_by(64).map(|b| (node, b + 1)).filter(|t| !guess.contains(t)).collect();
    learn(&s, node, more.clone(), true, now + 60, taste).unwrap();
    assert!(more.len() > 5 && step() != 0 && s.read().groups[0].touched.len() == guess.len() + more.len());
    // в первый же покой собран дом: раньше ради нужного поднималось и лишнее, теперь ровно нужное; копии ещё наготове
    let house = || {
        let s = s.read();
        let need = s.pages_of(&s.groups[0].touched);
        let mut packs: Vec<u32> = need.iter().map(|&i| s.home[i as usize].unwrap().pack).collect();
        packs.sort();
        packs.dedup();
        (need.len(), packs.iter().map(|&p| s.env.cells.info[p as usize].as_ref().unwrap().spec.pages as usize).sum::<usize>())
    };
    let (need, lifted) = house();
    assert!(lifted > 4 * taste.pack, "проверка ничего не проверит: {lifted} из-за {need}");
    let calm = Taste { price: 1, ..taste };  // копии окупаются недели, а не дни: не всё ли равно, насколько быстра машина
    assert!(tick(&s, now + 86_400, calm).unwrap() == 1 && step() != 0 && house() == (need, need), "дом не собран: {:?}", house());
    assert_eq!(tick(&s, now + 86_400, calm).unwrap(), 0);
    // забыли надолго: быстрых копий нет, а дом как был
    let later = now + 4000 * 86_400;
    assert!(tick(&s, later, taste).unwrap() > 0 && step() == 0);
    assert_eq!(house(), (need, need));
    assert!(s.place().unwrap() < cold + cold / 8, "переезд занял {} сверх {cold}", s.place().unwrap() - cold);
    // запустили снова, ничего нового не тронув: опять наготове, не дожидаясь обхода
    learn(&s, node, vec![], true, later, taste).unwrap();
    let quick = step();
    assert!(quick != 0);
    assert_eq!(all(&s).unwrap(), was);
    drop(s);
    let s = Shared::open(&store).unwrap();
    assert!(s.read().groups[0].step == quick && all(&s).unwrap() == was, "после открытия заново");
    // покоя нет, но копии, которые не окупаются, уходят и без него
    assert!(cool(&s, later + 1, taste).unwrap() == 0 && s.read().groups[0].step == quick);
    assert!(cool(&s, later + 4000 * 86_400, taste).unwrap() == 1 && s.read().groups[0].step == 0);
    assert_eq!(all(&s).unwrap(), was);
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
    // программа и два сборника одних и тех же абзацев: в малой упаковке почти все абзацы разные, в большой — почти все знакомые
    let mut d = Dice(55);
    let words: Vec<Vec<u8>> = (0..400).map(|_| (0..1000).map(|_| d.roll(256) as u8).collect()).collect();
    fs::copy(env!("CARGO_BIN_EXE_uia"), src.join("program")).unwrap();
    for name in ["read", "unread"] { fs::write(src.join(name), (0..3000).flat_map(|_| words[d.roll(400) as usize].clone()).collect::<Vec<u8>>()).unwrap() }
    let was: HashMap<PathBuf, Vec<u8>> = ["program", "read", "unread"].iter().map(|n| (PathBuf::from(n), fs::read(src.join(n)).unwrap())).collect();
    let (taste, now, day) = (Taste { pack: 32, ..Default::default() }, 1_800_000_000, 86_400);
    let s = Shared::open(&store).unwrap();
    s.add(&src).unwrap();
    settle(&s, now, Taste { rest: 4, ..taste }).unwrap();
    foresee(&s).unwrap();
    let node = |name: &str| s.read().nodes.iter().position(|n| n.name == name).unwrap() as u32;
    let (program, read) = (node("program"), node("read"));
    let (guess, cold) = (s.read().groups[0].touched.clone(), s.place().unwrap());
    learn(&s, program, guess, true, now, taste).unwrap();
    // самая большая упаковка, в которой живёт хоть одна из этих страниц
    let largest = |pages: Vec<u32>| { let s = s.read(); pages.into_iter().map(|i| s.env.cells.info[s.home[i as usize].unwrap().pack as usize].as_ref().unwrap().spec.pages as usize).max().unwrap() };
    let file = |n: u32| { let Kind::File { pages, .. } = &s.read().nodes[n as usize].kind else { panic!() }; pages.clone() };
    let needed = || { let s = s.read(); s.pages_of(&s.groups[0].touched) };
    // первый взгляд — уже на другой день, а окупится переезд, при месте вчетверо дешевле обычного, суток через двенадцать:
    // запас на машину побыстрее
    tick(&s, now + 2 * day, Taste { price: 1, ..taste }).unwrap();
    assert!(largest((0..s.read().src.len() as u32).collect()) <= taste.pack, "рано");
    // один сборник прочли недавно: переезжает только другой
    learn(&s, read, (0..file(read).len() as u32).map(|b| (read, b)).collect(), false, now + 3999 * day, taste).unwrap();
    assert!(tick(&s, now + 4000 * day, taste).unwrap() > 0);
    assert!(largest(file(node("unread"))) > 8 * taste.pack && largest(needed()) <= taste.pack);
    assert!(largest(file(read)) <= taste.pack, "прочитанное недавно уже в глубине");
    let half = s.place().unwrap();
    assert!(half < cold - cold / 16, "глубина не окупилась: {half} против {cold}");
    assert_eq!(all(&s).unwrap(), was);
    let lifts = s.desk().lifts.load(Ordering::Relaxed);
    assert_eq!(tick(&s, now + 4000 * day, taste).unwrap(), 0, "второй обход опять что-то делает");
    assert_eq!(s.desk().lifts.load(Ordering::Relaxed), lifts, "второй обход опять пробует глубину");
    // прошло ещё столько же: переехал и он
    assert!(tick(&s, now + 8000 * day, taste).unwrap() > 0);
    assert!(largest(file(read)) > 8 * taste.pack && largest(needed()) <= taste.pack && s.place().unwrap() < half);
    // программа попросила то, чего раньше не просила
    let more = { let deep: Vec<u32> = file(program).into_iter().filter(|&i| largest(vec![i]) > taste.pack).collect(); s.read().src[*deep.first().expect("в глубине нет ни одной страницы программы") as usize] };
    learn(&s, program, vec![(more.node, more.block)], true, now + 8001 * day, taste).unwrap();
    tick(&s, now + 8002 * day, taste).unwrap();
    assert!(largest(needed()) <= taste.pack, "нужное осталось в глубине");
    assert_eq!(all(&s).unwrap(), was);
    drop(s);
    let s = Shared::open(&store).unwrap();
    assert!(all(&s).unwrap() == was && tick(&s, now + 8002 * day, taste).unwrap() == 0, "после открытия заново");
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
        let s = Shared::open(&store).unwrap();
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
