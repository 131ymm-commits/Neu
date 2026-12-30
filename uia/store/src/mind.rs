//! Ум: какой вид у данных, каким кодеком и в каком порядке их укладывать, что держать наготове и когда это убрать.
//! Ошибиться он может только в цене: сохранность держится на сверке в `store`, что бы он ни попросил.
use crate::codec::{Codec, Effort, LZMA_CODE, LZMA_FOURS, LZMA_TEXT};
use crate::core::{Entry, rule};
use crate::elf::first_pages;
use crate::forms::{AS_IS, CALLS, Form, Run, guesses, row};
use crate::store::{BRISK, COPY, Choice, Desk, Group, HOME, Kind, Note, PAGE, Pack, Shared, Store, read_all, sample, together, work};
use std::collections::{HashMap, HashSet};
use std::io;
use std::sync::Arc;
use std::sync::atomic::Ordering;

/// Ручки, которые остаются человеку.
#[derive(Clone, Copy, Debug)]
pub struct Taste {
    /// Страниц в плотной упаковке: больше — плотнее и дольше поднимать.
    pub pack: usize,
    /// Сколько наносекунд ожидания стоит один байт, пролежавший сутки: чем дороже, тем скорее уходят быстрые копии.
    pub price: u64,
    /// Раз во сколько суток, по-вашему, понадобится холодное: чем реже, тем плотнее и медленнее кодек дома.
    pub rest: u64,
    pub order: Order,
    /// Не искать вид данных. Нужно, чтобы измерить, сколько он даёт.
    pub blind: bool,
}

/// Как раскладывать холодное: по файлам; похожие куски рядом; по файлам, но со ссылкой на похожую упаковку.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Order { File, Near, Base, Both }
/// При этих ценах быстрая копия большой программы живёт без дела от недели до нескольких месяцев.
impl Default for Taste { fn default() -> Self { Taste { pack: 256, price: 4, rest: 180, order: Order::Base, blind: false } } }

/// Сколько страниц подряд двигаются вместе при раскладке холодного.
const UNIT: usize = 16;
/// Сколько страниц в быстрой упаковке.
const QUICK: usize = 64;
/// Ступень группы: нужное ей наготове — в быстрых копиях или в быстром доме. Ноль — в плотном.
const READY: u8 = 1;
const DAY: u64 = 86_400;
/// Столько суток — всё равно что никогда.
const NEVER: u64 = 1 << 20;
const HOUR: u64 = 3600;

fn unread() -> io::Error { io::Error::other("страница не читается") }

/// Уложить по-настоящему и посчитать цену: подъём (измеренный) плюс место за `rest` суток, как `hold`.
fn try_on(x: &[u8], runs: &[Run], form: Form, codec: Codec, base: &[Arc<Pack>], how: Effort, look: &Look) -> Option<(u64, u64, Choice)> {
    let mut y = x.to_vec();
    form.apply(&mut y, runs);
    let base = if codec.takes_base() { base } else { &[] };
    let known = sample(base, form, look.desk)?;
    let bytes = codec.pack(&y, &known, how);
    let busy = work();
    let back = codec.unpack(&bytes, y.len(), &known).map(|mut b| { form.undo(&mut b, runs); b });
    // образцы тоже придётся поднять
    let lift = (work() - busy) * (1 + base.len() as u64);
    // чего не распаковать, того не предлагать; остальное проверит хранилище
    let cost = if back.is_some_and(|b| b == x) { lift + look.rent(bytes.len()) } else { u64::MAX };
    Some((cost, lift, Choice { form, codec, bytes, base: base.iter().map(|b| b.id).collect() }))
}

/// Чем смотрит ум: рабочий стол и вкус хозяина.
struct Look<'a> { desk: &'a Desk, taste: Taste }
impl Look<'_> { fn rent(&self, bytes: usize) -> u64 { bytes as u64 * self.taste.price * self.taste.rest } }

/// Лучшая укладка из каталога: на пробе — сперва вид, потом кодек; целиком — победитель, а при образцах — каждый вид,
/// потому что проба образцов не видит. «Как есть» тоже в каталоге, поэтому хуже исходного не станет. Первое в ответе —
/// измеренный подъём, нс.
fn best(x: &[u8], runs: &[Run], forms: &[Form], codecs: &[Codec], base: &[Arc<Pack>], look: &Look) -> Option<(u64, Choice)> {
    const PART: usize = 16 * PAGE;
    let (mut form, mut codec) = (forms[0], codecs[0]);
    if forms.len() * codecs.len() > 1 {
        // проба: до четырёх отрезков по 64 КиБ из разных мест
        let from: Vec<usize> = if x.len() > 4 * PART { (0..4).map(|k| k * (x.len() - PART) / 3 / PAGE * PAGE).collect() } else { (0..x.len()).step_by(PART).collect() };
        let part: Vec<u8> = from.iter().flat_map(|&a| x[a..x.len().min(a + PART)].iter().copied()).collect();
        let bases: Vec<Run> = from.iter().map(|&a| Run { len: (x.len() - a).min(PART) as u32, base: base_at(runs, a) }).collect();
        let cost = |f: Form, c: Codec| try_on(&part, &bases, f, c, &[], Effort::Quick, look).map_or(u64::MAX, |t| t.0);
        form = *forms.iter().min_by_key(|&&f| cost(f, codec)).unwrap();
        codec = *codecs.iter().min_by_key(|&&c| cost(form, c)).unwrap();
    }
    let mut last = vec![(form, codec)];
    if !base.is_empty() {
        let with = if codec.takes_base() { codec } else { *codecs.iter().find(|c| c.takes_base())? };
        last.extend(forms.iter().map(|&f| (f, with)));
        last.dedup();
    }
    // предсказатель текста учится по ходу дела, и короткая проба к нему несправедлива
    if codecs[0] == Codec::Ppm && codec != Codec::Ppm { last.push((form, Codec::Ppm)) }
    let (cost, lift, made) = last.into_iter().filter_map(|(f, c)| try_on(x, runs, f, c, base, Effort::Full, look)).min_by_key(|c| c.0)?;
    Some(if cost < look.rent(x.len()) { (lift, made) } else { (0, Choice { form: AS_IS, codec: Codec::Raw, bytes: x.to_vec(), base: vec![] }) })
}

fn base_at(runs: &[Run], at: usize) -> u64 {
    let mut start = 0;
    for r in runs {
        if at < start + r.len as usize { return r.base + (at - start) as u64 }
        start += r.len as usize;
    }
    0
}

/// Вид куска: какой из предложенных решёткой сдвигов лучше ужимается быстрым кодеком. Чуть лучше — не считается.
fn shape(x: &[u8]) -> Form {
    let size = |f: Form| { let mut y = x.to_vec(); f.apply(&mut y, &[Run { len: x.len() as u32, base: 0 }]); zstd::bulk::compress(&y, 3).unwrap().len() };
    let plain = size(AS_IS);
    let (s, f) = guesses(x).into_iter().filter(|f| *f != AS_IS && !f.calls).map(|f| (size(f), f)).min_by_key(|s| s.0).unwrap_or((plain, AS_IS));
    if s * 100 < plain * 95 { f } else { AS_IS }
}

fn is_text(x: &[u8]) -> bool {
    let odd = x.iter().filter(|&&c| c < 9 || (c > 13 && c < 32) || c == 127).count();
    odd * 100 < x.len()
}

/// Приметы содержания, не зависящие от сдвига: наименьшие хеши окон по 8 байт в каждом из 32 ведёрок.
fn marks(x: &[u8]) -> [u64; 32] {
    let mut m = [u64::MAX; 32];
    for w in x.windows(8) {
        let v = u64::from_le_bytes(w.try_into().unwrap());
        if v == v.rotate_left(8) { continue }  // восемь одинаковых байтов ни о чём не говорят
        let h = (v ^ v >> 32).wrapping_mul(0x9E37_79B9_7F4A_7C15);
        let h = (h ^ h >> 29).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        let k = (h >> 59) as usize;
        m[k] = m[k].min(h);
    }
    m
}

/// Порядок кусков: похожие рядом. Новый кусок встаёт к первому, с которым у него больше всего общих примет, а
/// непохожий ни на кого — вслед за предыдущим куском своего файла. Второе в ответе — где начинается новое.
fn line_up(units: &[([u64; 32], bool)]) -> Vec<(usize, bool)> {
    let n = units.len();
    let (mut seen, mut lead): (HashMap<u64, usize>, Vec<usize>) = (HashMap::new(), Vec::with_capacity(n));
    let (mut tail, mut next, mut fresh): (Vec<usize>, Vec<Option<usize>>, Vec<bool>) = ((0..n).collect(), vec![None; n], vec![false; n]);
    let mut last = None;  // конец всей цепи
    for u in 0..n {
        let (m, follows) = &units[u];
        let mut votes: Vec<usize> = m.iter().filter(|&&h| h != u64::MAX).filter_map(|h| seen.get(h).copied()).collect();
        votes.sort();
        let friend = votes.chunk_by(|a, b| a == b).max_by_key(|c| c.len()).filter(|c| c.len() >= 3).map(|c| c[0]);
        let before = |l: usize| tail[l];
        let after = match friend {
            Some(l) => { lead.push(l); Some(before(l)) }
            None => {
                lead.push(u);
                fresh[u] = !follows;
                if *follows && u > 0 { Some(before(lead[u - 1])) } else { last }
            }
        };
        if let Some(a) = after { next[u] = next[a]; next[a] = Some(u); if last == Some(a) { last = Some(u) } } else { last = Some(u) }
        if let Some(l) = friend { tail[l] = u }
        for h in m { if *h != u64::MAX { seen.entry(*h).or_insert(lead[u]); } }
    }
    let (mut out, mut at) = (Vec::with_capacity(n), if n > 0 { Some(0) } else { None });
    while let Some(u) = at { out.push((u, fresh[u])); at = next[u] }
    out
}

/// Одна будущая упаковка дома: страницы, вид, текст ли, и какие из прежних упаковок взять образцами.
struct Job { pages: Vec<u32>, form: Form, text: bool, base: Vec<usize> }

/// Кому подражать: две прежние упаковки, с которыми больше всего общих примет, если общего хотя бы пятая часть.
/// Сама она тогда образцом не будет, чтобы за страницей не ходить дальше одного шага.
fn choose_bases(jobs: &mut [Job], marks: &[Vec<[u64; 32]>]) {
    let mut seen: HashMap<u64, usize> = HashMap::new();
    for (j, m) in marks.iter().enumerate() {
        let all: Vec<u64> = m.iter().flatten().copied().filter(|&h| h != u64::MAX).collect();
        let mut votes: HashMap<usize, usize> = HashMap::new();
        for h in &all { if let Some(&k) = seen.get(h) { *votes.entry(k).or_default() += 1 } }
        let mut votes: Vec<(usize, usize)> = votes.into_iter().map(|(k, n)| (n, k)).collect();
        votes.sort_by_key(|v| (std::cmp::Reverse(v.0), v.1));
        votes.truncate(2);
        if votes.iter().map(|v| v.0).sum::<usize>() * 5 > all.len() {
            // ближе к началу упаковки — самый похожий; кто даёт меньше двадцатой части, своего подъёма не стоит
            votes.retain(|v| v.0 * 20 > all.len());
            jobs[j].base = votes.iter().rev().map(|v| v.1).collect();
        } else {
            for h in all { seen.entry(h).or_insert(j); }
        }
    }
}

/// Разложить страницы по будущим упаковкам: куски одного вида вместе, порядок — по вкусу. Второе в ответе — приметы кусков.
#[allow(clippy::type_complexity)]
fn plan(shared: &Shared, pages: &[u32], taste: Taste) -> io::Result<(Vec<Job>, Vec<Vec<[u64; 32]>>)> {
    let desk = shared.desk();
    let units: Vec<Vec<u32>> = {
        let s = shared.read();
        let near = |a: &u32, b: &u32| { let (p, q) = (s.src[*a as usize], s.src[*b as usize]); p.node == q.node && p.block + 1 == q.block };
        pages.chunk_by(near).flat_map(|r| r.chunks(UNIT)).map(|u| u.to_vec()).collect()
    };
    // что это за кусок: вид, текст ли, приметы
    let seen = together(units.len(), |k| {
        let places = shared.read().find(&units[k])?;
        let x = read_all(&desk, &places)?;
        Some((if taste.blind { AS_IS } else { shape(&x) }, is_text(&x), marks(&x)))
    }).into_iter().collect::<Option<Vec<_>>>().ok_or_else(unread)?;
    // Главы: каждая — полстола соседей по папке. Похожее для мелкого файла ищется в своей главе, иначе соседи разошлись бы по
    // разным упаковкам и чтение папки подряд поднимало бы их заново ради каждого файла. Упаковки главы умещаются на столе, пока
    // видов данных в ней немного: у каждого вида они свои. Большие файлы — вне глав: похожее в них ищется везде, и подряд
    // такие читать дороже
    let (half, mut load) = (desk.room.load(Ordering::Relaxed) / PAGE / 2 + 1, 0);
    let chapter: Vec<usize> = {
        let s = shared.read();
        let node = |u: &Vec<u32>| s.src[u[0] as usize].node;
        units.chunk_by(|a, b| node(a) == node(b)).flat_map(|file| {
            let len: usize = file.iter().map(Vec::len).sum();
            let small = len * 4 <= taste.pack;
            if small { load += len }
            std::iter::repeat_n(if small { 1 + load / half } else { 0 }, file.len())
        }).collect()
    };
    // куски одного вида — вместе; редкие виды отдельной стопки не стоят
    let mut piles: HashMap<(Form, bool), Vec<usize>> = HashMap::new();
    for (k, (f, text, _)) in seen.iter().enumerate() { piles.entry((*f, *text)).or_default().push(k) }
    let rare: Vec<_> = piles.iter().filter(|(k, v)| k.0 != AS_IS && v.len() < 16).map(|(k, _)| *k).collect();
    for r in rare { let v = piles.remove(&r).unwrap(); piles.entry((AS_IS, r.1)).or_default().extend(v) }
    let mut piles: Vec<_> = piles.into_iter().collect();
    piles.sort_by_key(|p| p.1.iter().min().copied());
    let node = |k: usize| shared.read().src[units[k][0] as usize].node;
    let (mut jobs, mut notes): (Vec<Job>, Vec<Vec<[u64; 32]>>) = (vec![], vec![]);
    for ((form, text), mut pile) in piles {
        let near = matches!(taste.order, Order::Near | Order::Both);
        pile.sort_by_key(|&k| (if near { chapter[k] } else { 0 }, k));
        let follows = |j: usize| j > 0 && node(pile[j - 1]) == node(pile[j]);
        let line: Vec<(usize, bool)> = if near {
            let mut from = 0;
            pile.chunk_by(|&a, &b| chapter[a] == chapter[b]).flat_map(|part| {
                let first = from;
                from += part.len();
                line_up(&part.iter().zip(first..).map(|(&k, j)| (seen[k].2, follows(j))).collect::<Vec<_>>()).into_iter().map(move |(j, fresh)| (first + j, fresh))
            }).collect()
        } else {
            (0..pile.len()).map(|j| (j, !follows(j))).collect()
        };
        for (n, &(j, fresh)) in line.iter().enumerate() {
            let k = pile[j];
            let full = |j: &Job| j.pages.len() + units[k].len() > taste.pack || (fresh && j.pages.len() * 2 > taste.pack);
            if n == 0 || full(jobs.last().unwrap()) { jobs.push(Job { pages: vec![], form, text, base: vec![] }); notes.push(vec![]) }
            jobs.last_mut().unwrap().pages.extend(&units[k]);
            notes.last_mut().unwrap().push(seen[k].2);
        }
    }
    Ok((jobs, notes))
}

/// Чем уложить упаковку дома: каталог видов и кодеков — по тому, что в ней лежит.
fn choose(x: &[u8], runs: &[Run], job: &Job, base: &[Arc<Pack>], look: &Look) -> Option<(u64, Choice)> {
    let mut forms = vec![job.form];
    if job.form == AS_IS && !job.text && !look.taste.blind { forms.push(CALLS) }
    if let Some(b) = row(x, job.form) { forms.push(Form { b, ..job.form }) }
    let codecs: &[Codec] = if job.text { &[Codec::Ppm, LZMA_TEXT] } else { &[LZMA_CODE, LZMA_TEXT, LZMA_FOURS, Codec::Ppm] };
    best(x, runs, &forms, codecs, base, look)
}

/// Уложить плотно всё, что ещё лежит как есть.
pub fn settle(shared: &Shared, now: u64, taste: Taste) -> io::Result<()> {
    let desk = shared.desk();
    let loose: Vec<u32> = { let s = shared.read(); (0..s.src.len() as u32).filter(|&i| matches!(s.env.table[i as usize], Entry::Plain(_))).collect() };
    let (mut jobs, notes) = plan(shared, &loose, taste)?;
    if matches!(taste.order, Order::Base | Order::Both) { choose_bases(&mut jobs, &notes) }
    // сперва те, кому подражают, потом подражатели
    let mut known: HashMap<usize, u32> = HashMap::new();
    for turn in [false, true] {
        let turn_jobs: Vec<usize> = (0..jobs.len()).filter(|&j| !jobs[j].base.is_empty() == turn).collect();
        let lists: Vec<Vec<u32>> = turn_jobs.iter().map(|&j| jobs[j].pages.clone()).collect();
        let (packs, moved) = shared.lay(&lists, |_| HOME, |s, j, runs| {
            let job = &jobs[turn_jobs[j]];
            let base: Vec<_> = job.base.iter().map(|b| s.env.cells.info[known[b] as usize].clone()).collect::<Option<_>>()?;
            Some(choose(&read_all(&desk, &s.find(&job.pages)?)?, runs, job, &base, &Look { desk: &desk, taste })?.1)
        })?;
        if moved != lists.iter().map(Vec::len).sum() { return Err(io::Error::other("не всё уложенное прочлось обратно")) }
        known.extend(turn_jobs.into_iter().zip(packs));
    }
    let mut packs: Vec<u32> = known.into_values().collect();
    packs.sort();
    hush(shared, HashMap::from([((now / DAY, now / DAY + taste.rest / 4), packs)]))
}

/// Разложить страницы по будущим упаковкам не больше `most`: одного вида вместе, внутри — в порядке касания.
fn sort_out(s: &Store, pages: &[u32], most: usize) -> Vec<(Form, Vec<u32>)> {
    let form = |i: u32| s.home[i as usize].and_then(|l| s.env.cells.info[l.pack as usize].as_ref()).map_or(AS_IS, |p| Form { b: 0, calls: false, ..p.spec.form });
    let mut piles: Vec<(Form, Vec<u32>)> = Vec::new();
    for &i in pages {
        let f = form(i);
        match piles.iter_mut().find(|p| p.0 == f) { Some(p) => p.1.push(i), None => piles.push((f, vec![i])) }
    }
    piles.into_iter().flat_map(|(f, p)| p.chunks(most).map(|c| (f, c.to_vec())).collect::<Vec<_>>()).collect()
}

/// Упаковки, где живут эти страницы.
fn homes(s: &Store, pages: &[u32]) -> Vec<u32> {
    let mut h: Vec<u32> = pages.iter().filter_map(|&i| s.home[i as usize]).map(|l| l.pack).collect();
    h.sort();
    h.dedup();
    h
}

/// Уложить дома то, что нужно само по себе: без образцов, чтобы не поднимать лишнего.
fn apart(x: &[u8], runs: &[Run], form: Form, look: &Look) -> Option<Choice> {
    let forms = if form == AS_IS && !look.taste.blind { vec![AS_IS, CALLS] } else { vec![form] };
    Some(best(x, runs, &forms, &[LZMA_CODE, LZMA_TEXT, LZMA_FOURS, Codec::Ppm], &[], look)?.1)
}

/// Уложить то, что должно быть наготове.
fn brisk(x: &[u8], runs: &[Run], form: Form, look: &Look) -> Option<Choice> { Some(best(x, runs, &[form], &[Codec::Zstd], &[], look)?.1) }

/// Кто из страниц живёт в плотном доме, а кто — в быстром.
fn split(s: &Store, pages: &[u32]) -> (Vec<u32>, Vec<u32>) {
    pages.iter().partition(|&&i| !s.home[i as usize].and_then(|l| s.env.cells.info[l.pack as usize].as_ref()).is_some_and(|p| p.spec.step == BRISK))
}

/// Собрано ли нужное вместе: лишнего поднимается меньше, чем нужного, или всё поднимут разом четыре ядра. Программе этого
/// мало: ждать из глубины она не должна ничего.
fn gathered(s: &Store, pages: &[u32], program: bool, taste: Taste) -> bool {
    let sizes: Vec<usize> = homes(s, pages).iter().filter_map(|&p| s.env.cells.info[p as usize].as_ref()).map(|p| p.spec.pages as usize).collect();
    let lifted = sizes.iter().sum::<usize>();
    (lifted < 2 * pages.len() || lifted <= 4 * taste.pack) && !(program && sizes.iter().any(|&n| n > taste.pack))
}

/// Собрать дом: страницы, которые нужны вместе, переезжают в свои упаковки, плотные или быстрые, а прежние укладываются
/// заново без них. Поднимать меньше упаковок, чем занимают эти страницы, не позволит никакая раскладка (`hot_lower`), а
/// эта поднимает ровно столько (`hot_reached`). Образцы остаются как были: на них опираются другие. Остаётся и упаковка,
/// которая потеряла горстку страниц: прежние копии в ней дешевле новой укладки.
fn gather(shared: &Shared, pages: &[u32], step: u8, taste: Taste) -> io::Result<()> {
    let desk = shared.desk();
    let (jobs, old) = {
        let s = shared.read();
        let old = homes(&s, pages);
        let packs: Vec<Arc<Pack>> = old.iter().filter_map(|&p| s.env.cells.info[p as usize].clone()).collect();
        let hot: HashSet<u32> = pages.iter().copied().collect();
        // сколько страниц упаковка уже потеряла и сколько теряет сейчас: горстка за горсткой — уже не горстка
        let mut gone: HashMap<u32, usize> = packs.iter().map(|p| (p.id, p.spec.pages as usize)).collect();
        for (i, l) in s.home.iter().enumerate() { if let Some(l) = l && !hot.contains(&(i as u32)) && let Some(n) = gone.get_mut(&l.pack) { *n -= 1 } }
        let mut rest: HashMap<u32, Vec<(u32, u32)>> = packs.iter().filter(|p| gone[&p.id] * 16 >= p.spec.pages as usize && !s.leaned_on(p.id)).map(|p| (p.id, vec![])).collect();
        for (i, l) in s.home.iter().enumerate() { if let Some(l) = l && !hot.contains(&(i as u32)) && let Some(r) = rest.get_mut(&l.pack) { r.push((l.at, i as u32)) } }
        let mut jobs: Vec<(Form, Vec<u32>, Option<Arc<Pack>>)> = sort_out(&s, pages, if step == BRISK { QUICK } else { taste.pack }).into_iter().map(|(f, p)| (f, p, None)).collect();
        for p in packs {
            let Some(mut r) = rest.remove(&p.id) else { continue };
            r.sort();
            if !r.is_empty() { jobs.push((p.spec.form, r.into_iter().map(|x| x.1).collect(), Some(p))) }
        }
        (jobs, old)
    };
    let lists: Vec<Vec<u32>> = jobs.iter().map(|j| j.1.clone()).collect();
    let (packs, _) = shared.lay(&lists, |j| jobs[j].2.as_ref().map_or(step, |p| p.spec.step), |s, j, runs| {
        let x = read_all(&desk, &s.find(&lists[j])?)?;
        let look = Look { desk: &desk, taste };
        match &jobs[j].2 {
            Some(p) => Some(best(&x, runs, &[p.spec.form], &[p.spec.codec], &p.base, &look)?.1),
            None if step == BRISK => brisk(&x, runs, jobs[j].0, &look),
            None => apart(&x, runs, jobs[j].0, &look),
        }
    })?;
    // к остаткам по-прежнему никто не подходил
    let mut quiet: HashMap<(u64, u64), Vec<u32>> = HashMap::new();
    for (job, k) in jobs.iter().zip(packs) { if let Some(q) = job.2.as_ref().and_then(|p| shared.read().quiet.get(&p.id).copied()) { quiet.entry(q).or_default().push(k) } }
    hush(shared, quiet)?;
    shared.retire(&old)?;
    Ok(())
}

/// Глубина: к чему давно не подходили, переезжает в большие упаковки, похожее к похожему. Первый взгляд — через четверть
/// срока `rest`. Пробные укладки каждого вида говорят, сколько места вернётся и насколько дольше станет подъём, а дальше
/// то же правило: пора, когда лежание обошлось дороже подъёма. Уложив всё, среда сверяет место на деле и, если его не
/// убавилось, оставляет всё как было. Нужное программам остаётся дома, сколько бы они ни стояли.
fn deepen(shared: &Shared, now: u64, taste: Taste) -> io::Result<usize> {
    let (desk, day, deep) = (shared.desk(), now / DAY, Taste { pack: taste.pack * 16, order: Order::Near, ..taste });
    let look = Look { desk: &desk, taste };
    let needed: HashSet<u32> = { let s = shared.read(); s.groups.iter().filter(|g| s.runs_as_program(g.node)).flat_map(|g| s.pages_of(&g.touched)).collect() };
    // страницы, которым пора: по записи об упаковке, где они живут
    let due = |long: &dyn Fn(u32, (u64, u64)) -> u64| -> Vec<u32> {
        let s = shared.read();
        let ripe = |i: &u32| s.home[*i as usize].is_some_and(|l| s.quiet.get(&l.pack).is_some_and(|&q| long(l.pack, q) <= day));
        (0..s.src.len() as u32).filter(|i| ripe(i) && !needed.contains(i)).collect()
    };
    // горстка страниц большой упаковки не составит
    let few = |pages: &[u32]| pages.len() < deep.pack / 4;
    let pages = due(&|_, q| q.1);
    if few(&pages) { return Ok(0) }
    let mut wait: HashMap<u32, u64> = HashMap::new();
    let (mut jobs, _) = plan(shared, &pages, deep)?;
    for pile in jobs.chunk_by(|a, b| (a.form, a.text) == (b.form, b.text)) {
        // до четырёх проб из разных мест стопки
        let some: Vec<&Job> = (0..pile.len().min(4)).map(|k| &pile[(2 * k + 1) * pile.len() / (2 * pile.len().min(4))]).collect();
        let tried = together(some.len(), |k| {
            let (s, pages) = (shared.read(), &some[k].pages);
            let (lift, made) = choose(&read_all(&desk, &s.find(pages)?)?, &s.runs(pages), some[k], &[], &look)?;
            Some((share(&s, pages), made.bytes.len() as u64, lift))
        }).into_iter().collect::<Option<Vec<_>>>().ok_or_else(unread)?;
        let sum = |f: fn(&(u64, u64, u64)) -> u64| tried.iter().map(f).sum::<u64>();
        // рядом — подъём из нынешнего дома, и тоже без диска: пробная упаковка на диске ещё не лежит
        let near = some.iter().flat_map(|j| homes(&shared.read(), &j.pages[..1])).map(|p| shared.toil(p)).sum();
        let (longer, back) = (sum(|t| t.2).saturating_sub(near), sum(|t| t.0).saturating_sub(sum(|t| t.1)) * taste.price);
        // столько суток лежание дешевле подъёма; если место не вернётся вовсе, пора не наступит никогда
        let days = longer.checked_div(back).unwrap_or(NEVER).min(NEVER);
        for j in pile { for p in homes(&shared.read(), &j.pages) { let w = wait.entry(p).or_default(); *w = days.max(*w) } }
    }
    let ready = due(&|p, q| q.0 + wait.get(&p).copied().unwrap_or(NEVER));
    let none = few(&ready);
    // остальным — срок следующего взгляда. Кому переезд не выгоден, те думают о нём снова, простояв ещё столько же: рядом
    // могло лечь похожее
    let again = |since: u64| day + (day - since).max(taste.rest / 4);
    let mut later: HashMap<(u64, u64), Vec<u32>> = HashMap::new();
    { let s = shared.read(); for (&p, &w) in &wait { if let Some(q) = s.quiet.get(&p) { if w == NEVER || (none && q.0 + w <= day) { later.entry((q.0, again(q.0))).or_default().push(p) } else if q.0 + w > day { later.entry((q.0, q.0 + w)).or_default().push(p) } } } }
    hush(shared, later)?;
    if none { return Ok(0) }
    if ready.len() < pages.len() { jobs = plan(shared, &ready, deep)?.0 }
    // кто живёт среди них, переселяется к себе, сперва нужное программам: иначе прежние упаковки держались бы из-за горстки
    // страниц. Место вернут только те прежние, на которые никто из остающихся не опирается
    let old = homes(&shared.read(), &ready);
    let (left, kept, back) = {
        let s = shared.read();
        let (goes, moves): (HashSet<u32>, HashSet<u32>) = (old.iter().copied().collect(), ready.iter().copied().collect());
        let left = |keep: bool| sort_out(&s, &(0..s.src.len() as u32).filter(|i| needed.contains(i) == keep && !moves.contains(i) && s.home[*i as usize].is_some_and(|l| goes.contains(&l.pack))).collect::<Vec<_>>(), taste.pack);
        let (mut a, b) = (left(true), left(false));
        let kept = a.len();
        a.extend(b);
        let leaned: HashSet<u32> = s.env.cells.info.iter().flatten().filter(|p| !goes.contains(&p.id)).flat_map(|p| p.spec.base.iter().copied()).collect();
        (a, kept, old.iter().filter(|p| !leaned.contains(p)).filter_map(|&p| s.env.cells.info[p as usize].as_ref()).map(|p| p.spec.len as u64).sum::<u64>())
    };
    let lists: Vec<Vec<u32>> = jobs.iter().map(|j| j.pages.clone()).chain(left.iter().map(|j| j.1.clone())).collect();
    let laid = shared.lay_if(&lists, |_| HOME, |s, j, runs| {
        let x = read_all(&desk, &s.find(&lists[j])?)?;
        if j < jobs.len() { Some(choose(&x, runs, &jobs[j], &[], &look)?.1) } else { apart(&x, runs, left[j - jobs.len()].0, &look) }
    }, |new| new < back)?;
    // все вместе места не вернут
    let Some((packs, _)) = laid else {
        let mut later: HashMap<(u64, u64), Vec<u32>> = HashMap::new();
        { let s = shared.read(); for p in old { if let Some(q) = s.quiet.get(&p) { later.entry((q.0, again(q.0))).or_default().push(p) } } }
        hush(shared, later)?;
        return Ok(0)
    };
    hush(shared, HashMap::from([((day, day + NEVER), packs[..jobs.len()].to_vec()), ((day, day + taste.rest / 4), packs[jobs.len() + kept..].to_vec())]))?;
    // образцы освобождаются вслед за теми, кто на них опирался
    while shared.retire(&old)? > 0 {}
    Ok(jobs.len())
}

/// Записать, с какого дня к упаковкам не подходят и когда подумать о них снова.
fn hush(shared: &Shared, terms: HashMap<(u64, u64), Vec<u32>>) -> io::Result<()> {
    for ((since, until), mut packs) in terms { packs.sort(); if !packs.is_empty() { shared.note(Note::Quiet { since, until, packs })? } }
    Ok(())
}

/// К этим страницам подошли: срок их упаковок начинается заново.
fn stir(shared: &Shared, pages: &[u32], day: u64) -> io::Result<()> {
    let mut again: HashMap<(u64, u64), Vec<u32>> = HashMap::new();
    { let s = shared.read(); for p in homes(&s, pages) { if let Some(&(since, until)) = s.quiet.get(&p) && since < day && until - since < NEVER { again.entry((day, day + until - since)).or_default().push(p) } } }
    hush(shared, again)
}

/// Быстрые копии того, что нужно вместе.
fn copy(shared: &Shared, pages: &[u32], taste: Taste) -> io::Result<Vec<u32>> {
    let desk = shared.desk();
    let jobs = sort_out(&shared.read(), pages, QUICK);
    let lists: Vec<Vec<u32>> = jobs.iter().map(|j| j.1.clone()).collect();
    let (packs, _) = shared.lay(&lists, |_| COPY, |s, j, runs| brisk(&read_all(&desk, &s.find(&lists[j])?)?, runs, jobs[j].0, &Look { desk: &desk, taste }))?;
    Ok(packs)
}

/// Цены ступеней группы в одной мере: ожидание в нс·сутки, место — в нс ожидания за секунду лежания, умноженной на сутки.
fn prices(g: &Group, taste: Taste) -> (Vec<u64>, Vec<u64>) {
    (g.place.iter().map(|p| p * taste.price).collect(), g.lift.iter().map(|b| b * 1000 * DAY).collect())
}

pub fn wanted(g: &Group, taste: Taste, now: u64) -> u8 {
    let (s, b) = prices(g, taste);
    rule(&s, &b, now.saturating_sub(g.last)) as u8
}

/// Запомнить, что понадобилось вместе. Программа получает быстрые копии с первого запуска, прочий файл — со второго
/// чтения, иначе один обход всего архива поднял бы его весь. Копия укладывается и меряется, а останется ли она, решает
/// правило.
pub fn learn(shared: &Shared, node: u32, touched: Vec<(u32, u32)>, program: bool, now: u64, taste: Taste) -> io::Result<()> {
    let (id, mut g) = {
        let s = shared.read();
        // программу целиком читает только копировщик; на нём она не учится
        if !program && s.runs_as_program(node) { return Ok(()) }
        let id = s.groups.iter().position(|g| g.node == node).unwrap_or(s.groups.len());
        (id as u32, s.groups.get(id).cloned().unwrap_or(Group { node, ..Default::default() }))
    };
    if !program { let pages = shared.read().pages_of(&touched); stir(shared, &pages, now / DAY)? }
    let mut known: HashSet<_> = g.touched.iter().copied().collect();
    let more: Vec<_> = touched.into_iter().filter(|t| known.insert(*t)).collect();
    let (was, news) = (g.last, !more.is_empty());
    let first = was == 0;
    g.touched.extend(more);
    if g.touched.is_empty() { return Ok(()) }
    g.last = now;
    if first && !program { return shared.note(Note::Group(id, g)) }
    // отметка «пользовались» — не чаще раза в час: правило считает сутками, а каждая запись изнашивает память телефона
    if !news && !g.place.is_empty() {
        if now.saturating_sub(was) >= HOUR { shared.note(Note::Used(id, now))? }
        return shift(shared, id, g, taste, now).map(|_| ())
    }
    // что уже живёт в быстром доме, копии не требует
    let (far, near, dense, fast) = { let s = shared.read(); let (far, near) = split(&s, &s.pages_of(&g.touched)); let h = (homes(&s, &far), homes(&s, &near)); (far, near, h.0, h.1) };
    let mut old = std::mem::take(&mut g.packs);
    let made = copy(shared, &far, taste)?;
    let (l, n) = ([shared.time(&dense), shared.time(&[fast, made.clone()].concat())], far.len() + near.len());
    // свой плотный дом программе построит ночь, она и узнает, во что он обходится; до неё место — ноль, а подъём — из того
    // дома, какой есть
    if g.count == 0 { (g.place, g.lift) = (vec![0, 0], vec![each(l[0], far.len()), 0]) }
    (g.place[1], g.lift[1]) = (each(share(&shared.read(), &near) + bytes(shared, &made), n), each(l[1], n));
    // если быстрый дом уже есть, новое — к нему
    g.step = if near.is_empty() { wanted(&g, taste, now) } else { READY };
    if g.step == READY { g.packs = made } else { old.extend(made) }
    shared.note(Note::Group(id, g))?;
    shared.retire(&old)?;
    Ok(())
}

/// Сколько места приходится на эти страницы дома: у каждой — её доля упаковки.
fn share(s: &Store, pages: &[u32]) -> u64 {
    pages.iter().filter_map(|&i| s.home[i as usize]).filter_map(|l| s.env.cells.info[l.pack as usize].as_ref()).map(|p| p.spec.len as u64 * 1000 / p.spec.pages as u64).sum::<u64>() / 1000
}

/// Цена на тысячу страниц. Набор нужного растёт, общее переходит от соседа к соседу, и цены разных ступеней бывают меряны
/// на разном числе страниц. На выбор ступени общий множитель не влияет.
fn each(x: u64, pages: usize) -> u64 { x * 1000 / pages.max(1) as u64 }

/// Что стоят ступени группы целиком: место в байтах и подъём в микросекундах.
pub fn costs(s: &Store, g: &Group) -> (Vec<u64>, Vec<u64>) {
    let n = s.pages_of(&g.touched).len() as u64;
    (g.place.iter().map(|x| x * n / 1000).collect(), g.lift.iter().map(|x| x * n / 1000).collect())
}

/// Сколько места занимают эти упаковки.
fn bytes(shared: &Shared, packs: &[u32]) -> u64 { let s = shared.read(); packs.iter().filter_map(|&k| s.env.cells.info[k as usize].as_ref()).map(|p| p.spec.len as u64).sum() }

/// Убрать быстрые копии, которые, по правилу, больше не окупаются. Дело дешёвое, покоя для него ждать не нужно.
pub fn cool(shared: &Shared, now: u64, taste: Taste) -> io::Result<usize> { round(shared, now, taste, false) }

/// Дела на время, когда никто не читает: ещё и собрать дома и убрать в глубину то, к чему давно не подходили.
pub fn tick(shared: &Shared, now: u64, taste: Taste) -> io::Result<usize> { round(shared, now, taste, true) }

/// Обойти всё и ответить, сколько переложено.
fn round(shared: &Shared, now: u64, taste: Taste, idle: bool) -> io::Result<usize> {
    let done = chores(shared, now, taste, idle);
    // от ночной работы на столе остаётся много. Кто пришёл читать посреди неё, поднимет своё ещё раз
    if idle { shared.desk().clear() }
    // после неудачи тоже: уложенное, но не принятое, ничьё
    if !matches!(done, Ok(0)) { shared.sweep()? }
    done
}

/// Хватит ли места на ночную работу. Новое ложится прежде, чем освобождается старое, и глубине может понадобиться второе
/// столько же. Не хватает — нужное остаётся в быстрых копиях, а дома ждут.
pub fn roomy(shared: &Shared) -> io::Result<bool> { Ok(shared.room() >= shared.place()?) }

fn chores(shared: &Shared, now: u64, taste: Taste, idle: bool) -> io::Result<usize> {
    let mut n = if idle { strays(shared)? } else { 0 };
    let idle = idle && roomy(shared)?;
    let groups: Vec<Group> = shared.read().groups.clone();
    let owner = if idle { owners(&shared.read(), taste, now) } else { HashMap::new() };
    // у одной не вышло — остальные своё место всё равно возвращают
    let mut done = Ok(());
    for (id, g) in (0..).zip(groups) {
        match if idle && !g.place.is_empty() { night(shared, id, g, &owner, taste, now) } else { shift(shared, id, g, taste, now) } {
            Ok(moved) => n += moved as usize,
            Err(e) => done = done.and(Err(e)),
        }
    }
    done?;
    if idle { n += deepen(shared, now, taste)? }
    Ok(n)
}

/// Убрать ничьи копии: их уложили, а записать, чьи они, не успели — работу оборвали. Без этого они лежали бы вечно.
fn strays(shared: &Shared) -> io::Result<usize> {
    let lost: Vec<u32> = {
        let s = shared.read();
        let known: HashSet<u32> = s.groups.iter().flat_map(|g| g.packs.iter().copied()).collect();
        s.env.cells.info.iter().flatten().filter(|p| p.spec.step == COPY && !known.contains(&p.id)).map(|p| p.id).collect()
    };
    shared.retire(&lost)
}

/// Что нужно нескольким, живёт у одного из них: у программы прежде прочих файлов, у той, что наготове или ещё не меряна,
/// прежде остывшей, а из таких — у той, которой пользовались последней. Иначе соседи каждую ночь отнимали бы общее друг у
/// друга.
fn owners(s: &Store, taste: Taste, now: u64) -> HashMap<u32, u32> {
    let mut line: Vec<(bool, bool, u64, u32)> = (0..).zip(&s.groups).filter(|(_, g)| !g.place.is_empty()).map(|(id, g)| (!s.runs_as_program(g.node), g.count > 0 && wanted(g, taste, now) != READY, u64::MAX - g.last, id)).collect();
    line.sort();
    let mut owner = HashMap::new();
    for (_, _, _, id) in line { for i in s.pages_of(&s.groups[id as usize].touched) { owner.entry(i).or_insert(id); } }
    owner
}

/// Порядок на ночь. Страница программы лежит один раз: пока программой пользуются — в быстрых упаковках, остыла — в
/// плотных, но своих, чтобы поднимать только нужное. Прочий файл нужен обычно весь и от случая к случаю: его дом остаётся
/// плотным, а быстрые копии ложатся рядом.
fn night(shared: &Shared, id: u32, mut g: Group, owner: &HashMap<u32, u32>, taste: Taste, now: u64) -> io::Result<bool> {
    let (ours, program) = { let s = shared.read(); (s.pages_of(&g.touched).into_iter().filter(|i| owner.get(i) == Some(&id)).collect::<Vec<u32>>(), s.runs_as_program(g.node)) };
    let house = |pages: &[u32]| homes(&shared.read(), pages);
    if !program {
        // собирается один раз и снова, когда нужного прибавилось: из глубины прочий файл домой не ездит, его читают из копий
        let whole = ours.len() as u64 <= g.count || gathered(&shared.read(), &ours, false, taste);
        if !whole {
            gather(shared, &ours, HOME, taste)?;
            (g.lift[0], g.count) = (each(shared.time(&house(&ours)), ours.len()), ours.len() as u64);
            // прочий файл, в отличие от программы, однажды и сам уйдёт в глубину
            hush(shared, HashMap::from([((g.last / DAY, g.last / DAY + taste.rest / 4), house(&ours))]))?;
            shared.note(Note::Group(id, g.clone()))?;
        }
        return Ok(shift(shared, id, g, taste, now)? || !whole)
    }
    let (was, old) = (g.step, std::mem::take(&mut g.packs));
    let mut moved = false;
    // во что обходится плотный дом, видно, только когда он построен. По цене горстки страниц обо всём не судят: мерено
    // меньше половины — меряется заново, досталась меньше чем половина меряного — прежняя цена вернее
    let n = ours.len();
    if n as u64 > 2 * g.count {
        gather(shared, &ours, HOME, taste)?;
        (g.place[0], g.lift[0], g.count) = (each(share(&shared.read(), &ours), n), each(shared.time(&house(&ours)), n), n as u64);
        moved = true;
    }
    g.step = wanted(&g, taste, now);
    let (far, near) = split(&shared.read(), &ours);
    let go = if g.step == READY { far } else if gathered(&shared.read(), &far, true, taste) { near } else { ours.clone() };
    if !go.is_empty() {
        gather(shared, &go, if g.step == READY { BRISK } else { HOME }, taste)?;
        if 2 * n as u64 >= g.count { g.place[g.step as usize] = each(share(&shared.read(), &ours), n) }
        moved = true;
    }
    if !moved && old.is_empty() && g.step == was { return Ok(false) }
    shared.note(Note::Group(id, g))?;
    shared.retire(&old)?;
    Ok(true)
}

/// Днём, пока кто-то может ждать, делается только дешёвое: рядом с плотным домом ложатся и уходят, как велит правило,
/// быстрые копии.
fn shift(shared: &Shared, id: u32, mut g: Group, taste: Taste, now: u64) -> io::Result<bool> {
    let step = wanted(&g, taste, now);
    // быстрый дом плотным сделает только ночь
    if step == g.step || (step != READY && g.packs.is_empty()) { return Ok(false) }
    let old = std::mem::take(&mut g.packs);
    if step == READY { g.packs = copy(shared, &{ let s = shared.read(); split(&s, &s.pages_of(&g.touched)).0 }, taste)? }
    g.step = step;
    shared.note(Note::Group(id, g))?;
    shared.retire(&old)?;
    Ok(true)
}

/// Программы, которых ещё не запускали: что прочтёт загрузчик, видно по их строению. Это догадка, поэтому быстрых
/// копий по ней не делается — только порядок подъёма к первому запуску.
pub fn foresee(shared: &Shared) -> io::Result<usize> {
    let guesses: Vec<(u32, Vec<(u32, u32)>)> = {
        let s = shared.read();
        let files: Vec<u32> = (0..s.nodes.len() as u32).filter(|&n| s.runs_as_program(n) && !s.groups.iter().any(|g| g.node == n)).collect();
        together(files.len(), |k| {
            let Kind::File { size, pages } = &s.nodes[files[k] as usize].kind else { return None };
            let read = |off: u64, len: u64| {
                let (a, b) = (off as usize / PAGE, (off + len).div_ceil(PAGE as u64) as usize);
                let x = read_all(&s.env.cells.desk, &s.find(pages.get(a..b)?)?)?;
                Some(x[off as usize - a * PAGE..][..len as usize].to_vec())
            };
            Some((files[k], first_pages(*size, read)?.into_iter().map(|b| (files[k], b)).collect()))
        }).into_iter().flatten().collect()
    };
    let from = shared.read().groups.len() as u32;
    for (id, (node, touched)) in (from..).zip(&guesses) { shared.note(Note::Group(id, Group { node: *node, touched: touched.clone(), ..Default::default() }))? }
    Ok(guesses.len())
}

/// Сколько страниц и байт в дереве — для отчёта.
pub fn weight(s: &Store) -> (u64, usize) {
    (s.nodes.iter().map(|n| if let Kind::File { size, .. } = n.kind { size } else { 0 }).sum(), s.src.len())
}
