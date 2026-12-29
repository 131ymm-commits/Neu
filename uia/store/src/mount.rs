//! Живая среда: хранилище видно как обычная папка. Запуск программы замечается по первой недостающей странице; всё,
//! что прошлые запуски трогали, поднимается сразу на всех ядрах и кладётся в память ядра, не дожидаясь просьб.
//! Чего не угадали, то читается по просьбе и запоминается к следующему разу.
use crate::mind::{Taste, learn, tick};
use crate::store::{Desk, Kind, PAGE, Place, Shared, fetch};
use fuser::{Config, Errno, FileAttr, FileHandle, FileType, Filesystem, FopenFlags, Generation, INodeNo, KernelConfig, LockOwner, MountOption, Notifier, OpenFlags, ReplyAttr, ReplyData, ReplyDirectory, ReplyEmpty, ReplyEntry, ReplyOpen, ReplyStatfs, Request, Session, SessionACL};
use std::collections::{HashMap, HashSet};
use std::ffi::{OsStr, OsString};
use std::io;
use std::path::Path;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc::{Receiver, RecvTimeoutError, Sender, channel};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const FOREVER: Duration = Duration::from_secs(1 << 30);
/// Сколько после открытия файла касания считаются запуском.
const WINDOW: Duration = Duration::from_secs(5);
/// Признак ядра: файл открыт, чтобы запустить (`FMODE_EXEC`).
const FOR_EXEC: i32 = 0x20;
/// Самое длинное чтение вперёд, страниц.
const AHEAD: u32 = 256;

pub fn now() -> u64 { SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_secs()) }

/// Один запуск: кто, с каких пор, какие ещё файлы открыл тот же процесс, чего не оказалось наготове.
struct Launch { node: u32, pid: u32, since: Instant, files: HashSet<u32>, touched: Vec<(u32, u32)>, raised: bool, program: bool }

struct Live {
    shared: Arc<Shared>,
    desk: Arc<Desk>,
    sizes: Vec<u64>,
    voice: OnceLock<Notifier>,
    launches: Mutex<Vec<Launch>>,
    /// Последнее чтение подряд: узел → следующая страница и длина чтения вперёд.
    flow: Mutex<HashMap<u32, (u32, u32)>>,
    to_mind: Mutex<Sender<Launch>>,
    /// Чтение вперёд: узел и страницы. Класть их в память ядра может только отдельный поток: ядро заставляет ждать
    /// страницу, которую сейчас читают, а отдать её должен как раз поток, отвечающий на просьбы.
    to_carrier: Mutex<Sender<(u32, std::ops::Range<u32>)>>,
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

    /// Незнакомая программа: что она тронет, неизвестно, а ждёт она на каждом промахе. Поэтому, пока она работает на
    /// одном ядре, остальные поднимают её всю подряд, сколько поместится на стол.
    fn raise_whole(self: &Arc<Self>, node: u32) {
        let packs = {
            let s = self.shared.read();
            let Kind::File { pages, .. } = &s.nodes[node as usize].kind else { return };
            let mut left = self.desk.room.load(Ordering::Relaxed);
            let mut seen = HashSet::new();
            let mut packs = Vec::new();
            for place in s.find(pages).into_iter().flatten() {
                let Place::In(p, _) = place else { continue };
                if !seen.insert(p.id) { continue }
                let Some(rest) = left.checked_sub(p.weight()) else { break };
                left = rest;
                packs.push(p)
            }
            Arc::new((AtomicUsize::new(0), packs))
        };
        let cores = std::thread::available_parallelism().map_or(4, |c| c.get());
        for _ in 0..(cores - 1).clamp(1, packs.1.len().max(1)) {
            let (me, packs) = (self.clone(), packs.clone());
            self.busy.fetch_add(1, Ordering::SeqCst);
            std::thread::spawn(move || {
                while let Some(p) = packs.1.get(packs.0.fetch_add(1, Ordering::Relaxed)) { me.desk.lift(p); }
                me.busy.fetch_sub(1, Ordering::SeqCst);
            });
        }
    }

    /// Поднять всё, что понадобится этому запуску, в порядке надобности, на всех ядрах.
    fn raise(self: &Arc<Self>, node: u32, program: bool) {
        let began = Instant::now();
        let work = {
            let s = self.shared.read();
            let Some(g) = s.groups.iter().find(|g| g.node == node) else {
                drop(s);
                if program { self.raise_whole(node) }
                return
            };
            // страницы одной упаковки — одно дело; дела — по первому касанию
            let (mut order, mut jobs): (HashMap<u32, usize>, Vec<Vec<(u32, u32, Place)>>) = (HashMap::new(), Vec::new());
            for &(n, b) in &g.touched {
                let Kind::File { pages, .. } = &s.nodes[n as usize].kind else { continue };
                let Some(place) = pages.get(b as usize).and_then(|&p| s.find(&[p])).map(|mut p| p.remove(0)) else { continue };
                let key = if let Place::In(p, _) = &place { p.id } else { u32::MAX };
                let k = *order.entry(key).or_insert(jobs.len());
                if k == jobs.len() { jobs.push(vec![]) }
                jobs[k].push((n, b, place));
            }
            Arc::new((AtomicUsize::new(0), jobs))
        };
        let cores = std::thread::available_parallelism().map_or(4, |c| c.get());
        for _ in 0..cores.min(work.1.len()) {
            let (me, work) = (self.clone(), work.clone());
            self.busy.fetch_add(1, Ordering::SeqCst);
            std::thread::spawn(move || {
                while let Some(job) = work.1.get(work.0.fetch_add(1, Ordering::Relaxed)) {
                    let mut job: Vec<_> = job.iter().collect();
                    job.sort_by_key(|j| (j.0, j.1));
                    for run in job.chunk_by(|a, b| a.0 == b.0 && a.1 + 1 == b.1) {
                        let Some(bytes) = run.iter().map(|j| fetch(&me.desk, &j.2).map(|p| p.bytes().to_vec())).collect::<Option<Vec<_>>>() else { continue };
                        me.store(run[0].0, run[0].1, &bytes.concat());
                    }
                }
                if me.busy.fetch_sub(1, Ordering::SeqCst) == 1 { me.desk.clear(); if me.loud { eprintln!("         узел {node}: поднято за {:.2} мс", began.elapsed().as_secs_f64() * 1e3) } }
            });
        }
    }

    /// Что делать с просьбой: записать в запуск; если это его первая недостающая страница — поднять остальное.
    /// Ответ — сколько страниц прочесть вперёд.
    fn notice(self: &Arc<Self>, node: u32, blocks: std::ops::Range<u32>) -> u32 {
        let ahead = {
            let mut f = self.flow.lock().unwrap();
            let e = f.entry(node).or_insert((u32::MAX, 0));
            // чтение подряд узнаётся с четвёртой страницы, дальше отрезок удваивается
            e.1 = if e.0 == blocks.start { (e.1 + blocks.len() as u32).min(AHEAD) * 2 } else { 0 };
            let n = if e.1 >= 16 { (e.1 / 2).min(AHEAD) } else { 0 };
            e.0 = blocks.end + n;
            n
        };
        let mut l = self.launches.lock().unwrap();
        if let Some(l) = l.iter_mut().rev().find(|l| l.files.contains(&node) && l.since.elapsed() < WINDOW) {
            if self.loud { eprintln!("{:>8.2} мс узел {node}: просят {blocks:?}, вперёд {ahead}", l.since.elapsed().as_secs_f64() * 1e3) }
            let end = self.sizes[node as usize].div_ceil(PAGE as u64) as u32;
            l.touched.extend((blocks.start..(blocks.end + ahead).min(end)).map(|b| (node, b)));
            if !l.raised { l.raised = true; self.raise(l.node, l.program) }
        }
        ahead
    }

    fn finish(&self, l: Launch) { let _ = self.to_mind.lock().unwrap().send(l); }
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
        {
            let mut l = self.live.launches.lock().unwrap();
            match l.iter_mut().find(|l| l.pid == req.pid() && l.since.elapsed() < WINDOW) {
                Some(l) => { l.files.insert(node); }
                None => l.push(Launch { node, pid: req.pid(), since: Instant::now(), files: [node].into(), touched: vec![], raised: false, program: flags.0 & FOR_EXEC != 0 }),
            }
        }
        reply.opened(FileHandle(0), FopenFlags::FOPEN_KEEP_CACHE);
    }

    fn release(&self, _: &Request, ino: INodeNo, _: FileHandle, _: OpenFlags, _: Option<LockOwner>, _: bool, reply: ReplyEmpty) {
        reply.ok();
        let node = (ino.0 - 1) as u32;
        let mut l = self.live.launches.lock().unwrap();
        if let Some(k) = l.iter().position(|l| l.node == node) { let l = l.remove(k); self.live.finish(l) }
    }

    fn read(&self, _: &Request, ino: INodeNo, _: FileHandle, offset: u64, size: u32, _: OpenFlags, _: Option<LockOwner>, reply: ReplyData) {
        let node = (ino.0 - 1) as u32;
        let page = PAGE as u64;
        let (from, to) = ((offset / page) as u32, (offset + size as u64).div_ceil(page) as u32);
        let Some((len, places)) = self.live.pages(node, from..to) else { return reply.data(&[]) };
        let ahead = self.live.notice(node, from..from + places.len() as u32);
        let Some(got) = places.iter().map(|p| fetch(&self.live.desk, p)).collect::<Option<Vec<_>>>() else { return reply.error(Errno::EIO) };
        let bytes: Vec<u8> = got.iter().flat_map(|p| p.bytes()).copied().collect();
        let start = (offset % page) as usize;
        let end = (len.saturating_sub(from as u64 * page) as usize).min(start + size as usize).min(bytes.len());
        reply.data(bytes.get(start..end).unwrap_or(&[]));
        if ahead > 0 { let _ = self.live.to_carrier.lock().unwrap().send((node, to..to + ahead)); }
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

/// Носильщик: читает вперёд за тем, кто читает подряд.
fn carry(live: Arc<Live>, from: Receiver<(u32, std::ops::Range<u32>)>) {
    for (node, blocks) in from {
        let Some((_, places)) = live.pages(node, blocks.clone()) else { continue };
        let bytes: Vec<u8> = places.iter().map_while(|p| fetch(&live.desk, p)).flat_map(|p| p.bytes().to_vec()).collect();
        live.store(node, blocks.start, &bytes)
    }
}

/// Ум в своём потоке: учится на запусках, раз в минуту смотрит, что остыло. Запуски его не ждут.
fn think(live: Arc<Live>, from: Receiver<Launch>, taste: Taste) {
    loop {
        let done = match from.recv_timeout(Duration::from_secs(60)) {
            Ok(l) => learn(&live.shared, l.node, l.touched, l.program, now(), taste).map(|_| {
                let s = live.shared.read();
                if let Some(g) = s.groups.iter().find(|g| g.node == l.node) { println!("выучил {}: касаний {}, ступень {}, место {:?}, подъём {:?} мкс", s.path(l.node).display(), g.touched.len(), g.step, g.place, g.lift) }
            }),
            Err(RecvTimeoutError::Timeout) => tick(&live.shared, now(), taste).map(|_| ()),
            Err(RecvTimeoutError::Disconnected) => return,
        };
        if let Err(e) = done { eprintln!("ум: {e}") }
        if live.busy.load(Ordering::SeqCst) == 0 { live.desk.clear() }
        let late: Vec<Launch> = { let mut l = live.launches.lock().unwrap(); let k = l.iter().position(|l| l.since.elapsed() >= WINDOW); k.map(|k| l.remove(k)).into_iter().collect() };
        for l in late { live.finish(l) }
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
    let live = Arc::new(Live { shared, desk, sizes, voice: OnceLock::new(), launches: Default::default(), flow: Default::default(), to_mind: Mutex::new(send), to_carrier: Mutex::new(send_ahead), busy: AtomicUsize::new(0), loud: std::env::var_os("UIA_LOUD").is_some() });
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
    std::thread::spawn({ let live = live.clone(); move || carry(live, receive_ahead) });
    println!("готово");
    session.run()
}
