//! Сколько работы прячется в порядке страниц: счёт по журналам готовых хранилищ, сами данные не распаковываются.
//!   scan read ХРАНИЛИЩЕ…           сколько распакует чтение всего дерева подряд
//!   scan move ПРЕЖНЕЕ НОВОЕ        сколько распакует сверка переезда: по прежним упаковкам и волнами
//! Хранилища открываются по-настоящему, поэтому показывать надо копии.
use std::collections::{BTreeMap, HashMap, HashSet};
use uia::store::{Kind, PAGE, Shared, Store};

/// Стол, как у среды: первой уходит самая давняя упаковка, образцы поднимаются вместе с опирающейся на них. Упаковка — это
/// номер хранилища и её номер в нём.
struct Desk<'a> { room: usize, stores: &'a [&'a Store], at: HashMap<(usize, u32), usize>, have: usize, tick: usize, lifts: usize, pages: usize, packed: u64 }

impl Desk<'_> {
    fn new<'a>(room: usize, stores: &'a [&'a Store]) -> Desk<'a> { Desk { room: room / PAGE, stores, at: HashMap::new(), have: 0, tick: 0, lifts: 0, pages: 0, packed: 0 } }
    fn size(&self, p: (usize, u32)) -> usize { self.stores[p.0].env.cells.info[p.1 as usize].as_ref().unwrap().spec.pages as usize }
    fn ask(&mut self, p: (usize, u32)) {
        self.tick += 1;
        if let Some(t) = self.at.get_mut(&p) { *t = self.tick; return }
        let spec = &self.stores[p.0].env.cells.info[p.1 as usize].as_ref().unwrap().spec;
        for &b in &spec.base { self.ask((p.0, b)) }
        (self.lifts, self.pages, self.packed, self.have) = (self.lifts + 1, self.pages + spec.pages as usize, self.packed + spec.len as u64, self.have + spec.pages as usize);
        self.at.insert(p, self.tick);
        while self.at.len() > 1 && self.have > self.room {
            let old = *self.at.iter().min_by_key(|x| x.1).unwrap().0;
            self.at.remove(&old);
            self.have -= self.size(old);
        }
    }
    fn told(&self) -> String { format!("подъёмов {}, распаковано МБ {}, сжатого прочитано МБ {}", self.lifts, self.pages * PAGE / 1_000_000, self.packed / 1_000_000) }
}

const ROOM: usize = 256 << 20;

fn read(dir: &str) {
    let s = Shared::open(dir.as_ref()).unwrap();
    let s = s.read();
    let mut files: Vec<_> = (0..s.nodes.len() as u32).filter_map(|n| match &s.nodes[n as usize].kind { Kind::File { pages, .. } => Some((s.path(n), pages)), _ => None }).collect();
    files.sort();
    let stores = [&*s];
    let mut desk = Desk::new(ROOM, &stores);
    let mut total = 0;
    for &i in files.iter().flat_map(|f| f.1) { total += 1; if let Some(l) = s.home[i as usize] { desk.ask((0, l.pack)) } }
    println!("{dir}: файлов {}, МБ {}; чтение подряд: {}", files.len(), total * PAGE / 1_000_000, desk.told());
}

fn moved(was: &str, now: &str) {
    let (was, now) = (Shared::open(was.as_ref()).unwrap(), Shared::open(now.as_ref()).unwrap());
    let (was, now) = (was.read(), now.read());
    // кто переехал: прежняя упаковка и место в ней, новая упаковка и место в ней
    let mut asks: Vec<(u32, u32, u32, u32)> = (0..now.src.len()).filter_map(|i| { let (o, n) = (was.home[i]?, now.home[i]?); (o != n).then_some((o.pack, o.at, n.pack, n.at)) }).collect();
    let pairs: HashSet<(u32, u32)> = asks.iter().map(|x| (x.0, x.2)).collect();
    let mut per: BTreeMap<u32, usize> = BTreeMap::new();
    for p in &pairs { *per.entry(p.0).or_default() += 1 }
    let mut spread: Vec<usize> = per.values().copied().collect();
    spread.sort();
    let mut new: Vec<u32> = asks.iter().map(|x| x.2).collect();
    new.sort();
    new.dedup();
    println!("переехало страниц {}, прежних упаковок {}, новых {}; новых на одну прежнюю: середина {}, больше всего {}", asks.len(), per.len(), new.len(), spread[spread.len() / 2], spread.last().unwrap());
    let stores = [&*was, &*now];
    let run = |asks: &[(u32, u32, u32, u32)]| { let mut desk = Desk::new(ROOM, &stores); for x in asks.chunk_by(|a, b| (a.0, a.2) == (b.0, b.2)) { desk.ask((1, x[0].2)); desk.ask((0, x[0].0)) } desk.told() };
    asks.sort();
    println!("сверка по прежним упаковкам: {}", run(&asks));
    let (half, mut load) = (ROOM / 2 + 1, 0);
    let wave: HashMap<u32, usize> = new.into_iter().map(|p| { let n = load / half; load += now.env.cells.info[p as usize].as_ref().unwrap().weight(); (p, n) }).collect();
    asks.sort_by_key(|x| (wave[&x.2], *x));
    println!("сверка волнами, их {}: {}", wave.values().max().unwrap() + 1, run(&asks));
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a.iter().map(String::as_str).collect::<Vec<_>>()[..] {
        ["read", ref dirs @ ..] if !dirs.is_empty() => dirs.iter().for_each(|d| read(d)),
        ["move", was, now] => moved(was, now),
        _ => { eprintln!("scan read ХРАНИЛИЩЕ… | scan move ПРЕЖНЕЕ НОВОЕ"); std::process::exit(2) }
    }
}
