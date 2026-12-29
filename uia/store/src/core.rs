//! То, о чём доказаны теоремы в `uia/lean`. Определения повторяют Lean, имена те же; одинаковые ответы на общих
//! образцах сверяет `tests/lean.rs`. Всё остальное в хранилище — «ум»: он только просит, а решает эта сверка.

/// Где лежит страница: в месте хранилища или, пока не уложена, как есть.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Entry<L, P> {
    At(L),
    Plain(P),
}

/// Что читается. `cell` отдаёт то, что на деле прочлось из места, хоть бы и мусор; `None` — места нет.
pub trait Cells {
    type Loc: Copy + Eq;
    type Plain: Copy;
    type Page: PartialEq;
    fn cell(&self, l: Self::Loc) -> Option<Self::Page>;
    fn plain(&self, p: Self::Plain) -> Option<Self::Page>;
}

/// Среда: места и таблица «страница → где искать».
pub struct Env<C: Cells> {
    pub cells: C,
    pub table: Vec<Entry<C::Loc, C::Plain>>,
}

impl<C: Cells> Env<C> {
    pub fn read(&self, i: usize) -> Option<C::Page> {
        match self.table[i] {
            Entry::At(l) => self.cells.cell(l),
            Entry::Plain(p) => self.cells.plain(p),
        }
    }

    /// Читается ли из места `l` то же, что страница `i` сейчас.
    pub fn same(&self, i: usize, l: C::Loc) -> bool {
        self.cells.cell(l) == self.read(i)
    }

    /// Просьба «читать страницу `i` из места `l`». Исполняется, только если там то же самое.
    pub fn move_to(&mut self, i: usize, l: C::Loc) -> bool {
        let same = self.same(i, l);
        if same {
            self.table[i] = Entry::At(l);
        }
        same
    }

    /// Ссылается ли кто-нибудь на эти места. Освобождать можно только те, на которые не ссылается никто.
    pub fn used(&self, these: impl Fn(C::Loc) -> bool) -> bool {
        self.table.iter().any(|e| matches!(e, Entry::At(l) if these(*l)))
    }
}

/// Цена ступени `k` за `t` тактов: место `s` за такт и один подъём `b`.
pub fn hold(s: &[u64], b: &[u64], k: usize, t: u64) -> u64 {
    b[k] + s[k] * t
}

/// Правило: на какой ступени держать кусок, который не трогали `t` тактов. Платит не больше двойной цены всезнающего.
pub fn rule(s: &[u64], b: &[u64], t: u64) -> usize {
    (1..s.len()).fold(0, |best, k| if hold(s, b, k, t) < hold(s, b, best, t) { k } else { best })
}

/// Опоздание при подъёме кусков в этом порядке: у каждого время подъёма и такт, к которому он нужен.
pub fn late(work: &[(u64, u64)]) -> u64 {
    let mut done = 0;
    work.iter().map(|&(b, t)| { done += b; done.saturating_sub(t) }).max().unwrap_or(0)
}
