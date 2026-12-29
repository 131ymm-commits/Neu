//! Виды: обратимые преобразования, после которых упаковка сжимается лучше. Архив находит вид сам — по сдвигам, на
//! которых данные похожи на себя. Сдвиги складываются, то есть образуют решётку: шаг на соседа `a` и шаг на строку `b`.
//! Предсказание строится по образующим решётки, хранится отличие от него; почему это обратимо при любом
//! предсказании — теорема `restore_differ`.

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct Form {
    /// Относительные адреса вызовов x86 заменены абсолютными.
    pub calls: bool,
    /// Ширина числа в байтах: 1, 2, 4 или 8.
    pub w: u8,
    /// Сдвиг на соседа в байтах, 0 — соседа не вычитать.
    pub a: u16,
    /// Сдвиг на строку в байтах, 0 — строк нет.
    pub b: u32,
    /// Разобрать на столько слоёв: сначала все первые байты, потом все вторые; 1 — не разбирать.
    pub planes: u16,
}

pub const AS_IS: Form = Form { calls: false, w: 1, a: 0, b: 0, planes: 1 };
pub const CALLS: Form = Form { calls: true, ..AS_IS };

/// Участок упаковки: откуда он взят в своём файле. Нужен, чтобы адреса вызовов считались от начала файла.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Run {
    pub len: u32,
    pub base: u64,
}

impl Form {
    pub fn apply(&self, x: &mut Vec<u8>, runs: &[Run]) {
        if self.calls { Calls::default().go(x, runs, true); }
        if self.a > 0 || self.b > 0 { self.differ(x, true) }
        if self.planes > 1 { *x = planes(x, self.planes as usize, true) }
    }

    pub fn undo(&self, x: &mut Vec<u8>, runs: &[Run]) {
        let n = x.len();
        Undo::new(*self, runs).go(x, n);
    }

    fn differ(&self, x: &mut [u8], there: bool) {
        match self.w {
            1 => differ::<1>(x, self.a as usize, self.b as usize, there),
            2 => differ::<2>(x, self.a as usize, self.b as usize, there),
            4 => differ::<4>(x, self.a as usize, self.b as usize, there),
            _ => differ::<8>(x, self.a as usize, self.b as usize, there),
        }
    }
}

/// Снятие вида вслед за распаковкой.
pub struct Undo<'a> { form: Form, runs: &'a [Run], calls: Calls }

impl<'a> Undo<'a> {
    pub fn new(form: Form, runs: &'a [Run]) -> Self { Undo { form, runs, calls: Calls::default() } }

    /// Распаковано `have` первых байт упаковки `x`. Ответ — сколько первых байт уже такие, как в исходном файле. Слои и
    /// шаги ждут конца: слой за слоем лежат первые байты всех чисел, потом вторые.
    pub fn go(&mut self, x: &mut Vec<u8>, have: usize) -> usize {
        let f = self.form;
        if f.planes > 1 || f.a > 0 || f.b > 0 {
            if have < x.len() { return 0 }
            if f.planes > 1 { *x = planes(x, f.planes as usize, false) }
            if f.a > 0 || f.b > 0 { f.differ(x, false) }
        }
        if f.calls { self.calls.go(&mut x[..have], self.runs, false) } else { have }
    }
}

fn get<const W: usize>(x: &[u8], i: usize) -> u64 {
    let mut t = [0; 8];
    t[..W].copy_from_slice(&x[i..i + W]);
    u64::from_le_bytes(t)
}

/// Туда — с конца, обратно — с начала: предсказание всегда видит настоящие соседние числа.
fn differ<const W: usize>(x: &mut [u8], a: usize, b: usize, there: bool) {
    let n = x.len() / W;
    for k in 0..n {
        let i = if there { n - 1 - k } else { k } * W;
        let past = |d: usize| if d > 0 && i >= d { get::<W>(x, i - d) } else { 0 };
        let mut guess = past(a);
        if b > 0 {
            guess = guess.wrapping_add(past(b));
            if a > 0 { guess = guess.wrapping_sub(past(a + b)) }
        }
        let now = get::<W>(x, i);
        let new = if there { now.wrapping_sub(guess) } else { now.wrapping_add(guess) };
        x[i..i + W].copy_from_slice(&new.to_le_bytes()[..W]);
    }
}

fn planes(x: &[u8], p: usize, there: bool) -> Vec<u8> {
    let n = x.len() / p;
    let mut out = x.to_vec();
    for k in 0..p {
        let plane = k * n..(k + 1) * n;
        if there {
            for (o, i) in out[plane].iter_mut().zip((k..).step_by(p)) { *o = x[i] }
        } else {
            for (&v, i) in x[plane].iter().zip((k..).step_by(p)) { out[i] = v }
        }
    }
    out
}

/// Вызовы и дальние переходы x86 (байты E8 и E9). На отрезке `[-at, SPAN)` замена взаимно однозначна, вне его чисел не
/// трогаем; байт команды не меняется, поэтому обратный проход находит те же места. Здесь — докуда проход дошёл:
/// участок, его начало, место.
#[derive(Default)]
struct Calls { run: usize, start: usize, at: usize }

impl Calls {
    /// Пройти дальше по началу упаковки `x`. Ответ — сколько первых байт больше не изменится.
    fn go(&mut self, x: &mut [u8], runs: &[Run], there: bool) -> usize {
        const SPAN: i64 = 1 << 30;
        while let Some(r) = runs.get(self.run) {
            let (end, mut i) = (self.start + r.len as usize, self.at);
            let stop = end.min(x.len());
            while i + 5 <= stop {
                if x[i] & 0xFE != 0xE8 { i += 1; continue }
                let at = (r.base as i64 + (i - self.start) as i64).min(SPAN);
                let v = i32::from_le_bytes([x[i + 1], x[i + 2], x[i + 3], x[i + 4]]) as i64;
                let new = if there {
                    if v >= -at && v < SPAN - at { v + at } else if v >= SPAN - at && v < SPAN { v - SPAN } else { v }
                } else if v >= 0 && v < SPAN { v - at } else if v < 0 && v >= -at { v + SPAN } else { v };
                x[i + 1..i + 5].copy_from_slice(&(new as i32).to_le_bytes());
                i += 5;
            }
            self.at = i;
            if i + 5 <= end { return i.min(x.len()) }  // дальше ещё не распаковано
            *self = Calls { run: self.run + 1, start: end, at: end };
        }
        x.len()
    }
}

/// Какие виды стоит попробовать на этом куске. Решает потом настоящий кодек, здесь только отсев.
pub fn guesses(x: &[u8]) -> Vec<Form> {
    let mut out = vec![AS_IS];
    let n = x.len();
    if n < 1024 { return out }
    if x.iter().filter(|&&c| c == 0xE8).count() * 400 > n { out.push(CALLS) }
    // решётка сдвигов: на каких шагах до 64 байт данные чаще всего совпадают сами с собой
    let same: Vec<usize> = (0..=64).map(|p| if p == 0 { 0 } else { (0..n - 64).filter(|&i| x[i] == x[i + p]).count() }).collect();
    let top = *same.iter().max().unwrap();
    let mean = same.iter().sum::<usize>() / 64;
    let mut steps: Vec<usize> = vec![2, 4, 8];
    if top * 10 > mean * 11 {
        // кратные шаги повторяют основной, поэтому берётся наименьший из почти лучших
        steps.extend((1..=64).filter(|&p| same[p] * 20 >= top * 19).take(2));
        steps.push(same.iter().position(|&s| s == top).unwrap());
    }
    steps.sort();
    steps.dedup();
    for p in steps {
        if p > 1 { out.push(Form { planes: p as u16, ..AS_IS }) }
        for w in [1, 2, 4, 8] {
            if p % w == 0 { out.push(Form { w: w as u8, a: p as u16, planes: p as u16, ..AS_IS }) }
        }
    }
    out
}

/// Длина строки: на каком дальнем шаге предсказание по соседу и строке ошибается меньше всего.
pub fn row(x: &[u8], f: Form) -> Option<u32> {
    let (w, a) = (f.w as usize, f.a as usize);
    if a == 0 || x.len() < 1 << 16 { return None }
    let far = (x.len() / 4).min(1 << 15);
    let load = |i: usize| match w { 1 => get::<1>(x, i), 2 => get::<2>(x, i), 4 => get::<4>(x, i), _ => get::<8>(x, i) };
    let miss = |v: u64| { let s = 64 - 8 * w as u32; (((v << s) as i64) >> s).unsigned_abs().min(1 << 40) };
    let spots: Vec<usize> = (0..400).map(|k| (far + a + k * ((x.len() - far - a - w) / 400)) / w * w).collect();
    let cost = |b: usize| -> u64 {
        spots.iter().map(|&i| {
            let guess = if b == 0 { load(i - a) } else { load(i - a).wrapping_add(load(i - b)).wrapping_sub(load(i - a - b)) };
            miss(load(i).wrapping_sub(guess))
        }).sum()
    };
    let flat = cost(0);
    let (best, b) = (2..far / a).map(|k| (cost(k * a), k * a)).min()?;
    (best * 10 < flat * 9).then_some(b as u32)
}
