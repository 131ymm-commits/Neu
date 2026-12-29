//! Ум: какой вид у данных, каким кодеком и в каком порядке их укладывать, что держать наготове и когда это убрать.
//! Ошибиться он может только в цене: сохранность держится на сверке в `store`, что бы он ни попросил.
use crate::codec::{Codec, Effort, LZMA_CODE, LZMA_FOURS, LZMA_TEXT};
use crate::core::{Entry, rule};
use crate::elf::first_pages;
use crate::forms::{AS_IS, CALLS, Form, Run, guesses, row};
use crate::store::{Choice, Desk, Group, HOME, Kind, Note, PAGE, Pack, Shared, Store, read_all, sample, together};
use std::collections::HashMap;
use std::io;
use std::sync::Arc;
use std::time::Instant;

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
}

/// Как раскладывать холодное: по файлам; похожие куски рядом; по файлам, но со ссылкой на похожую упаковку.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Order { File, Near, Base, Both }
/// При этих ценах быстрая копия большой программы живёт без дела от недели до нескольких месяцев.
impl Default for Taste { fn default() -> Self { Taste { pack: 256, price: 4, rest: 180, order: Order::Base } } }

/// Сколько страниц подряд двигаются вместе при раскладке холодного.
const UNIT: usize = 16;
/// Сколько страниц в быстрой упаковке.
const QUICK: usize = 64;
/// Ступень над домом: быстрые копии наготове.
const READY: u8 = 1;
const DAY: u64 = 86_400;
const HOUR: u64 = 3600;

fn unread() -> io::Error { io::Error::other("страница не читается") }

/// Уложить по-настоящему и посчитать цену: подъём (измеренный) плюс место за `rest` суток, как `hold`.
fn try_on(x: &[u8], runs: &[Run], form: Form, codec: Codec, base: &[Arc<Pack>], how: Effort, look: &Look) -> Option<(u64, Choice)> {
    let mut y = x.to_vec();
    form.apply(&mut y, runs);
    let base = if codec.takes_base() { base } else { &[] };
    let known = sample(base, form, look.desk)?;
    let bytes = codec.pack(&y, &known, how);
    let t = Instant::now();
    let back = codec.unpack(&bytes, y.len(), &known);
    // образцы тоже придётся поднять
    let lift = t.elapsed().as_nanos() as u64 * (1 + base.len() as u64);
    // чего не распаковать, того не предлагать; остальное проверит хранилище
    let cost = if back.is_some_and(|b| b == y) { lift + look.rent(bytes.len()) } else { u64::MAX };
    Some((cost, Choice { form, codec, bytes, base: base.iter().map(|b| b.id).collect() }))
}

/// Чем смотрит ум: рабочий стол и вкус хозяина.
struct Look<'a> { desk: &'a Desk, taste: Taste }
impl Look<'_> { fn rent(&self, bytes: usize) -> u64 { bytes as u64 * self.taste.price * self.taste.rest } }

/// Лучшая укладка из каталога: на пробе — сперва вид, потом кодек; целиком — победитель, а при образцах — каждый вид,
/// потому что проба образцов не видит. «Как есть» тоже в каталоге, поэтому хуже исходного не станет.
fn best(x: &[u8], runs: &[Run], forms: &[Form], codecs: &[Codec], base: &[Arc<Pack>], look: &Look) -> Option<Choice> {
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
    let (cost, made) = last.into_iter().filter_map(|(f, c)| try_on(x, runs, f, c, base, Effort::Full, look)).min_by_key(|c| c.0)?;
    Some(if cost < look.rent(x.len()) { made } else { Choice { form: AS_IS, codec: Codec::Raw, bytes: x.to_vec(), base: vec![] } })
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

/// Уложить плотно всё, что ещё лежит как есть.
pub fn settle(shared: &Shared, taste: Taste) -> io::Result<()> {
    let desk = shared.desk();
    let units: Vec<Vec<u32>> = {
        let s = shared.read();
        let loose: Vec<u32> = (0..s.src.len() as u32).filter(|&i| matches!(s.env.table[i as usize], Entry::Plain(_))).collect();
        let near = |a: &u32, b: &u32| { let (p, q) = (s.src[*a as usize], s.src[*b as usize]); p.node == q.node && p.block + 1 == q.block };
        loose.chunk_by(near).flat_map(|r| r.chunks(UNIT)).map(|u| u.to_vec()).collect()
    };
    // что это за кусок: вид, текст ли, приметы
    let seen = together(units.len(), |k| {
        let places = shared.read().find(&units[k])?;
        let x = read_all(&desk, &places)?;
        Some((shape(&x), is_text(&x), marks(&x)))
    }).into_iter().collect::<Option<Vec<_>>>().ok_or_else(unread)?;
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
        pile.sort();
        let follows = |j: usize| j > 0 && node(pile[j - 1]) == node(pile[j]);
        let line: Vec<(usize, bool)> = if matches!(taste.order, Order::Near | Order::Both) {
            line_up(&pile.iter().enumerate().map(|(j, &k)| (seen[k].2, follows(j))).collect::<Vec<_>>())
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
    if matches!(taste.order, Order::Base | Order::Both) { choose_bases(&mut jobs, &notes) }
    // сперва те, кому подражают, потом подражатели
    let mut known: HashMap<usize, u32> = HashMap::new();
    for turn in [false, true] {
        let now: Vec<usize> = (0..jobs.len()).filter(|&j| !jobs[j].base.is_empty() == turn).collect();
        let lists: Vec<Vec<u32>> = now.iter().map(|&j| jobs[j].pages.clone()).collect();
        let (packs, moved) = shared.lay(&lists, HOME, |s, j, runs| {
            let job = &jobs[now[j]];
            let x = read_all(&desk, &s.find(&job.pages)?)?;
            let mut forms = vec![job.form];
            if job.form == AS_IS && !job.text { forms.push(CALLS) }
            if let Some(b) = row(&x, job.form) { forms.push(Form { b, ..job.form }) }
            let codecs: &[Codec] = if job.text { &[Codec::Ppm, LZMA_TEXT] } else { &[LZMA_CODE, LZMA_TEXT, LZMA_FOURS, Codec::Ppm] };
            let base: Vec<_> = job.base.iter().map(|b| s.env.cells.info[known[b] as usize].clone()).collect::<Option<_>>()?;
            best(&x, runs, &forms, codecs, &base, &Look { desk: &desk, taste })
        })?;
        if moved != lists.iter().map(Vec::len).sum() { return Err(io::Error::other("не всё уложенное прочлось обратно")) }
        known.extend(now.into_iter().zip(packs));
    }
    Ok(())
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

/// Собрать дом: страницы, которые нужны вместе, переезжают в свои упаковки, а прежние укладываются заново без них.
/// Поднимать меньше упаковок, чем занимают эти страницы, не позволит никакая раскладка (`hot_lower`), а эта поднимает
/// ровно столько (`hot_reached`). Образцы остаются как были: на них опираются другие. Ответ — изменилось ли что-то.
fn gather(shared: &Shared, pages: &[u32], taste: Taste) -> io::Result<bool> {
    let desk = shared.desk();
    let (jobs, old) = {
        let s = shared.read();
        let old = homes(&s, pages);
        let packs: Vec<Arc<Pack>> = old.iter().filter_map(|&p| s.env.cells.info[p as usize].clone()).collect();
        // лишнего поднимается меньше, чем нужного, — уже собрано
        if packs.iter().map(|p| p.spec.pages as usize).sum::<usize>() < 2 * pages.len() { return Ok(false) }
        let hot: std::collections::HashSet<u32> = pages.iter().copied().collect();
        let mut rest: HashMap<u32, Vec<(u32, u32)>> = packs.iter().filter(|p| !s.leaned_on(p.id)).map(|p| (p.id, vec![])).collect();
        for (i, l) in s.home.iter().enumerate() { if let Some(l) = l && !hot.contains(&(i as u32)) && let Some(r) = rest.get_mut(&l.pack) { r.push((l.at, i as u32)) } }
        let mut jobs: Vec<(Form, Vec<u32>, Option<Arc<Pack>>)> = sort_out(&s, pages, taste.pack).into_iter().map(|(f, p)| (f, p, None)).collect();
        for p in packs {
            let Some(mut r) = rest.remove(&p.id) else { continue };
            r.sort();
            if !r.is_empty() { jobs.push((p.spec.form, r.into_iter().map(|x| x.1).collect(), Some(p))) }
        }
        (jobs, old)
    };
    let lists: Vec<Vec<u32>> = jobs.iter().map(|j| j.1.clone()).collect();
    shared.lay(&lists, HOME, |s, j, runs| {
        let x = read_all(&desk, &s.find(&lists[j])?)?;
        let look = Look { desk: &desk, taste };
        match &jobs[j].2 {
            Some(p) => best(&x, runs, &[p.spec.form], &[p.spec.codec], &p.base, &look),
            None => best(&x, runs, if jobs[j].0 == AS_IS { &[AS_IS, CALLS] } else { std::slice::from_ref(&jobs[j].0) }, &[LZMA_CODE, LZMA_TEXT, LZMA_FOURS, Codec::Ppm], &[], &look),
        }
    })?;
    shared.retire(&old)?;
    Ok(true)
}

/// Быстрые копии того, что нужно вместе.
fn copy(shared: &Shared, pages: &[u32], taste: Taste) -> io::Result<Vec<u32>> {
    let desk = shared.desk();
    let jobs = sort_out(&shared.read(), pages, QUICK);
    let lists: Vec<Vec<u32>> = jobs.iter().map(|j| j.1.clone()).collect();
    let (packs, _) = shared.lay(&lists, READY, |s, j, runs| best(&read_all(&desk, &s.find(&lists[j])?)?, runs, &[jobs[j].0], &[Codec::Zstd], &[], &Look { desk: &desk, taste }))?;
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
        if !program && s.nodes[node as usize].mode & 0o111 != 0 { return Ok(()) }
        let id = s.groups.iter().position(|g| g.node == node).unwrap_or(s.groups.len());
        (id as u32, s.groups.get(id).cloned().unwrap_or(Group { node, ..Default::default() }))
    };
    let mut known: std::collections::HashSet<_> = g.touched.iter().copied().collect();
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
    let pages = shared.read().pages_of(&g.touched);
    let homes = homes(&shared.read(), &pages);
    let mut old = std::mem::take(&mut g.packs);
    let made = copy(shared, &pages, taste)?;
    g.place = vec![0, { let s = shared.read(); made.iter().filter_map(|&k| s.env.cells.info[k as usize].as_ref()).map(|k| k.spec.len as u64).sum() }];
    g.lift = lifts(shared, &[&homes, &made]);
    g.step = wanted(&g, taste, now);
    if g.step == READY { g.packs = made } else { old.extend(made) }
    shared.note(Note::Group(id, g))?;
    shared.retire(&old)?;
    Ok(())
}

/// Сколько поднимать каждый набор, мкс. До трёх заходов по очереди, берётся лучший: соседи по машине подъём только
/// замедляют. Долгое меряется один раз, там помеха мала.
fn lifts(shared: &Shared, sets: &[&[u32]]) -> Vec<u64> {
    let (mut best, began) = (vec![u64::MAX; sets.len()], Instant::now());
    for _ in 0..3 {
        for (b, s) in best.iter_mut().zip(sets) { *b = shared.time(s).min(*b) }
        if began.elapsed().as_millis() > 200 { break }
    }
    best
}

/// Прошло время: переложить группы, которым правило теперь велит другую ступень. Возвращает, сколько переложено.
pub fn tick(shared: &Shared, now: u64, taste: Taste) -> io::Result<usize> {
    let groups: Vec<Group> = shared.read().groups.clone();
    let mut n = 0;
    for (id, g) in groups.into_iter().enumerate() { n += shift(shared, id as u32, g, taste, now)? as usize }
    if n > 0 { shared.desk().clear() }
    Ok(n)
}

/// Переложить группу туда, где ей велит быть правило; лежит там — не трогать. Остывшая возвращается не туда, где лежала,
/// а в собранный дом: места это берёт меньше быстрой копии, а поднимать вместо всей программы придётся только нужное.
fn shift(shared: &Shared, id: u32, mut g: Group, taste: Taste, now: u64) -> io::Result<bool> {
    let step = wanted(&g, taste, now);
    if step == g.step { return Ok(false) }
    let old = std::mem::take(&mut g.packs);
    let pages = shared.read().pages_of(&g.touched);
    if step == READY { g.packs = copy(shared, &pages, taste)? } else if gather(shared, &pages, taste)? { g.lift[0] = lifts(shared, &[&homes(&shared.read(), &pages)])[0] }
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
        let files: Vec<u32> = (0..s.nodes.len() as u32).filter(|&n| s.nodes[n as usize].mode & 0o111 != 0 && !s.groups.iter().any(|g| g.node == n)).collect();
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
