//! Хранилище на диске: контейнер упаковок, в который только дописывают, и журнал просьб «записать», «читать отсюда»,
//! «освободить». Оборвись работа где угодно, журнал прочтётся до последней целой записи, а это среда после скольких-то
//! первых просьб (`crash_sound`). Просит ум, решает сверка здесь.
use crate::codec::Codec;
use crate::core::{Cells, Entry, Env};
use crate::forms::{Form, Run, Undo};
use std::collections::HashMap;
use std::ffi::OsString;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::os::fd::AsRawFd;
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::os::unix::fs::{FileExt, MetadataExt};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, OnceLock, RwLock, Weak};
use std::time::Instant;

pub const PAGE: usize = 4096;
/// Что за упаковка. Дом — плотный или быстрый; дом у страницы один. Копия лежит сверх дома, пока его не построят заново.
pub const HOME: u8 = 0;
pub const COPY: u8 = 1;
pub const BRISK: u8 = 2;

fn fault(why: &str) -> io::Error { io::Error::other(why.to_string()) }

/// Место: упаковка и номер страницы в ней.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub struct Loc { pub pack: u32, pub at: u32 }

/// Страница как есть: узел дерева и номер страницы в исходном файле.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub struct Src { pub node: u32, pub block: u32 }

#[derive(Clone, Debug, PartialEq)]
pub struct Spec {
    pub off: u64,
    pub len: u32,
    pub pages: u32,
    pub step: u8,
    pub form: Form,
    pub codec: Codec,
    pub runs: Vec<Run>,
    pub sum: u64,
    /// Упаковки-образцы: без них эту не прочесть, поэтому, пока она жива, живы и они. Своих образцов у них нет.
    pub base: Vec<u32>,
}

/// Упаковка на диске. Освобождённая возвращает место, когда её дочитает последний читатель.
pub struct Pack { pub id: u32, pub spec: Spec, pub base: Vec<Arc<Pack>>, file: Arc<File>, freed: AtomicBool }

impl Drop for Pack {
    fn drop(&mut self) {
        if *self.freed.get_mut() { punch(&self.file, &self.spec) }
    }
}

fn punch(file: &File, s: &Spec) {
    let how = libc::FALLOC_FL_PUNCH_HOLE | libc::FALLOC_FL_KEEP_SIZE;
    // не вышло — место пропадёт до следующего открытия, данные от этого не страдают
    if s.len > 0 { unsafe { libc::fallocate(file.as_raw_fd(), how, s.off as i64, s.len as i64); } }
}

impl Pack {
    /// Сколько займёт на столе вместе с образцами.
    pub fn weight(&self) -> usize { self.base.iter().map(|b| &**b).chain([self]).map(|p| p.spec.pages as usize * PAGE).sum() }

    /// Попросить систему забыть прочитанное: и упаковку, и её образцы.
    fn cool(&self) {
        for p in self.base.iter().map(|b| &**b).chain([self]) { unsafe { libc::posix_fadvise(p.file.as_raw_fd(), p.spec.off as i64, p.spec.len as i64, libc::POSIX_FADV_DONTNEED); } }
    }

    /// Прочитать сжатое с диска, мимо кеша: сколько наносекунд пришлось ждать, не считая очереди к процессору.
    fn reach(&self) -> u64 {
        self.cool();
        let (began, idle) = (Instant::now(), queued());
        for p in self.base.iter().map(|b| &**b).chain([self]) { let _ = p.file.read_exact_at(&mut vec![0; p.spec.len as usize], p.spec.off); }
        (began.elapsed().as_nanos() as u64).saturating_sub(queued() - idle)
    }

    /// Поднять с диска, отдавая готовое кусками по `PART`. Испорченное ловит контрольная сумма сжатого — до распаковки,
    /// поэтому отдать начало, не дожидаясь конца, ничем не грозит. Не вышло — `None`.
    fn unfold(&self, desk: &Desk, mut give: impl FnMut(&[u8])) -> Option<()> {
        let s = &self.spec;
        let base = sample(&self.base, s.form, desk)?;
        let mut y = vec![0; s.len as usize];
        self.file.read_exact_at(&mut y, s.off).ok()?;
        // сжатое второй раз не понадобится: поднятое живёт в памяти уже разжатым
        unsafe { libc::posix_fadvise(self.file.as_raw_fd(), s.off as i64, s.len as i64, libc::POSIX_FADV_DONTNEED); }
        if sum(&y) != s.sum { return None }
        let len = s.pages as usize * PAGE;
        let mut from = s.codec.open(&y, len, &base)?;
        let (mut x, mut undo) = (vec![0; len], Undo::new(s.form, &s.runs));
        let (mut have, mut given) = (0, 0);
        while given < len {
            let end = (have + PART).min(len);
            from.read_exact(&mut x[have..end]).ok()?;
            have = end;
            let done = undo.go(&mut x, have);
            while given < done && (given + PART <= done || done == len) {
                let end = (given + PART).min(len);
                give(&x[given..end]);
                given = end;
            }
        }
        Some(())
    }
}

/// Образец в том же виде, что и сама упаковка.
pub fn sample(base: &[Arc<Pack>], form: Form, desk: &Desk) -> Option<Vec<u8>> {
    let mut out = Vec::new();
    for b in base {
        let mut x = desk.whole(b)?;
        form.apply(&mut x, &b.spec.runs);
        out.append(&mut x);
    }
    Some(out)
}

/// Сколько наносекунд этот поток простоял в очереди к процессору. Не говорит система — ноль.
fn queued() -> u64 { fs::read_to_string("/proc/thread-self/schedstat").ok().and_then(|x| x.split(' ').nth(1)?.parse().ok()).unwrap_or(0) }

/// Сколько наносекунд процессора истратил этот поток. По часам цену распаковки мерить нельзя: на занятой машине всё, что
/// сжато сильно, показалось бы дорогим, и среда выбирала бы сжатие похуже.
pub fn work() -> u64 {
    let mut t = libc::timespec { tv_sec: 0, tv_nsec: 0 };
    unsafe { libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, &mut t); }
    t.tv_sec as u64 * 1_000_000_000 + t.tv_nsec as u64
}

pub fn sum(x: &[u8]) -> u64 { u64::from_le_bytes(blake3::hash(x).as_bytes()[..8].try_into().unwrap()) }

#[derive(Clone)]
pub struct Page { data: Arc<Vec<u8>>, at: usize }
impl Page { pub fn bytes(&self) -> &[u8] { &self.data[self.at..self.at + PAGE] } }
impl PartialEq for Page { fn eq(&self, other: &Page) -> bool { self.bytes() == other.bytes() } }

/// Какими кусками поднимаемая упаковка становится видна.
const PART: usize = 8 * PAGE;

/// Поднимаемая упаковка: каждый кусок виден, как только распакован. Взялся кто-то один, остальные ждут своих кусков.
pub struct Lifted { parts: Vec<OnceLock<Option<Arc<Vec<u8>>>>>, taken: AtomicBool }

/// Отдаёт куски по порядку. Бросивший дело на полпути оставшихся ждать не заставит.
struct Giver<'a>(std::slice::Iter<'a, OnceLock<Option<Arc<Vec<u8>>>>>);
impl Giver<'_> {
    fn give(&mut self, x: Option<&[u8]>) -> bool { self.0.next().map(|p| p.set(x.map(|x| Arc::new(x.to_vec())))).is_some() }
}
impl Drop for Giver<'_> { fn drop(&mut self) { while self.give(None) {} } }

/// Сколько памяти стол занимает самое большее, байт. Полный он только во время запуска. У замера подъёма стол свой, и лежат
/// на нём одни образцы.
const ROOM: usize = 256 << 20;

/// Поднятые упаковки: лежат наготове, пока хватает `room`; первой уходит самая давняя. `lifted` — сколько страниц распаковано
/// за всё время.
pub struct Desk { ready: Mutex<(HashMap<u32, (Arc<Lifted>, usize, u64)>, u64)>, pub room: AtomicUsize, pub lifted: AtomicUsize }

impl Desk {
    fn new(room: usize) -> Desk { Desk { ready: Default::default(), room: AtomicUsize::new(room), lifted: AtomicUsize::new(0) } }

    /// Такой же пустой. На нём меряют подъём: с общего стола в это время могут читать, сметать с него нельзя.
    fn spare(&self) -> Desk { Desk::new(self.room.load(Ordering::Relaxed)) }

    fn slot(&self, p: &Pack) -> Arc<Lifted> {
        let mut g = self.ready.lock().unwrap();
        g.1 += 1;
        let (now, size) = (g.1, p.spec.pages as usize * PAGE);
        let e = g.0.entry(p.id).or_insert_with(|| (Arc::new(Lifted { parts: (0..size.div_ceil(PART)).map(|_| OnceLock::new()).collect(), taken: AtomicBool::new(false) }), size, 0));
        e.2 = now;
        let slot = e.0.clone();
        while g.0.len() > 1 && g.0.values().map(|v| v.1).sum::<usize>() > self.room.load(Ordering::Relaxed) {
            let old = *g.0.iter().min_by_key(|(_, v)| v.2).unwrap().0;
            g.0.remove(&old);
        }
        slot
    }

    /// Поднять в этом потоке, если никто ещё не взялся.
    fn work(&self, p: &Pack, l: &Lifted) {
        if l.taken.swap(true, Ordering::SeqCst) { return }
        self.lifted.fetch_add(p.spec.pages as usize, Ordering::Relaxed);
        let mut giver = Giver(l.parts.iter());
        p.unfold(self, |x| { giver.give(Some(x)); });
    }

    pub fn lift(&self, p: &Pack) -> Arc<Lifted> {
        let l = self.slot(p);
        self.work(p, &l);
        l
    }

    pub fn whole(&self, p: &Pack) -> Option<Vec<u8>> {
        let mut out = Vec::with_capacity(p.spec.pages as usize * PAGE);
        for part in &self.lift(p).parts { out.extend_from_slice(part.wait().as_ref()?) }
        Some(out)
    }

    /// Страница, как только до неё дошла распаковка; остальное дораспакует отдельный поток.
    pub fn page(self: &Arc<Self>, p: &Arc<Pack>, at: u32) -> Option<Page> {
        let l = self.slot(p);
        if !l.taken.load(Ordering::SeqCst) {
            // поднимать надо именно этот слепок: со стола его могут убрать раньше, чем поток начнёт
            let (me, p, l) = (self.clone(), p.clone(), l.clone());
            std::thread::spawn(move || me.work(&p, &l));
        }
        let at = at as usize * PAGE;
        Some(Page { data: l.parts.get(at / PART)?.wait().clone()?, at: at % PART })
    }

    pub fn clear(&self) {
        self.ready.lock().unwrap().0.clear();
        unsafe { libc::malloc_trim(0); }  // отдать память системе, а не держать про запас
    }
    fn drop_one(&self, id: u32) { self.ready.lock().unwrap().0.remove(&id); }
}

/// Где взять страницу. Пока это держат в руках, место не исчезнет, поэтому читать можно без замка.
#[derive(Clone)]
pub enum Place { In(Arc<Pack>, u32), File(PathBuf, u32) }

pub struct Packs { pub info: Vec<Option<Arc<Pack>>>, pub desk: Arc<Desk>, paths: Vec<PathBuf> }

pub fn fetch(desk: &Arc<Desk>, place: &Place) -> Option<Page> {
    match place {
        Place::In(p, at) => desk.page(p, *at),
        Place::File(path, block) => {
            let (mut data, mut n) = (vec![0; PAGE], 0);
            let f = File::open(path).ok()?;
            while n < PAGE {
                let got = f.read_at(&mut data[n..], *block as u64 * PAGE as u64 + n as u64).ok()?;
                if got == 0 { break }
                n += got;
            }
            Some(Page { data: Arc::new(data), at: 0 })
        }
    }
}

impl Packs {
    fn place(&self, e: Entry<Loc, Src>) -> Option<Place> {
        Some(match e {
            Entry::At(l) => Place::In(self.info.get(l.pack as usize)?.clone()?, l.at),
            Entry::Plain(s) => Place::File(self.paths.get(s.node as usize)?.clone(), s.block),
        })
    }
}

impl Cells for Packs {
    type Loc = Loc;
    type Plain = Src;
    type Page = Page;
    fn cell(&self, l: Loc) -> Option<Page> { fetch(&self.desk, &self.place(Entry::At(l))?) }
    fn plain(&self, s: Src) -> Option<Page> { fetch(&self.desk, &self.place(Entry::Plain(s))?) }
}

#[derive(Clone, Debug, PartialEq)]
pub enum Kind { Dir, File { size: u64, pages: Vec<u32> }, Link(OsString) }

#[derive(Clone, Debug, PartialEq)]
pub struct Node { pub parent: u32, pub name: OsString, pub mode: u32, pub mtime: i64, pub kind: Kind }

/// То, что понадобилось вместе: какие страницы и в каком порядке трогал запуск, когда он был в последний раз, что стоит
/// каждая ступень (место в байтах и подъём в микросекундах, оба измерены, на тысячу страниц), на скольких страницах мерян
/// собранный плотный дом (ноль — ещё не собран), на какой ступени лежит сейчас и в каких упаковках.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Group { pub node: u32, pub touched: Vec<(u32, u32)>, pub last: u64, pub place: Vec<u64>, pub lift: Vec<u64>, pub count: u64, pub step: u8, pub packs: Vec<u32> }

pub struct Store {
    pub env: Env<Packs>,
    pub nodes: Vec<Node>,
    /// Первое появление страницы: из какого файла и какая по счёту.
    pub src: Vec<Src>,
    pub home: Vec<Option<Loc>>,
    /// Проверенные копии сверх дома.
    copies: HashMap<u32, Vec<Loc>>,
    pub groups: Vec<Group>,
    /// Упаковки дома, к которым не подходят: с какого дня и когда подумать о них снова.
    pub quiet: HashMap<u32, (u64, u64)>,
    /// Освобождённые упаковки: пока их дочитывают, место за ними.
    going: Vec<Weak<Pack>>,
    end: u64,
    file: Arc<File>,
}

struct Log { file: File, good: u64 }

/// Хранилище, которым пользуются несколько потоков. Пишет один — тот, кто держит журнал; читатели его не ждут.
pub struct Shared {
    store: RwLock<Store>,
    log: Mutex<Log>,
    dir: PathBuf,
    pub rig: Rig,
}

/// Подставной диск. Проверкам нужно, чтобы диск замирал и кончался там, где им надо; в работе здесь пусто.
#[derive(Default)]
pub struct Rig {
    /// Столько миллисекунд займут очередные чтения при замере вместо настоящих. Берутся с конца.
    pub reads: Mutex<Vec<u64>>,
    /// Чтение ничего не стоит: цену подъёма решает один процессор.
    pub still: AtomicBool,
    /// Сколько байт диск называет свободными и сколько примет на деле.
    pub free: Mutex<Option<(u64, u64)>>,
}

impl Rig {
    fn read(&self) -> Option<u64> { self.reads.lock().unwrap().pop().or(self.still.load(Ordering::Relaxed).then_some(0)).map(|ms| ms * 1_000_000) }
}

// ---------- журнал: числа по семь бит, каждая перемена — одна запись с контрольной суммой

fn put(o: &mut Vec<u8>, mut v: u64) {
    while v >= 128 { o.push(v as u8 | 128); v >>= 7 }
    o.push(v as u8);
}
fn put_bytes(o: &mut Vec<u8>, b: &[u8]) { put(o, b.len() as u64); o.extend_from_slice(b) }
/// Номера, идущие подряд, — отрезками.
fn put_list(o: &mut Vec<u8>, l: &[u32]) {
    let runs: Vec<&[u32]> = l.chunk_by(|a, b| a.wrapping_add(1) == *b).collect();
    put(o, runs.len() as u64);
    for r in runs { put(o, r[0] as u64); put(o, r.len() as u64) }
}

struct In<'a>(&'a [u8]);
impl<'a> In<'a> {
    fn get(&mut self) -> Option<u64> {
        let (mut v, mut s) = (0u64, 0);
        loop {
            let (&b, rest) = self.0.split_first()?;
            self.0 = rest;
            v |= ((b & 127) as u64).checked_shl(s)?;
            if b < 128 { return Some(v) }
            s += 7;
        }
    }
    fn small<T: TryFrom<u64>>(&mut self) -> Option<T> { T::try_from(self.get()?).ok() }
    fn bytes(&mut self) -> Option<&'a [u8]> {
        let n: usize = self.small()?;
        let (a, rest) = self.0.split_at_checked(n)?;
        self.0 = rest;
        Some(a)
    }
    fn list(&mut self) -> Option<Vec<u32>> {
        let mut out = Vec::new();
        for _ in 0..self.get()? { let (a, n): (u32, u32) = (self.small()?, self.small()?); out.extend(a..a.checked_add(n)?) }
        Some(out)
    }
}

#[derive(Clone, Debug, PartialEq)]
pub enum Note {
    Files { root: PathBuf, nodes: Vec<Node> },
    Pack(Spec),
    Move { pack: u32, at: u32, pages: Vec<u32> },
    Free(u32),
    Group(u32, Group),
    Used(u32, u64),
    Quiet { since: u64, until: u64, packs: Vec<u32> },
}

impl Note {
    fn write(&self, o: &mut Vec<u8>) {
        match self {
            Note::Files { root, nodes } => {
                put(o, 0);
                put_bytes(o, root.as_os_str().as_bytes());
                put(o, nodes.len() as u64);
                for n in nodes {
                    put(o, n.parent as u64); put_bytes(o, n.name.as_bytes()); put(o, n.mode as u64); put(o, n.mtime as u64);
                    match &n.kind {
                        Kind::Dir => put(o, 0),
                        Kind::File { size, pages } => { put(o, 1); put(o, *size); put_list(o, pages) }
                        Kind::Link(to) => { put(o, 2); put_bytes(o, to.as_bytes()) }
                    }
                }
            }
            Note::Pack(p) => {
                let (c, lc, lp, pb) = match p.codec { Codec::Raw => (0, 0, 0, 0), Codec::Zstd => (1, 0, 0, 0), Codec::Lzma { lc, lp, pb } => (2, lc, lp, pb), Codec::Ppm => (3, 0, 0, 0) };
                let f = p.form;
                for v in [1, p.off, p.len as u64, p.pages as u64, p.step as u64, p.sum, f.calls as u64, f.w as u64, f.a as u64, f.b as u64, f.planes as u64, c, lc as u64, lp as u64, pb as u64, p.runs.len() as u64] { put(o, v) }
                for r in &p.runs { put(o, r.len as u64); put(o, r.base) }
                put_list(o, &p.base);
            }
            Note::Move { pack, at, pages } => { put(o, 2); put(o, *pack as u64); put(o, *at as u64); put_list(o, pages) }
            Note::Free(p) => { put(o, 3); put(o, *p as u64) }
            Note::Group(i, g) => {
                for v in [4, *i as u64, g.node as u64, g.last, g.step as u64, g.count, g.place.len() as u64] { put(o, v) }
                for v in g.place.iter().chain(&g.lift) { put(o, *v) }
                put_list(o, &g.packs);
                let runs: Vec<_> = g.touched.chunk_by(|a, b| a.0 == b.0 && a.1.wrapping_add(1) == b.1).collect();
                put(o, runs.len() as u64);
                for r in runs { put(o, r[0].0 as u64); put(o, r[0].1 as u64); put(o, r.len() as u64) }
            }
            Note::Used(i, t) => { put(o, 5); put(o, *i as u64); put(o, *t) }
            Note::Quiet { since, until, packs } => { put(o, 6); put(o, *since); put(o, *until); put_list(o, packs) }
        }
    }

    fn read(i: &mut In) -> Option<Note> {
        Some(match i.get()? {
            0 => {
                let root = PathBuf::from(OsString::from_vec(i.bytes()?.to_vec()));
                let mut nodes = Vec::new();
                for _ in 0..i.get()? {
                    let (parent, name) = (i.small()?, OsString::from_vec(i.bytes()?.to_vec()));
                    let (mode, mtime) = (i.small()?, i.get()? as i64);
                    let kind = match i.get()? {
                        0 => Kind::Dir,
                        1 => Kind::File { size: i.get()?, pages: i.list()? },
                        2 => Kind::Link(OsString::from_vec(i.bytes()?.to_vec())),
                        _ => return None,
                    };
                    nodes.push(Node { parent, name, mode, mtime, kind });
                }
                Note::Files { root, nodes }
            }
            1 => {
                let (off, len, pages, step, sum) = (i.get()?, i.small()?, i.small()?, i.small()?, i.get()?);
                let form = Form { calls: i.get()? == 1, w: i.small()?, a: i.small()?, b: i.small()?, planes: i.small()? };
                let (c, lc, lp, pb) = (i.get()?, i.small()?, i.small()?, i.small()?);
                let codec = match c { 0 => Codec::Raw, 1 => Codec::Zstd, 2 => Codec::Lzma { lc, lp, pb }, 3 => Codec::Ppm, _ => return None };
                let mut runs = Vec::new();
                for _ in 0..i.get()? { runs.push(Run { len: i.small()?, base: i.get()? }) }
                Note::Pack(Spec { off, len, pages, step, form, codec, runs, sum, base: i.list()? })
            }
            2 => Note::Move { pack: i.small()?, at: i.small()?, pages: i.list()? },
            3 => Note::Free(i.small()?),
            4 => {
                let id = i.small()?;
                let (node, last, step, count, n) = (i.small()?, i.get()?, i.small()?, i.get()?, i.get()?);
                let mut row = || -> Option<Vec<u64>> { (0..n).map(|_| i.get()).collect() };
                let (place, lift) = (row()?, row()?);
                let packs = i.list()?;
                let mut touched = Vec::new();
                for _ in 0..i.get()? {
                    let (node, from, len): (u32, u32, u32) = (i.small()?, i.small()?, i.small()?);
                    touched.extend((from..from.checked_add(len)?).map(|b| (node, b)));
                }
                Note::Group(id, Group { node, touched, last, place, lift, count, step, packs })
            }
            5 => Note::Used(i.small()?, i.get()?),
            6 => Note::Quiet { since: i.get()?, until: i.get()?, packs: i.list()? },
            _ => return None,
        })
    }
}

pub fn encode(notes: &[Note]) -> Vec<u8> {
    let mut o = Vec::new();
    for n in notes { n.write(&mut o) }
    let body = zstd::bulk::compress(&o, 9).unwrap();
    let mut out = (body.len() as u32).to_le_bytes().to_vec();
    out.extend_from_slice(&sum(&body).to_le_bytes());
    out.extend_from_slice(&body);
    out
}

/// Первая запись журнала и её длина; `None` — дальше целых записей нет.
pub fn decode(text: &[u8]) -> Option<(Vec<Note>, usize)> {
    let n = u32::from_le_bytes(text.get(..4)?.try_into().unwrap()) as usize;
    let check = u64::from_le_bytes(text.get(4..12)?.try_into().unwrap());
    let body = text.get(12..12 + n)?;
    if sum(body) != check { return None }
    let plain = zstd::stream::decode_all(body).ok()?;
    let (mut i, mut notes) = (In(&plain), Vec::new());
    while !i.0.is_empty() { notes.push(Note::read(&mut i)?) }
    Some((notes, 12 + n))
}

impl Store {
    /// Исполнить запись в памяти. Сверка сделана раньше, чем запись попала в журнал.
    fn take(&mut self, note: Note) {
        match note {
            Note::Files { root, nodes } => for n in nodes {
                let id = self.nodes.len();
                let path = if n.parent > 0 { self.env.cells.paths[n.parent as usize].join(&n.name) } else { root.join(&n.name) };
                self.env.cells.paths.push(path);
                if let Kind::File { pages, .. } = &n.kind {
                    for (block, &p) in pages.iter().enumerate() {
                        if p as usize == self.src.len() {
                            let src = Src { node: id as u32, block: block as u32 };
                            self.src.push(src);
                            self.home.push(None);
                            self.env.table.push(Entry::Plain(src));
                        }
                    }
                }
                self.nodes.push(n);
            },
            Note::Pack(spec) => {
                self.end = self.end.max(spec.off + spec.len as u64);
                let id = self.env.cells.info.len() as u32;
                let base = spec.base.iter().filter_map(|&b| self.env.cells.info.get(b as usize).cloned().flatten()).collect();
                self.env.cells.info.push(Some(Arc::new(Pack { id, spec, base, file: self.file.clone(), freed: AtomicBool::new(false) })));
            }
            Note::Move { pack, at, pages } => {
                let home = self.env.cells.info[pack as usize].as_ref().is_some_and(|p| p.spec.step != COPY);
                for (k, i) in pages.into_iter().enumerate() {
                    let l = Loc { pack, at: at + k as u32 };
                    // переехал дом, а копия осталась — читать по-прежнему из неё; велено читать из прежнего дома — копию убирают
                    if !home || self.home[i as usize] == Some(l) || !self.copies.contains_key(&i) { self.env.table[i as usize] = Entry::At(l) }
                    if home { self.home[i as usize] = Some(l) } else {
                        let c = self.copies.entry(i).or_default();
                        if !c.contains(&l) { c.push(l) }
                    }
                }
            }
            Note::Free(p) => {
                self.copies.retain(|_, c| { c.retain(|l| l.pack != p); !c.is_empty() });
                for h in &mut self.home { if h.is_some_and(|l| l.pack == p) { *h = None } }
                self.quiet.remove(&p);
                self.env.cells.desk.drop_one(p);
                if let Some(old) = self.env.cells.info[p as usize].take() {
                    old.freed.store(true, Ordering::SeqCst);
                    self.going.push(Arc::downgrade(&old));
                }
            }
            Note::Group(i, g) => if (i as usize) < self.groups.len() { self.groups[i as usize] = g } else { self.groups.push(g) },
            Note::Used(i, t) => self.groups[i as usize].last = t,
            Note::Quiet { since, until, packs } => for p in packs { self.quiet.insert(p, (since, until)); },
        }
    }

    pub fn find(&self, pages: &[u32]) -> Option<Vec<Place>> {
        pages.iter().map(|&i| self.env.cells.place(*self.env.table.get(i as usize)?)).collect()
    }

    pub fn path(&self, node: u32) -> PathBuf {
        let n = &self.nodes[node as usize];
        if node == 0 { PathBuf::new() } else { self.path(n.parent).join(&n.name) }
    }

    pub fn source(&self, node: u32) -> &Path { &self.env.cells.paths[node as usize] }

    /// Отрезки страниц, стоящих в своём файле подряд.
    pub fn runs(&self, pages: &[u32]) -> Vec<Run> {
        let mut out: Vec<Run> = Vec::new();
        let mut next = None;
        for &i in pages {
            let s = self.src[i as usize];
            if next == Some(s) { out.last_mut().unwrap().len += PAGE as u32 } else { out.push(Run { len: PAGE as u32, base: s.block as u64 * PAGE as u64 }) }
            next = Some(Src { block: s.block + 1, ..s });
        }
        out
    }

    /// Страницы группы без повторов, в порядке первого касания.
    pub fn pages_of(&self, touched: &[(u32, u32)]) -> Vec<u32> {
        let mut seen = std::collections::HashSet::new();
        touched.iter().filter_map(|&(n, b)| match &self.nodes.get(n as usize)?.kind { Kind::File { pages, .. } => pages.get(b as usize).copied(), _ => None }).filter(|&p| seen.insert(p)).collect()
    }

    /// Запускают ли этот файл.
    pub fn runs_as_program(&self, node: u32) -> bool { self.nodes[node as usize].mode & 0o111 != 0 }

    /// Служит ли упаковка образцом для живой.
    pub fn leaned_on(&self, p: u32) -> bool { self.env.cells.info.iter().flatten().any(|q| q.spec.base.contains(&p)) }

    fn at(&self, i: u32) -> (u32, u32, u32) {
        match self.env.table[i as usize] { Entry::At(l) => (0, l.pack, l.at), Entry::Plain(s) => (1, s.node, s.block) }
    }

    /// Какие из просьб «читать страницу из места» исполнимы: там лежит то же, что читается сейчас.
    ///
    /// Страницы одной прежней упаковки расходятся по многим новым, и наоборот. Поэтому новые берутся волнами, по полстола, а
    /// внутри волны — по нынешним местам: новая упаковка поднимается один раз, прежняя — раз за волну. Почти: на границе волн
    /// потоки держат сразу две, и кое-что поднимется снова. Без волн на большом наборе каждая прежняя заново поднимала бы все
    /// новые, что не уместились на столе.
    fn allowed(&self, mut asks: Vec<(u32, Loc)>) -> Vec<(u32, Loc)> {
        let mut new: Vec<u32> = asks.iter().map(|a| a.1.pack).collect();
        new.sort();
        new.dedup();
        let (half, mut load) = (self.env.cells.desk.room.load(Ordering::Relaxed) / 2 + 1, 0);
        let wave: HashMap<u32, usize> = new.into_iter().map(|p| {
            let n = load / half;
            load += self.env.cells.info.get(p as usize).and_then(|x| x.as_ref()).map_or(0, |x| x.weight());
            (p, n)
        }).collect();
        let part = |a: &(u32, Loc)| { let (kind, whose, _) = self.at(a.0); (wave[&a.1.pack], kind, whose) };
        asks.sort_by_cached_key(|a| (part(a), self.at(a.0).2, a.1));
        let parts: Vec<_> = asks.chunk_by(|a, b| part(a) == part(b)).collect();
        let mut yes = together(parts.len(), |k| parts[k].iter().copied().filter(|&(i, l)| self.env.same(i as usize, l)).collect::<Vec<_>>()).concat();
        yes.sort_by_key(|a| a.1);
        yes
    }
}

/// Прочитать много страниц: каждая упаковка поднимается один раз, по несколько сразу.
pub fn read_all(desk: &Arc<Desk>, places: &[Place]) -> Option<Vec<u8>> {
    let mut order: Vec<usize> = (0..places.len()).collect();
    let key = |k: usize| match &places[k] { Place::In(p, _) => (p.id as usize, None), Place::File(f, _) => (usize::MAX, Some(f)) };
    order.sort_by_key(|&k| key(k));
    let parts: Vec<&[usize]> = order.chunk_by(|&a, &b| key(a) == key(b)).collect();
    let done = together(parts.len(), |j| parts[j].iter().map(|&k| fetch(desk, &places[k])).collect::<Option<Vec<Page>>>());
    let mut out = vec![0; places.len() * PAGE];
    for (part, got) in parts.iter().zip(done) {
        for (&k, p) in part.iter().zip(got?) { out[k * PAGE..(k + 1) * PAGE].copy_from_slice(p.bytes()) }
    }
    Some(out)
}

fn notes_of(moves: &[(u32, Loc)]) -> Vec<Note> {
    moves.chunk_by(|a, b| a.1.pack == b.1.pack && a.1.at + 1 == b.1.at)
        .map(|part| Note::Move { pack: part[0].1.pack, at: part[0].1.at, pages: part.iter().map(|m| m.0).collect() }).collect()
}

/// Выбранная укладка одной упаковки.
pub struct Choice { pub form: Form, pub codec: Codec, pub bytes: Vec<u8>, pub base: Vec<u32> }

impl Shared {
    /// Открыть хранилище или начать новое. Оборванный хвост журнала откладывается в сторону; целая запись после
    /// испорченной — уже не обрыв, а порча, тогда отказ.
    pub fn open(dir: &Path) -> io::Result<Shared> {
        fs::create_dir_all(dir)?;
        let rw = |name: &str| OpenOptions::new().read(true).write(true).create(true).truncate(false).open(dir.join(name));
        let (file, mut log) = (Arc::new(rw("packs")?), rw("log")?);
        if unsafe { libc::flock(log.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 { return Err(fault("хранилище уже открыто")) }
        let mut text = Vec::new();
        log.read_to_end(&mut text)?;
        let desk = Arc::new(Desk::new(ROOM));
        let root = Node { parent: 0, name: "".into(), mode: 0o40755, mtime: 0, kind: Kind::Dir };
        let env = Env { cells: Packs { info: vec![], desk, paths: vec![PathBuf::new()] }, table: vec![] };
        let mut s = Store { env, nodes: vec![root], src: vec![], home: vec![], copies: HashMap::new(), groups: vec![], quiet: HashMap::new(), going: vec![], end: 0, file: file.clone() };
        let mut good = 0;
        while let Some((notes, n)) = decode(&text[good..]) {
            for note in notes { s.take(note) }
            good += n;
        }
        if good < text.len() {
            if (good + 1..text.len()).any(|k| decode(&text[k..]).is_some()) { return Err(fault(&format!("журнал испорчен с байта {good}, а дальше есть целые записи"))) }
            let aside = OpenOptions::new().append(true).create(true).open(dir.join("log.torn")).and_then(|mut f| f.write_all(&text[good..]));
            if let Err(e) = aside { eprintln!("хвост журнала, байт: {}, отброшен без копии: {e}", text.len() - good) }
            log.set_len(good as u64)?;
        }
        log.seek(SeekFrom::Start(good as u64))?;
        file.set_len(s.end)?;
        let shared = Shared { store: RwLock::new(s), log: Mutex::new(Log { file: log, good: good as u64 }), dir: dir.into(), rig: Rig::default() };
        // на полном диске ни отложить хвост, ни подмести может не выйти; читать это не мешает, а подметёт следующее открытие
        let _ = shared.sweep();
        Ok(shared)
    }

    pub fn read(&self) -> std::sync::RwLockReadGuard<'_, Store> { self.store.read().unwrap() }
    pub fn desk(&self) -> Arc<Desk> { self.read().env.cells.desk.clone() }

    /// Сначала журнал на диск, потом перемена в памяти.
    fn commit(&self, log: &mut Log, notes: Vec<Note>) -> io::Result<()> {
        if notes.is_empty() { return Ok(()) }
        let text = encode(&notes);
        if let Err(e) = log.file.write_all(&text).and_then(|_| log.file.sync_data()) {
            log.file.set_len(log.good)?;
            log.file.seek(SeekFrom::Start(log.good))?;
            return Err(e);
        }
        log.good += text.len() as u64;
        let mut s = self.store.write().unwrap();
        for n in notes { s.take(n) }
        Ok(())
    }

    pub fn note(&self, note: Note) -> io::Result<()> {
        assert!(matches!(note, Note::Group(..) | Note::Used(..) | Note::Quiet { .. }));
        self.commit(&mut self.log.lock().unwrap(), vec![note])
    }

    /// Уложить страницы в новые упаковки и читать их оттуда; `step` говорит, что за упаковка. Как укладывать, решает ум (`choose`); здесь
    /// записанное читается обратно, и страница переводится, только если прочлось то же самое. Возвращает номера упаковок
    /// и сколько страниц переведено.
    pub fn lay(&self, jobs: &[Vec<u32>], step: impl Fn(usize) -> u8 + Sync, choose: impl Fn(&Store, usize, &[Run]) -> Option<Choice> + Sync) -> io::Result<(Vec<u32>, usize)> {
        Ok(self.lay_if(jobs, step, choose, |_| true)?.unwrap())
    }

    /// То же, но уложенное остаётся, только если `worth` согласен с тем, сколько байт вышло; иначе всё как было, ответ — `None`.
    /// Не вышло или не понадобилось — место, занятое на пробу, возвращается сразу: на полном диске оно нужнее всего.
    #[allow(clippy::type_complexity)]
    pub fn lay_if(&self, jobs: &[Vec<u32>], step: impl Fn(usize) -> u8 + Sync, choose: impl Fn(&Store, usize, &[Run]) -> Option<Choice> + Sync, worth: impl Fn(u64) -> bool) -> io::Result<Option<(Vec<u32>, usize)>> {
        let mut log = self.log.lock().unwrap();
        let laid = self.try_lay(&mut log, jobs, step, choose, worth);
        if !matches!(laid, Ok(Some(_))) { let s = self.read(); s.file.set_len(s.end)? }
        laid
    }

    #[allow(clippy::type_complexity)]
    fn try_lay(&self, log: &mut Log, jobs: &[Vec<u32>], step: impl Fn(usize) -> u8 + Sync, choose: impl Fn(&Store, usize, &[Run]) -> Option<Choice> + Sync, worth: impl Fn(u64) -> bool) -> io::Result<Option<(Vec<u32>, usize)>> {
        let first = self.read().env.cells.info.len() as u32;
        {
            let s = self.read();
            let end = Mutex::new(s.end);
            let made = together(jobs.len(), |j| -> io::Result<Note> {
                let runs = s.runs(&jobs[j]);
                let c = choose(&s, j, &runs).ok_or_else(|| fault("страница не читается"))?;
                let len = u32::try_from(c.bytes.len()).map_err(|_| fault("упаковка велика"))?;
                let off = { let mut e = end.lock().unwrap(); *e += len as u64; *e - len as u64 };
                self.put_down(&s.file, &c.bytes, off)?;
                Ok(Note::Pack(Spec { off, len, pages: jobs[j].len() as u32, step: step(j), form: c.form, codec: c.codec, sum: sum(&c.bytes), runs, base: c.base }))
            });
            let made: Vec<Note> = made.into_iter().collect::<io::Result<_>>()?;
            if !worth(end.into_inner().unwrap() - s.end) { return Ok(None) }
            s.file.sync_data()?;
            drop(s);
            self.commit(log, made)?;
        }
        let asks = jobs.iter().zip(first..).flat_map(|(job, pack)| job.iter().zip(0..).map(move |(&i, at)| (i, Loc { pack, at }))).collect();
        let moves = self.read().allowed(asks);
        self.commit(log, notes_of(&moves))?;
        Ok(Some(((first..first + jobs.len() as u32).collect(), moves.len())))
    }

    fn put_down(&self, file: &File, x: &[u8], off: u64) -> io::Result<()> {
        if let Some((_, left)) = &mut *self.rig.free.lock().unwrap() {
            // как настоящий диск: что влезло, то и записано
            let n = (*left).min(x.len() as u64);
            *left -= n;
            if n < x.len() as u64 { return file.write_all_at(&x[..n as usize], off).and(Err(io::Error::from_raw_os_error(libc::ENOSPC))) }
        }
        file.write_all_at(x, off)
    }

    /// Сколько на диске свободно.
    pub fn room(&self) -> u64 {
        if let Some((said, _)) = *self.rig.free.lock().unwrap() { return said }
        let mut v: libc::statvfs = unsafe { std::mem::zeroed() };
        if unsafe { libc::fstatvfs(self.read().file.as_raw_fd(), &mut v) } != 0 { return 0 }
        v.f_bavail * v.f_frsize
    }

    /// Убрать упаковки: страницы, которые читаются из них, перевести на другую проверенную копию, лучше быструю, и
    /// освободить те, на которые больше никто не ссылается. Дом остаётся домом, даже если читают пока копию.
    pub fn retire(&self, packs: &[u32]) -> io::Result<usize> {
        let mut log = self.log.lock().unwrap();
        let moves = {
            let s = self.read();
            let going = |l: &Loc| packs.contains(&l.pack);
            let asks = (0..s.env.table.len() as u32).filter(|&i| matches!(s.env.table[i as usize], Entry::At(l) if going(&l)))
                .filter_map(|i| s.copies.get(&i).and_then(|c| c.iter().rev().find(|l| !going(l))).copied().or(s.home[i as usize].filter(|l| !going(l))).map(|l| (i, l))).collect();
            s.allowed(asks)
        };
        self.commit(&mut log, notes_of(&moves))?;
        let free: Vec<Note> = {
            let s = self.read();
            let homes: std::collections::HashSet<u32> = s.home.iter().flatten().map(|l| l.pack).collect();
            packs.iter().filter(|&&p| s.env.cells.info.get(p as usize).is_some_and(|x| x.is_some()) && !homes.contains(&p) && !s.env.used(|l| l.pack == p) && !s.leaned_on(p)).map(|&p| Note::Free(p)).collect()
        };
        let n = free.len();
        self.commit(&mut log, free)?;
        Ok(n)
    }

    /// После открытия и переездов: освободить упаковки, на которые никто не ссылается, и вернуть диску место всех
    /// освобождённых, и новых, и прежних: соседние дыры вместе отдают и те блоки диска, которые каждая порознь лишь задевает.
    /// То, что ещё дочитывают, не трогает. Не записался журнал — место освобождённых прежде возвращается всё равно.
    pub fn sweep(&self) -> io::Result<()> {
        let mut log = self.log.lock().unwrap();
        self.store.write().unwrap().going.retain(|p| p.strong_count() > 0);
        let idle: Vec<Note> = {
            let s = self.read();
            let mut kept: std::collections::HashSet<u32> = s.home.iter().flatten().map(|l| l.pack).collect();
            kept.extend(s.copies.values().flatten().map(|l| l.pack));
            let bases: Vec<u32> = s.env.cells.info.iter().flatten().filter(|p| kept.contains(&p.id)).flat_map(|p| p.spec.base.clone()).collect();
            kept.extend(bases);
            s.env.cells.info.iter().flatten().filter(|p| !kept.contains(&p.id)).map(|p| Note::Free(p.id)).collect()
        };
        let noted = self.commit(&mut log, idle);
        let s = self.read();
        let held: Vec<Arc<Pack>> = s.going.iter().filter_map(Weak::upgrade).collect();
        let mut taken: Vec<(u64, u64)> = s.env.cells.info.iter().flatten().chain(&held).map(|p| (p.spec.off, p.spec.off + p.spec.len as u64)).collect();
        taken.sort();
        let (mut at, mut gaps) = (0, vec![]);
        for (a, b) in taken { if a > at { gaps.push((at, a)) } at = at.max(b) }
        if s.end > at { gaps.push((at, s.end)) }
        for (a, b) in gaps { unsafe { libc::fallocate(s.file.as_raw_fd(), libc::FALLOC_FL_PUNCH_HOLE | libc::FALLOC_FL_KEEP_SIZE, a as i64, (b - a) as i64); } }
        noted
    }

    /// Сколько диска занято на деле.
    pub fn place(&self) -> io::Result<u64> {
        ["packs", "log"].iter().map(|n| fs::metadata(self.dir.join(n)).map(|m| m.blocks() * 512)).sum()
    }

    /// Внести папку: дерево и страницы, одинаковые страницы — один раз. Содержимое пока читается из исходных файлов.
    pub fn add(&self, root: &Path) -> io::Result<()> {
        let mut log = self.log.lock().unwrap();
        let root = root.canonicalize()?;
        let s = self.read();
        let key = |page: &[u8]| -> [u8; 16] { blake3::hash(page).as_bytes()[..16].try_into().unwrap() };
        let old = s.src.len();
        let mut known: HashMap<[u8; 16], u32> = HashMap::new();
        for from in (0..old).step_by(8192) {
            let ids: Vec<u32> = (from as u32..old.min(from + 8192) as u32).collect();
            let data = s.find(&ids).and_then(|p| read_all(&s.env.cells.desk, &p)).ok_or_else(|| fault("страница не читается"))?;
            for (page, i) in data.chunks(PAGE).zip(ids) { known.insert(key(page), i); }
        }
        let (first, mut nodes, mut fresh) = (s.nodes.len() as u32, Vec::<Node>::new(), Vec::<Place>::new());
        let mut todo = vec![(root.clone(), 0u32)];
        while let Some((dir, parent)) = todo.pop() {
            let mut list: Vec<_> = fs::read_dir(&dir)?.collect::<Result<_, _>>()?;
            list.sort_by_key(|e| e.file_name());
            for e in list {
                let (path, m) = (e.path(), e.path().symlink_metadata()?);
                let kind = if m.is_dir() {
                    todo.push((path, first + nodes.len() as u32));
                    Kind::Dir
                } else if m.is_symlink() {
                    Kind::Link(fs::read_link(&path)?.into())
                } else if m.is_file() {
                    let mut f = File::open(&path)?;
                    let (mut size, mut pages, mut buf) = (0u64, Vec::new(), vec![0; PAGE * 2048]);
                    loop {
                        buf.fill(0);
                        let n = fill(&mut f, &mut buf)?;
                        let whole = &buf[..n.next_multiple_of(PAGE)];
                        let count = whole.len() / PAGE;
                        let keys = together(count.div_ceil(256), |k| whole[k * 256 * PAGE..whole.len().min((k + 1) * 256 * PAGE)].chunks(PAGE).map(key).collect::<Vec<_>>()).concat();
                        for (page, key) in whole.chunks(PAGE).zip(keys) {
                            let new = (old + fresh.len()) as u32;
                            let id = *known.entry(key).or_insert(new);
                            if id == new {
                                fresh.push(Place::File(path.clone(), pages.len() as u32));
                            } else {  // хеш совпал — сверить сами байты
                                let was = if (id as usize) < old { s.env.read(id as usize) } else { fetch(&s.env.cells.desk, &fresh[id as usize - old]) };
                                if was.is_none_or(|w| w.bytes() != page) { return Err(fault("хеши совпали, а байты нет: файл меняется на ходу?")) }
                            }
                            pages.push(id);
                        }
                        size += n as u64;
                        if n < buf.len() { break }
                    }
                    Kind::File { size, pages }
                } else {
                    continue  // сокеты и устройства не храним
                };
                nodes.push(Node { parent, name: e.file_name(), mode: m.mode(), mtime: m.mtime(), kind });
            }
        }
        drop(s);
        self.commit(&mut log, vec![Note::Files { root, nodes }])
    }

    /// Забыть упаковку и её образцы: следующий подъём будет с диска.
    pub fn forget(&self, pack: u32) {
        let s = self.read();
        s.env.cells.desk.clear();
        if let Some(p) = &s.env.cells.info[pack as usize] { p.cool() }
    }

    /// Сколько наносекунд процессора стоит поднять упаковку; диск не в счёт.
    pub fn toil(&self, pack: u32) -> u64 {
        let (p, desk) = (self.read().env.cells.info[pack as usize].clone(), self.desk().spare());
        let busy = work();
        if let Some(p) = p { p.unfold(&desk, |_| {}); }
        work() - busy
    }

    /// Сколько микросекунд длился бы подъём этих упаковок с диска, мимо кеша, на всех ядрах, не будь у машины других дел.
    /// Распаковку меряет счётчик процессора. Чтение — наименьшее из трёх: диск изредка замирает на десятки миллисекунд, и
    /// по одному разу о нём не судят.
    pub fn time(&self, packs: &[u32]) -> u64 {
        let these: Vec<Arc<Pack>> = { let s = self.read(); packs.iter().filter_map(|&p| s.env.cells.info[p as usize].clone()).collect() };
        let desk = self.desk().spare();
        let each = together(these.len(), |k| {
            let read = (0..3).map(|_| self.rig.read().unwrap_or_else(|| these[k].reach())).min().unwrap_or(0);
            let busy = work();
            these[k].unfold(&desk, |_| {});
            read + work() - busy
        });
        let mut cores = vec![0; std::thread::available_parallelism().map_or(4, |c| c.get())];
        for t in each { *cores.iter_mut().min().unwrap() += t }
        cores.into_iter().max().unwrap() / 1000
    }
}

/// Прочитать сколько есть, до полного `buf`.
fn fill(f: &mut File, buf: &mut [u8]) -> io::Result<usize> {
    let mut n = 0;
    while n < buf.len() { let k = f.read(&mut buf[n..])?; if k == 0 { break } n += k }
    Ok(n)
}

/// Сделать `n` дел на всех ядрах; ответы — по порядку.
pub fn together<T: Send>(n: usize, job: impl Fn(usize) -> T + Sync) -> Vec<T> {
    let (next, out) = (AtomicUsize::new(0), Mutex::new(Vec::with_capacity(n)));
    let cores = std::thread::available_parallelism().map_or(4, |c| c.get()).min(n);
    if cores < 2 { return (0..n).map(job).collect() }
    std::thread::scope(|s| {
        for _ in 0..cores {
            s.spawn(|| loop {
                let j = next.fetch_add(1, Ordering::Relaxed);
                if j >= n { break }
                let r = job(j);
                out.lock().unwrap().push((j, r));
            });
        }
    });
    let mut out = out.into_inner().unwrap();
    out.sort_by_key(|x| x.0);
    out.into_iter().map(|x| x.1).collect()
}
