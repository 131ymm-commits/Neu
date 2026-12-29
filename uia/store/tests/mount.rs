//! Живая среда под нагрузкой: смонтировать, читать из многих потоков подряд, вразбивку и через отображение в память,
//! пока ядро заставляют забывать прочитанное, а ум перекладывает. Всё совпадает побайтно, и никто не зависает.
//! Нужны права root и /dev/fuse; где их нет, проверка так и говорит и не считается пройденной молча.
use std::fs::{self, File};
use std::os::unix::fs::{FileExt, MetadataExt};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::time::{Duration, Instant};
use uia::mount::Flow;

struct Dice(u64);
impl Dice {
    fn roll(&mut self, n: u64) -> u64 { self.0 ^= self.0 << 13; self.0 ^= self.0 >> 7; self.0 ^= self.0 << 17; (self.0 >> 11) % n }
}

const EXE: &str = env!("CARGO_BIN_EXE_uia");

fn mounted(at: &Path) -> bool { fs::read_to_string("/proc/mounts").unwrap().contains(at.to_str().unwrap()) }

/// Снять, что бы ни случилось: упавшая проверка не должна оставить после себя висящую папку.
struct Up(Child, PathBuf, u64);
impl Drop for Up {
    fn drop(&mut self) {
        unsafe { libc::kill(self.0.id() as i32, libc::SIGTERM); }
        let t = Instant::now();
        while self.0.try_wait().unwrap().is_none() && t.elapsed() < Duration::from_secs(5) { std::thread::sleep(Duration::from_millis(20)) }
        let _ = self.0.kill();
        let _ = self.0.wait();
        if mounted(&self.1) { let _ = Command::new("umount").arg("-l").arg(&self.1).status(); }
    }
}

struct Bench { top: PathBuf, src: PathBuf, store: PathBuf, at: PathBuf, truth: Vec<Vec<u8>>, up: Up }

const NAMES: [&str; 4] = ["a", "b", "c", "d"];

/// Четыре файла и программа, уложенные и смонтированные. `None`, если на этой машине монтировать нельзя.
fn bench(name: &str) -> Option<Bench> {
    if unsafe { libc::getuid() } != 0 || !Path::new("/dev/fuse").exists() { println!("НЕ ПРОВЕРЕНО: нет прав root или /dev/fuse"); return None }
    let top = std::env::temp_dir().join(format!("uia-{name}-{}", std::process::id()));
    let _ = fs::remove_dir_all(&top);
    let (src, store, at) = (top.join("src"), top.join("store"), top.join("at"));
    for d in [&src, &at] { fs::create_dir_all(d).unwrap() }
    let mut d = Dice(17);
    let body: Vec<u8> = (0..3_000_001).map(|i| if i % 64 < 40 { (i / 64 % 251) as u8 } else { d.roll(256) as u8 }).collect();
    for (k, n) in NAMES.iter().enumerate() { fs::write(src.join(n), &body[k * 5000..body.len() - k * 777]).unwrap() }
    fs::copy("/bin/true", src.join("true")).unwrap();
    assert!(Command::new(EXE).args(["pack"]).args([&store, &src]).arg("64").stdout(Stdio::null()).status().unwrap().success());
    let mut up = Up(Command::new(EXE).arg("mount").args([&store, &at]).stdout(Stdio::null()).spawn().unwrap(), at.clone(), 0);
    let t = Instant::now();
    while !mounted(&at) { assert!(t.elapsed() < Duration::from_secs(10), "не смонтировалось"); std::thread::sleep(Duration::from_millis(10)) }
    up.2 = libc::minor(fs::metadata(&at).unwrap().dev()) as u64;          // номер соединения в ядре
    let truth = NAMES.iter().map(|n| fs::read(src.join(n)).unwrap()).collect();
    Some(Bench { top, src, store, at, truth, up })
}

fn forget() { fs::write("/proc/sys/vm/drop_caches", "3").unwrap() }

/// Ждать, пока `done` растёт. Пять секунд тишины — взаимная блокировка: читатели ждут среду, среда — страницы, которые
/// держат читатели, и даже убитая она не умирает. Развязывает их только обрыв соединения в ядре.
fn guard(done: &AtomicUsize, over: impl Fn() -> bool, up: &Up) {
    let (mut last, mut quiet) = (0, 0);
    while !over() {
        std::thread::sleep(Duration::from_millis(100));
        let now = done.load(Ordering::Relaxed);
        quiet = if now == last { quiet + 1 } else { 0 };
        last = now;
        if quiet < 50 { continue }
        eprintln!("ЗАВИСЛО после {now} чтений");
        let all = Path::new("/sys/fs/fuse/connections");
        if fs::read_dir(all).is_ok_and(|mut d| d.next().is_none()) { let _ = Command::new("mount").args(["-t", "fusectl", "fusectl"]).arg(all).status(); }
        fs::write(all.join(up.2.to_string()).join("abort"), "1").unwrap();
        unsafe { libc::kill(up.0.id() as i32, libc::SIGKILL); }
        let _ = Command::new("umount").arg("-l").arg(&up.1).status();
        let _ = fs::remove_dir_all(up.1.parent().unwrap());
        // не `panic!`: соседи ждут на общей черте и не дождались бы упавшего
        std::process::exit(101)
    }
}

/// У каждого файла один читатель, и просит он сразу весь холодный файл: ядро шлёт десятки просьб разом, и страницы,
/// которые среда хочет положить вперёд, уже ждут ответа. Если класть их возьмётся поток, отвечающий на просьбы,
/// все потоки станут ждать страниц, отдать которые больше некому.
#[test]
fn nobody_waits_for_himself() {
    let Some(b) = bench("chase") else { return };
    let (done, over) = (AtomicUsize::new(0), AtomicUsize::new(0));
    std::thread::scope(|s| {
        for k in 0..NAMES.len() {
            let (done, over, b) = (&done, &over, &b);
            s.spawn(move || {
                for _ in 0..60 {
                    forget();
                    assert!(fs::read(b.at.join(NAMES[k])).unwrap() == b.truth[k]);
                    done.fetch_add(1, Ordering::Relaxed);
                }
                over.fetch_add(1, Ordering::Relaxed);
            });
        }
        guard(&done, || over.load(Ordering::Relaxed) == NAMES.len(), &b.up);
    });
    drop(b.up);
    fs::remove_dir_all(b.top).unwrap();
}

/// Чтение вперёд без ядра: читатель идёт подряд, а те, кто готовит, отстают. Каждая страница готовится один раз и до
/// того, как её попросят, придержанная лежит внутри подготовленного, а просьб почти нет. Прыжки вперёд не готовят ничего.
#[test]
fn reads_ahead() {
    let mut d = Dice(5);
    for round in 0..400 {
        let n = 1 + d.roll(20_000) as u32;
        let (late, start) = (if round % 2 == 0 { 0 } else { d.roll(60) as u32 }, d.roll(n as u64) as u32);
        let (mut f, mut ready, mut seen, mut asked) = (Flow::default(), vec![u32::MAX; n as usize], vec![false; n as usize], 0);
        for p in start..n {
            if ready[p as usize] <= p { continue }
            asked += 1;
            seen[p as usize] = true;
            let Some((r, hold)) = f.step(p..p + 1, 1024) else { continue };
            assert!(r.start > p && r.contains(&hold) && r.len() <= 2048, "{p}: {r:?}, придержана {hold}");
            for q in r.filter(|q| *q < n) {
                assert!(!seen[q as usize], "страница {q} готовится второй раз или после просьбы");
                seen[q as usize] = true;
                if q != hold { ready[q as usize] = p + late }
            }
        }
        assert!(asked <= (16 + (n - start) / 512) * (late + 1), "страниц {}, отстают на {late}, просьб {asked}", n - start);
    }
    let mut f = Flow::default();
    for k in 1..5000 { let a = 3000 * k + d.roll(900) as u32; assert!(f.step(a..a + 1, 1024).is_none()) }
}

#[test]
fn many_readers() {
    let Some(b) = bench("many") else { return };
    let Bench { top, src, store, at, truth, up } = b;
    let (stop, done) = (AtomicBool::new(false), AtomicUsize::new(0));
    let start = Instant::now();
    std::thread::scope(|s| {
        for k in 0..12u64 {
            let (truth, stop, done, at) = (&truth, &stop, &done, &at);
            s.spawn(move || {
                let mut d = Dice(1000 + k);
                while !stop.load(Ordering::Relaxed) {
                    let n = d.roll(4) as usize;
                    let (f, want) = (File::open(at.join(NAMES[n])).unwrap(), &truth[n]);
                    match k % 3 {
                        0 => assert_eq!(fs::read(at.join(NAMES[n])).unwrap(), *want),
                        1 => for _ in 0..40 {
                            let from = d.roll(want.len() as u64) as usize;
                            let mut b = vec![0; 1 + d.roll(20_000) as usize];
                            let got = f.read_at(&mut b, from as u64).unwrap();
                            assert_eq!(b[..got], want[from..want.len().min(from + b.len())][..got]);
                            assert!(got > 0);
                        },
                        _ => unsafe {
                            use std::os::fd::AsRawFd;
                            let p = libc::mmap(std::ptr::null_mut(), want.len(), libc::PROT_READ, libc::MAP_PRIVATE, f.as_raw_fd(), 0);
                            assert_ne!(p, libc::MAP_FAILED);
                            let m = std::slice::from_raw_parts(p as *const u8, want.len());
                            for _ in 0..200 { let i = d.roll(want.len() as u64) as usize; assert_eq!(m[i], want[i]) }
                            libc::munmap(p, want.len());
                        },
                    }
                    assert_eq!(f.metadata().unwrap().len(), want.len() as u64, "длина файла изменилась");
                    done.fetch_add(1, Ordering::Relaxed);
                }
            });
        }
        s.spawn(|| while !stop.load(Ordering::Relaxed) {
            forget();
            assert!(Command::new(at.join("true")).status().unwrap().success());
            std::thread::sleep(Duration::from_millis(60));
        });
        guard(&done, || start.elapsed() > Duration::from_secs(12), &up);
        stop.store(true, Ordering::Relaxed);
    });
    let n = done.load(Ordering::Relaxed);
    println!("чтений {n}");
    assert!(n > 200, "мало чтений: {n}");
    drop(up);
    assert!(!mounted(&at));
    // ум за это время учился; хранилище цело
    assert!(Command::new(EXE).arg("check").args([&store, &src]).stdout(Stdio::null()).status().unwrap().success());
    fs::remove_dir_all(top).unwrap();
}
