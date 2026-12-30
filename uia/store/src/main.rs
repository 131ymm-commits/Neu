use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;
use uia::mind::{Order, Taste, costs, foresee, roomy, settle, tick, weight};
use uia::store::{Kind, Shared, read_all};
use uia::{core::Entry, mount};

const HELP: &str = "uia pack ХРАНИЛИЩЕ ПАПКА [страниц-в-упаковке [суток-до-касания [base|file|near|both [blind]]]]   внести и уложить
uia mount ХРАНИЛИЩЕ КУДА [нс-за-байт-в-сутки]    показать папкой, учиться на запусках
uia check ХРАНИЛИЩЕ [ПАПКА]                      прочитать всё; с папкой — сверить с ней побайтно
uia unpack ХРАНИЛИЩЕ КУДА                        выложить обычными файлами
uia tick ХРАНИЛИЩЕ СУТОК                         как будто прошло столько суток
uia miss ХРАНИЛИЩЕ [СКОЛЬКО]                     сколько ждать страницу, которой нет наготове: на случайных
uia show ХРАНИЛИЩЕ                               что где лежит";

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let a: Vec<&str> = a.iter().map(String::as_str).collect();
    if let Err(e) = run(&a) { eprintln!("uia: {e}"); std::process::exit(1) }
}

fn number<T: std::str::FromStr>(x: Option<&&str>, or: T) -> io::Result<T> {
    x.map_or(Ok(or), |x| x.parse().map_err(|_| io::Error::other(format!("не число: {x}"))))
}

fn run(a: &[&str]) -> io::Result<()> {
    let mut taste = Taste::default();
    // новое хранилище заводит только `pack`: остальным опечатка в имени не должна подсунуть пустое
    let open = |dir: &str| if a[0] == "pack" || Path::new(dir).join("log").exists() { Shared::open(Path::new(dir)) } else { Err(io::Error::other(format!("здесь нет хранилища: {dir}"))) };
    match a {
        ["pack", dir, from, rest @ ..] => {
            taste.pack = number(rest.first(), taste.pack)?;
            taste.rest = number(rest.get(1), taste.rest)?;
            taste.blind = rest.get(3) == Some(&"blind");
            taste.order = match rest.get(2) { Some(&"file") => Order::File, Some(&"near") => Order::Near, Some(&"both") => Order::Both, _ => Order::Base };
            let t = Instant::now();
            let s = open(dir)?;
            s.add(Path::new(from))?;
            settle(&s, mount::now(), taste)?;
            foresee(&s)?;
            let (bytes, pages) = weight(&s.read());
            println!("{{\"bytes\": {bytes}, \"pages\": {pages}, \"place\": {}, \"seconds\": {:.1}}}", s.place()?, t.elapsed().as_secs_f64());
        }
        ["mount", dir, at, rest @ ..] => {
            taste.price = number(rest.first(), taste.price)?;
            mount::serve(open(dir)?, Path::new(at), taste)?
        }
        ["check", dir] => { let s = open(dir)?; each(&s, |_, _| Ok(()))?; println!("прочиталось всё") }
        ["check", dir, with] => {
            let s = open(dir)?;
            let mut n = 0;
            each(&s, |path, x| { n += 1; if std::fs::read(Path::new(with).join(path))? == x { Ok(()) } else { Err(io::Error::other(format!("разница: {}", path.display()))) } })?;
            println!("совпало файлов: {n}")
        }
        ["unpack", dir, to] => {
            let s = open(dir)?;
            for n in s.read().nodes.iter().enumerate().skip(1).filter(|n| n.1.kind == Kind::Dir).map(|n| n.0 as u32) { std::fs::create_dir_all(Path::new(to).join(s.read().path(n)))? }
            each(&s, |path, x| std::fs::File::create_new(Path::new(to).join(path))?.write_all(x))?;
            let g = s.read();
            for (k, n) in g.nodes.iter().enumerate().skip(1) {
                let p = Path::new(to).join(g.path(k as u32));
                match &n.kind {
                    Kind::Link(target) => std::os::unix::fs::symlink(target, p)?,
                    _ => std::fs::set_permissions(p, std::os::unix::fs::PermissionsExt::from_mode(n.mode & 0o7777))?,
                }
            }
        }
        ["tick", dir, days] => {
            let s = open(dir)?;
            if !roomy(&s)? { println!("свободного места меньше, чем занимает хранилище: ночная работа ждёт") }
            let n = tick(&s, mount::now() + number::<u64>(Some(days), 0)? * 86_400, taste)?;
            println!("переложено групп: {n}, место: {}", s.place()?)
        }
        ["miss", dir, rest @ ..] => {
            let s = open(dir)?;
            let g = s.read();
            let (n, mut x, mut took) = (g.src.len() as u64, 88172645463325252u64, Vec::new());
            if n == 0 { return Err(io::Error::other("в хранилище ни одной страницы")) }
            for _ in 0..number(rest.first(), 200)? {
                (x ^= x << 13, x ^= x >> 7, x ^= x << 17);
                let i = (x % n) as u32;
                if let Entry::At(l) = g.env.table[i as usize] { s.forget(l.pack) }
                let t = Instant::now();
                g.env.read(i as usize).ok_or_else(|| io::Error::other("страница не читается"))?;
                took.push(t.elapsed().as_micros() as u64)
            }
            took.sort();
            println!("{{\"страниц\": {}, \"мкс, середина\": {}, \"мкс, девять из десяти быстрее\": {}, \"мкс, худшая\": {}}}", took.len(), took[took.len() / 2], took[took.len() * 9 / 10], took[took.len() - 1]);
        }
        ["show", dir] => show(&open(dir)?)?,
        _ => { println!("{HELP}"); std::process::exit(2) }
    }
    Ok(())
}

/// Каждый файл хранилища, целиком.
fn each(s: &Shared, mut f: impl FnMut(&PathBuf, &[u8]) -> io::Result<()>) -> io::Result<()> {
    let g = s.read();
    for (k, n) in g.nodes.iter().enumerate() {
        let Kind::File { size, pages } = &n.kind else { continue };
        let path = g.path(k as u32);
        let mut x = g.find(pages).and_then(|p| read_all(&g.env.cells.desk, &p)).ok_or_else(|| io::Error::other(format!("не читается: {}", path.display())))?;
        x.truncate(*size as usize);
        f(&path, &x)?
    }
    Ok(())
}

fn show(s: &Shared) -> io::Result<()> {
    let place = s.place()?;
    let g = s.read();
    let (bytes, pages) = weight(&g);
    println!("файлов {}, байт {bytes}, разных страниц {pages}, место на диске {place}", g.nodes.iter().filter(|n| matches!(n.kind, Kind::File { .. })).count());
    let mut rows: std::collections::BTreeMap<String, (u64, u64, u32)> = Default::default();
    for p in g.env.cells.info.iter().flatten() {
        let f = p.spec.form;
        let r = rows.entry(format!("ступень {} {:?} ширина {} шаг {} строка {} слоёв {} вызовы {} образцов {}", p.spec.step, p.spec.codec, f.w, f.a, f.b, f.planes, f.calls, p.spec.base.len())).or_default();
        *r = (r.0 + p.spec.pages as u64 * 4096, r.1 + p.spec.len as u64, r.2 + 1);
    }
    for (k, (raw, len, n)) in rows { println!("{raw:>12} → {len:>11}  упаковок {n:>4}  {k}") }
    let mut terms: std::collections::BTreeMap<u64, (u64, u32)> = Default::default();
    for (p, q) in &g.quiet { if let Some(i) = &g.env.cells.info[*p as usize] { let t = terms.entry(q.1 - q.0).or_default(); *t = (t.0 + i.spec.len as u64, t.1 + 1) } }
    for (days, (len, n)) in terms { println!("покоя до глубины, суток {days}: упаковок {n}, байт {len}") }
    for r in &g.groups {
        let live = r.packs.iter().filter(|&&p| g.env.cells.info[p as usize].is_some()).count();
        let (place, lift) = costs(&g, r);
        println!("{}: касаний {}, ступень {}, место {place:?}, подъём {lift:?} мкс, упаковок {live}", g.path(r.node).display(), r.touched.len(), r.step);
    }
    println!("ещё как есть: {}", g.env.table.iter().filter(|e| matches!(e, Entry::Plain(_))).count());
    Ok(())
}
