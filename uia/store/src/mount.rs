//! Живая среда: хранилище видно как обычная папка. Запуск программы замечается по первой недостающей странице; всё,
//! что прошлые запуски трогали, поднимается сразу на всех ядрах и кладётся в память ядра, не дожидаясь просьб.
//! Чего не угадали, то читается по просьбе и запоминается к следующему разу.
use crate::mind::{Taste, cool, costs, learn, tick};
use crate::store::{Desk, Kind, PAGE, Pack, Place, Shared, fetch};
use fuser::{Config, Errno, FileAttr, FileHandle, FileType, Filesystem, FopenFlags, Generation, INodeNo, KernelConfig, LockOwner, MountOption, Notifier, OpenFlags, ReplyAttr, ReplyData, ReplyDirectory, ReplyEmpty, ReplyEntry, ReplyOpen, ReplyStatfs, Request, Session, SessionACL};
use std::collections::{HashMap, HashSet};
use std::ffi::{OsStr, OsString};
use std::io;
use std::path::Path;
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering};
use std::sync::mpsc::{Receiver, RecvTimeoutError, Sender, channel};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const FOREVER: Duration = Duration::from_secs(1 << 30);
/// Сколько после открытия файла касания считаются запуском.
const WINDOW: Duration = Duration::from_secs(5);
/// Чтение прочего файла, которое ждало меньше, ничему не учит.
const WORTH: Duration = Duration::from_millis(2);
/// Признак ядра: файл открыт, чтобы запустить (`FMODE_EXEC`).
const FOR_EXEC: i32 = 0x20;
/// Самое длинное чтение вперёд за раз, страниц: у программы и у прочего файла. Программа читает подряд недолго, а всё
/// прочитанное за неё наперёд запоминается как нужное ей.
const AHEAD: [u32; 2] = [256, 1024];

/// Часы среды, секунды. UIA_DAYS — на сколько суток они спешат: так опыт проживает месяцы за минуты.
pub fn now() -> u64 {
    static FAST: OnceLock<u64> = OnceLock::new();
    let ahead = FAST.get_or_init(|| std::env::var("UIA_DAYS").ok().and_then(|x| x.parse().ok()).unwrap_or(0));
    SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_secs()) + ahead * 86_400
}

/// Один запуск: кто, с каких пор, какие ещё файлы открыл тот же процесс, чего не оказалось наготове. Кончается он,
/// когда закрыты все открытия самого файла: программа может открыть себя ещё раз и тут же закрыть.
struct Launch { node: u32, pid: u32, since: Instant, own: Vec<u64>, files: HashSet<u32>, touched: Vec<(u32, u32)>, waited: Duration, raised: bool, program: bool, over: Arc<AtomicBool> }

/// Чтение подряд. Готовим вперёд `from..end`, но страницу `next` ядру не отдаём: попросят её — значит, читатель дошёл
/// до неё, и пора готовить следующий отрезок. Поэтому он не ждёт на каждом стыке.
#[derive(Clone, Copy, Default)]
pub struct Flow { from: u32, next: u32, end: u32, run: u32 }

impl Flow {
    /// Просят `blocks`. Ответ: что ещё готовить и какую страницу при этом придержать.
    pub fn step(&mut self, blocks: std::ops::Range<u32>, most: u32) -> Option<(std::ops::Range<u32>, u32)> {
        let (a, b) = (blocks.start, blocks.end);
        if a >= self.from && a < self.next { return None }  // читатель обогнал тех, кто готовит
        if a < self.from || a > self.end { *self = Flow { from: a, next: b, end: b, run: 0 }; return None }
        // чтение подряд узнаётся с четвёртой страницы, дальше отрезок удваивается
        self.run = (self.run + (b - a)).min(most) * 2;
        let n = self.run / 2;
        if n < 8 { *self = Flow { from: a, next: b, end: b, ..*self }; return None }
        let start = self.end.max(b);
        let (next, end) = if self.end > b { (start, start + n) } else { (start + n, start + 2 * n) };
        *self = Flow { from: a, next, end, ..*self };
        Some((start..end, next))
    }
}

/// Страницы одной упаковки, которые надо положить в память ядра: узел, первая страница, места, какую придержать.
type Load = (u32, u32, Vec<Place>, u32);

struct Live {
    shared: Arc<Shared>,
    desk: Arc<Desk>,
    sizes: Vec<u64>,
    voice: OnceLock<Notifier>,
    launches: Mutex<Vec<Launch>>,
    /// Кто где читает: у каждого открытия файла своё место.
    flow: Mutex<HashMap<u64, Flow>>,
    opened: AtomicU64,
    /// Уму: запуск кончился; пусто — на столе снова что-то лежит.
    to_mind: Mutex<Sender<Option<Launch>>>,
    messy: AtomicBool,
    last_read: Mutex<Instant>,
    /// Чтение вперёд. Класть страницы в память ядра могут только отдельные потоки: ядро заставляет ждать страницу,
    /// которую сейчас читают, а отдать её должен как раз поток, отвечающий на просьбы.
    to_carriers: Mutex<Sender<Load>>,
    busy: AtomicUsize,
    /// Рассказывать, кто что просит (переменная окружения UIA_LOUD).
    loud: bool,
}

pub struct View { live: Arc<Live>, kids: Vec<Vec<u32>>, names: HashMap<(u32, OsString), u32>, attrs: Vec<FileAttr> }

impl Live {
    fn pages(&self, node: u32, blocks: std::ops::Range<u32>) -> Option<(u64, Vec<Place>)> {
        let s = self.shared.read();
        let Kind::File { size, pages } = &s.nodes.get(node as usize)?.kind else { return None };
        Some((*size, s.find(pages.get(blocks.start as usize..(blocks.end as usize).min(pages.len()))?)?))
    }

    /// Положить страницы в память ядра. Не дальше конца файла: лишним хвостом ядро удлинило бы файл.
    fn store(&self, node: u32, block: u32, bytes: &[u8]) {
        let from = block as u64 * PAGE as u64;
        let n = self.sizes[node as usize].saturating_sub(from).min(bytes.len() as u64) as usize;
        if let (Some(v), true) = (self.voice.get(), n > 0) { let _ = v.store(INodeNo(node as u64 + 1), from, &bytes[..n]); }
    }

    /// Поднять всё, что понадобится этому запуску, в порядке надобности, на всех ядрах. Если программу ещё не запускали,
    /// известно только то, что прочтёт загрузчик. Ждать она будет на каждом следующем промахе, поэтому следом, пока она
    /// работает на своём ядре, остальные поднимают и весь её файл, сколько поместится на стол, пока она не закрылась.
    fn raise(self: &Arc<Self>, node: u32, program: bool, over: &Arc<AtomicBool>) {
        let began = Instant::now();
        // одно дело — одна упаковка; дела — по первому касанию
        let (fresh, work) = {
            let s = self.shared.read();
            let known = s.groups.iter().find(|g| g.node == node);
            let fresh = program && known.is_none_or(|g| g.last == 0);
            let (mut order, mut jobs): (HashMap<u32, usize>, Vec<(Option<Arc<Pack>>, Vec<(u32, u32, Place)>)>) = (HashMap::new(), Vec::new());
            for &(n, b) in known.iter().flat_map(|g| &g.touched) {
                let Kind::File { pages, .. } = &s.nodes[n as usize].kind else { continue };
                let Some(place) = pages.get(b as usize).and_then(|&p| s.find(&[p])).map(|mut p| p.remove(0)) else { continue };
                let key = if let Place::In(p, _) = &place { p.id } else { u32::MAX };
                let k = *order.entry(key).or_insert(jobs.len());
                if k == jobs.len() { jobs.push((None, vec![])) }
                jobs[k].1.push((n, b, place));
            }
            if fresh && let Kind::File { pages, .. } = &s.nodes[node as usize].kind {
                let mut left = self.desk.room.load(Ordering::Relaxed);
                for place in s.find(pages).into_iter().flatten() {
                    let Place::In(p, _) = place else { continue };
                    if order.contains_key(&p.id) { continue }
                    let Some(rest) = left.checked_sub(p.weight()) else { break };
                    left = rest;
                    order.insert(p.id, jobs.len());
                    jobs.push((Some(p), vec![]));
                }
            }
            (fresh, Arc::new((AtomicUsize::new(0), jobs)))
        };
        let cores = std::thread::available_parallelism().map_or(4, |c| c.get());
        for _ in 0..(cores - fresh as usize).max(1).min(work.1.len()) {
            let (me, work, over) = (self.clone(), work.clone(), over.clone());
            self.busy.fetch_add(1, Ordering::SeqCst);
            std::thread::spawn(move || {
                while let Some((whole, job)) = work.1.get(work.0.fetch_add(1, Ordering::Relaxed)) {
                    if over.load(Ordering::Relaxed) { break }
                    if let Some(p) = whole { me.desk.lift(p); }
                    let mut job: Vec<_> = job.iter().collect();
                    job.sort_by_key(|j| (j.0, j.1));
                    let mut runs: Vec<_> = job.chunk_by(|a, b| a.0 == b.0 && a.1 + 1 == b.1).collect();
                    // что раньше распакуется, то раньше и отдать
                    runs.sort_by_key(|r| r.iter().map(|j| if let Place::In(_, at) = j.2 { at } else { 0 }).max());
                    for run in runs {
                        let Some(bytes) = run.iter().map(|j| fetch(&me.desk, &j.2).map(|p| p.bytes().to_vec())).collect::<Option<Vec<_>>>() else { continue };
                        me.store(run[0].0, run[0].1, &bytes.concat());
                    }
                }
                let last = me.busy.fetch_sub(1, Ordering::SeqCst) == 1;
                if last && me.loud { eprintln!("         узел {node}: поднято за {:.2} мс", began.elapsed().as_secs_f64() * 1e3) }
            });
        }
    }

    /// Что делать с просьбой: записать в запуск; если это его первая недостающая страница — поднять остальное.
    /// Ответ — что готовить вперёд.
    fn notice(self: &Arc<Self>, node: u32, handle: u64, blocks: std::ops::Range<u32>) -> Option<(std::ops::Range<u32>, u32)> {
        let end = self.sizes[node as usize].div_ceil(PAGE as u64) as u32;
        let mut l = self.launches.lock().unwrap();
        let mut l = l.iter_mut().rev().find(|l| l.files.contains(&node) && l.since.elapsed() < WINDOW);
        let own = l.as_ref().is_some_and(|l| l.program && l.node == node);
        let ahead = self.flow.lock().unwrap().entry(handle).or_default().step(blocks.clone(), AHEAD[!own as usize]).map(|(r, hold)| (r.start.min(end)..r.end.min(end), hold)).filter(|(r, _)| !r.is_empty());
        if let Some(l) = &mut l {
            if self.loud { eprintln!("{:>8.2} мс узел {node}: просят {blocks:?}, вперёд {ahead:?}", l.since.elapsed().as_secs_f64() * 1e3) }
            l.touched.extend(blocks.chain(ahead.iter().flat_map(|a| a.0.clone())).map(|b| (node, b)));
            if !l.raised { l.raised = true; self.raise(l.node, l.program, &l.over) }
        }
        ahead
    }

    /// Просьбу, пришедшую в `began`, только что исполнили.
    fn waited(&self, node: u32, began: Instant) {
        if let Some(l) = self.launches.lock().unwrap().iter_mut().rev().find(|l| l.files.contains(&node)) { l.waited += began.elapsed() }
        *self.last_read.lock().unwrap() = Instant::now();
        if !self.messy.swap(true, Ordering::SeqCst) { let _ = self.to_mind.lock().unwrap().send(None); }
    }

    fn finish(&self, l: Launch) { let _ = self.to_mind.lock().unwrap().send(Some(l)); }
}

fn attr(ino: u64, kind: FileType, size: u64, mode: u32, mtime: i64) -> FileAttr {
    let t = if mtime < 0 { UNIX_EPOCH } else { UNIX_EPOCH + Duration::from_secs(mtime as u64) };
    let (uid, gid) = unsafe { (libc::getuid(), libc::getgid()) };
    FileAttr { ino: INodeNo(ino), size, blocks: size.div_ceil(512), atime: t, mtime: t, ctime: t, crtime: t, kind, perm: (mode & 0o7777) as u16, nlink: 1, uid, gid, rdev: 0, blksize: PAGE as u32, flags: 0 }
}

impl Filesystem for View {
    fn init(&mut self, _: &Request, c: &mut KernelConfig) -> io::Result<()> {
        // вперёд читает архив, а не ядро: иначе не узнать, что запуск трогал на самом деле
        let _ = c.set_max_readahead(PAGE as u32);
        Ok(())
    }

    fn lookup(&self, _: &Request, parent: INodeNo, name: &OsStr, reply: ReplyEntry) {
        match self.names.get(&((parent.0 - 1) as u32, name.to_os_string())) {
            Some(&n) => reply.entry(&FOREVER, &self.attrs[n as usize], Generation(0)),
            None => reply.error(Errno::ENOENT),
        }
    }

    fn getattr(&self, _: &Request, ino: INodeNo, _: Option<FileHandle>, reply: ReplyAttr) {
        match self.attrs.get(ino.0 as usize - 1) { Some(a) => reply.attr(&FOREVER, a), None => reply.error(Errno::ENOENT) }
    }

    fn readlink(&self, _: &Request, ino: INodeNo, reply: ReplyData) {
        match &self.live.shared.read().nodes[ino.0 as usize - 1].kind { Kind::Link(to) => reply.data(std::os::unix::ffi::OsStrExt::as_bytes(to.as_os_str())), _ => reply.error(Errno::EINVAL) }
    }

    fn open(&self, req: &Request, ino: INodeNo, flags: OpenFlags, _: bool, reply: ReplyOpen) {
        let node = (ino.0 - 1) as u32;
        let handle = self.live.opened.fetch_add(1, Ordering::Relaxed);
        {
            let mut l = self.live.launches.lock().unwrap();
            match l.iter_mut().find(|l| l.pid == req.pid() && l.since.elapsed() < WINDOW) {
                Some(l) => { l.files.insert(node); if l.node == node { l.own.push(handle) } }
                None => l.push(Launch { node, pid: req.pid(), since: Instant::now(), own: vec![handle], files: [node].into(), touched: vec![], waited: Duration::ZERO, raised: false, program: flags.0 & FOR_EXEC != 0, over: Default::default() }),
            }
        }
        reply.opened(FileHandle(handle), FopenFlags::FOPEN_KEEP_CACHE);
    }

    fn release(&self, _: &Request, _: INodeNo, handle: FileHandle, _: OpenFlags, _: Option<LockOwner>, _: bool, reply: ReplyEmpty) {
        reply.ok();
        self.live.flow.lock().unwrap().remove(&handle.0);
        let mut all = self.live.launches.lock().unwrap();
        let Some(k) = all.iter().position(|l| l.own.contains(&handle.0)) else { return };
        all[k].own.retain(|&h| h != handle.0);
        if all[k].own.is_empty() { let l = all.remove(k); l.over.store(true, Ordering::Relaxed); self.live.finish(l) }
    }

    fn read(&self, _: &Request, ino: INodeNo, handle: FileHandle, offset: u64, size: u32, _: OpenFlags, _: Option<LockOwner>, reply: ReplyData) {
        let node = (ino.0 - 1) as u32;
        let page = PAGE as u64;
        let began = Instant::now();
        let (from, to) = ((offset / page) as u32, (offset + size as u64).div_ceil(page) as u32);
        let Some((len, places)) = self.live.pages(node, from..to) else { return reply.data(&[]) };
        let ahead = self.live.notice(node, handle.0, from..from + places.len() as u32);
        let Some(got) = places.iter().map(|p| fetch(&self.live.desk, p)).collect::<Option<Vec<_>>>() else { return reply.error(Errno::EIO) };
        let bytes: Vec<u8> = got.iter().flat_map(|p| p.bytes()).copied().collect();
        let start = (offset % page) as usize;
        let end = (len.saturating_sub(from as u64 * page) as usize).min(start + size as usize).min(bytes.len());
        reply.data(bytes.get(start..end).unwrap_or(&[]));
        self.live.waited(node, began);
        if self.live.loud && began.elapsed() > WORTH { eprintln!("         узел {node}: {from}..{to} отданы за {:.2} мс", began.elapsed().as_secs_f64() * 1e3) }
        let Some((ahead, hold)) = ahead else { return };
        let Some((_, places)) = self.live.pages(node, ahead.clone()) else { return };
        let to = self.live.to_carriers.lock().unwrap();
        let mut at = ahead.start;
        for run in places.chunk_by(|a, b| matches!((a, b), (Place::In(p, _), Place::In(q, _)) if p.id == q.id)) {
            let _ = to.send((node, at, run.to_vec(), hold));
            at += run.len() as u32;
        }
    }

    fn readdir(&self, _: &Request, ino: INodeNo, _: FileHandle, offset: u64, mut reply: ReplyDirectory) {
        let node = ino.0 as usize - 1;
        let s = self.live.shared.read();
        let up = s.nodes[node].parent as u64 + 1;
        let own = [(ino.0, FileType::Directory, OsString::from(".")), (up, FileType::Directory, OsString::from(".."))];
        let kids = self.kids[node].iter().map(|&k| (k as u64 + 1, self.attrs[k as usize].kind, s.nodes[k as usize].name.clone()));
        for (k, (i, kind, name)) in own.into_iter().chain(kids).enumerate().skip(offset as usize) {
            if reply.add(INodeNo(i), k as u64 + 1, kind, name) { break }
        }
        reply.ok();
    }

    fn statfs(&self, _: &Request, _: INodeNo, reply: ReplyStatfs) {
        let used = self.live.shared.place().unwrap_or(0).div_ceil(PAGE as u64);
        reply.statfs(used, 0, 0, self.attrs.len() as u64, 0, PAGE as u32, 255, PAGE as u32);
    }
}

/// Носильщик: готовит вперёд для того, кто читает подряд. Их по одному на ядро.
fn carry(live: Arc<Live>, from: Arc<Mutex<Receiver<Load>>>) {
    loop {
        let Ok((node, first, places, hold)) = ({ from.lock().unwrap().recv() }) else { return };
        let Some(got) = places.iter().map(|p| fetch(&live.desk, p)).collect::<Option<Vec<_>>>() else { continue };
        let got: Vec<_> = (first..).zip(&got).collect();
        for run in got.split(|x| x.0 == hold).filter(|r| !r.is_empty()) {
            let bytes: Vec<u8> = run.iter().flat_map(|x| x.1.bytes()).copied().collect();
            live.store(node, run[0].0, &bytes)
        }
    }
}

/// Сколько тишины считать покоем: тогда среда собирает дома и опускает ненужное в глубину.
const CALM: Duration = Duration::from_secs(600);

/// Ум в своём потоке: учится на запусках, раз в минуту смотрит, что остыло, а в покое и наводит порядок, и убирает со
/// стола, когда секунду никто не читал. Запуски его не ждут.
fn think(live: Arc<Live>, from: Receiver<Option<Launch>>, taste: Taste) {
    // учёба уступает ядра процессора тем, кто читает; потоки, которые она заведёт, уступают тоже
    unsafe { libc::setpriority(libc::PRIO_PROCESS, 0, 10); }
    let (mut looked, mut messy) = (Instant::now(), false);
    loop {
        let mut lessons = Vec::new();
        match from.recv_timeout(Duration::from_secs(if messy { 1 } else { 60 })) {
            Ok(Some(l)) => lessons.push(l),
            Ok(None) => {}
            Err(RecvTimeoutError::Timeout) => {}
            Err(RecvTimeoutError::Disconnected) => return,
        }
        // программа работает долго, а запуск уже кончился
        let mut l = live.launches.lock().unwrap();
        while let Some(k) = l.iter().position(|l| l.since.elapsed() >= WINDOW) { lessons.push(l.remove(k)) }
        drop(l);
        let mut worked = !lessons.is_empty();
        for l in lessons {
            // мелкий файл из уже поднятой упаковки никого не задержал: учиться не на чем, а учёба стоила бы дороже
            if !l.program && l.waited < WORTH { continue }
            // подъём меряется, когда свои же потоки уже ничего не поднимают
            while live.busy.load(Ordering::SeqCst) > 0 { std::thread::sleep(Duration::from_millis(1)) }
            let began = Instant::now();
            if let Err(e) = learn(&live.shared, l.node, l.touched, l.program, now(), taste) { eprintln!("ум: {e}") }
            let said = {
                let s = live.shared.read();
                s.groups.iter().find(|g| g.node == l.node).map(|g| { let (place, lift) = costs(&s, g); format!("выучил {}: касаний {}, ступень {}, место {place:?}, подъём {lift:?} мкс, за {} мс", s.path(l.node).display(), g.touched.len(), g.step, began.elapsed().as_millis()) })
            };
            // печатать, держа хранилище, нельзя: если вывод никто не читает, встали бы и чтения
            if let Some(said) = said { println!("{said}") }
        }
        if looked.elapsed().as_secs() >= 60 {
            (looked, worked) = (Instant::now(), true);
            let calm = live.last_read.lock().unwrap().elapsed() >= CALM;
            if let Err(e) = if calm { tick(&live.shared, now(), taste) } else { cool(&live.shared, now(), taste) } { eprintln!("ум: {e}") }
        }
        // учась, среда и сама кладёт распакованное на стол
        if worked { live.messy.store(true, Ordering::SeqCst) }
        let quiet = live.last_read.lock().unwrap().elapsed() >= Duration::from_secs(1) && live.busy.load(Ordering::SeqCst) == 0;
        messy = !quiet && live.messy.load(Ordering::SeqCst);
        if quiet && live.messy.swap(false, Ordering::SeqCst) { live.desk.clear() }
    }
}

/// Смонтировать и служить, пока не размонтируют или не попросят завершиться.
pub fn serve(shared: Shared, at: &Path, taste: Taste) -> io::Result<()> {
    let shared = Arc::new(shared);
    let (kids, names, attrs) = {
        let s = shared.read();
        let mut kids = vec![vec![]; s.nodes.len()];
        let mut names = HashMap::new();
        for (k, n) in s.nodes.iter().enumerate().skip(1) { kids[n.parent as usize].push(k as u32); names.insert((n.parent, n.name.clone()), k as u32); }
        let attrs = s.nodes.iter().enumerate().map(|(k, n)| match &n.kind {
            Kind::Dir => attr(k as u64 + 1, FileType::Directory, PAGE as u64, n.mode, n.mtime),
            Kind::File { size, .. } => attr(k as u64 + 1, FileType::RegularFile, *size, n.mode, n.mtime),
            Kind::Link(to) => attr(k as u64 + 1, FileType::Symlink, to.len() as u64, n.mode, n.mtime),
        }).collect();
        (kids, names, attrs)
    };
    let ((send, receive), (send_ahead, receive_ahead)) = (channel(), channel());
    let desk = shared.desk();
    let sizes = shared.read().nodes.iter().map(|n| if let Kind::File { size, .. } = n.kind { size } else { 0 }).collect();
    let live = Arc::new(Live { shared, desk, sizes, voice: OnceLock::new(), launches: Default::default(), flow: Default::default(), opened: AtomicU64::new(1), to_mind: Mutex::new(send), messy: AtomicBool::new(false), last_read: Mutex::new(Instant::now()), to_carriers: Mutex::new(send_ahead), busy: AtomicUsize::new(0), loud: std::env::var_os("UIA_LOUD").is_some() });
    let mut config = Config::default();
    config.mount_options = vec![MountOption::RO, MountOption::FSName("uia".into()), MountOption::DefaultPermissions];
    config.acl = SessionACL::All;
    config.n_threads = Some(std::thread::available_parallelism().map_or(4, |c| c.get()).max(2));
    config.clone_fd = true;
    // просьбу завершиться ждёт один поток, остальные её не видят
    let set = unsafe {
        let mut set: libc::sigset_t = std::mem::zeroed();
        libc::sigemptyset(&mut set);
        for s in [libc::SIGTERM, libc::SIGINT] { libc::sigaddset(&mut set, s); }
        libc::pthread_sigmask(libc::SIG_BLOCK, &set, std::ptr::null_mut());
        set
    };
    let mut session = Session::new(View { live: live.clone(), kids, names, attrs }, at, &config)?;
    let mut stop = session.unmount_callable();
    std::thread::spawn(move || {
        let mut s = 0;
        unsafe { libc::sigwait(&set, &mut s); }
        if let Err(e) = stop.unmount() { eprintln!("не размонтировалось: {e}"); std::process::exit(1) }
    });
    let _ = live.voice.set(session.notifier());
    std::thread::spawn({ let live = live.clone(); move || think(live, receive, taste) });
    let receive_ahead = Arc::new(Mutex::new(receive_ahead));
    for _ in 0..std::thread::available_parallelism().map_or(4, |c| c.get()) { std::thread::spawn({ let (live, from) = (live.clone(), receive_ahead.clone()); move || carry(live, from) }); }
    println!("готово");
    session.run()
}
