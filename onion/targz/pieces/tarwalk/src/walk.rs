use pax::{BadRecord, last, records};
use tarhead::{BLOCK, BadHeader, Flavor, Header, Kind, parse};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BadArchive {
    /// Архив кончился посреди записи.
    Short,
    Header(BadHeader),
    /// Записи PAX не разобрать.
    Pax,
    /// Продолжения стоят не так: повтор, чужое место или нет самой записи.
    Order,
    /// Файл с дырами.
    Sparse,
}

impl From<BadHeader> for BadArchive {
    fn from(why: BadHeader) -> Self {
        BadArchive::Header(why)
    }
}

impl From<BadRecord> for BadArchive {
    fn from(_: BadRecord) -> Self {
        BadArchive::Pax
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Entry<'a> {
    pub kind: Kind,
    pub path: Vec<u8>,
    pub link: Option<Vec<u8>>,
    pub mode: Option<u32>,
    pub mtime: Option<u64>,
    pub data: &'a [u8],
}

/// Перебор записей; после отказа записей больше нет.
#[derive(Clone, Debug)]
pub struct Walk<'a> {
    rest: &'a [u8],
    /// Хвост последней записи до целого блока, ещё не пропущенный.
    tail: usize,
}

pub fn walk(archive: &[u8]) -> Walk<'_> {
    Walk { rest: archive, tail: 0 }
}

impl<'a> Iterator for Walk<'a> {
    type Item = Result<Entry<'a>, BadArchive>;

    fn next(&mut self) -> Option<Self::Item> {
        let entry = self.entry().transpose();
        if !matches!(entry, Some(Ok(_))) {
            (self.rest, self.tail) = (&[], 0);
        }
        entry
    }
}

impl<'a> Walk<'a> {
    fn entry(&mut self) -> Result<Option<Entry<'a>>, BadArchive> {
        let mut long_name = None;
        let mut long_link = None;
        let mut extra = None;
        while let Some(head) = self.header()? {
            let modern = head.flavor != Flavor::Old;
            let slot = match head.kind {
                Kind::LongName if modern => &mut long_name,
                Kind::LongLink if modern => &mut long_link,
                Kind::Pax if modern => &mut extra,
                Kind::PaxGlobal if long_name.is_some() || long_link.is_some() || extra.is_some() => {
                    return Err(BadArchive::Order);
                }
                Kind::PaxGlobal => {
                    self.take(head.size)?;
                    continue;
                }
                Kind::Sparse => return Err(BadArchive::Sparse),
                _ => return self.described(head, long_name, long_link, extra).map(Some),
            };
            if slot.replace(self.take(head.size)?).is_some() {
                return Err(BadArchive::Order);
            }
        }
        if long_name.is_some() || long_link.is_some() || extra.is_some() {
            return Err(BadArchive::Order);
        }
        Ok(None)
    }

    /// Собрать запись из заголовка и всего, что сказано о ней раньше. Длинное имя GNU главнее PAX, PAX главнее заголовка.
    fn described(
        &mut self,
        head: Header,
        long_name: Option<&[u8]>,
        long_link: Option<&[u8]>,
        extra: Option<&[u8]>,
    ) -> Result<Entry<'a>, BadArchive> {
        let extra = records(extra.unwrap_or_default())?;
        let size = match last(&extra, "size") {
            Some(text) => decimal(text).ok_or(BadArchive::Pax)?,
            None => head.size,
        };
        let path = long_name.map(without_zero).or(last(&extra, "path")).map_or(head.path, <[u8]>::to_vec);
        let link = long_link.map(without_zero).or(last(&extra, "linkpath"));
        // Старые программы отмечали папку только косой чертой в конце имени.
        let slash = head.kind == Kind::File && head.flavor != Flavor::Posix && path.ends_with(b"/");
        Ok(Entry {
            kind: if slash { Kind::Dir } else { head.kind },
            path,
            link: link.map(<[u8]>::to_vec).or(head.link),
            mode: head.mode,
            mtime: head.mtime,
            data: self.take(size)?,
        })
    }

    /// Следующий заголовок; `None` — архив кончился.
    fn header(&mut self) -> Result<Option<Header>, BadArchive> {
        self.rest = self.rest.get(self.tail..).ok_or(BadArchive::Short)?;
        self.tail = 0;
        if self.rest.is_empty() {
            return Ok(None);
        }
        let (block, rest) = self.rest.split_first_chunk::<BLOCK>().ok_or(BadArchive::Short)?;
        self.rest = rest;
        Ok(parse(block)?)
    }

    /// Данные записи. Хвост пропустит следующий заголовок: без хвоста будет отказ, но сама запись цела.
    fn take(&mut self, size: u64) -> Result<&'a [u8], BadArchive> {
        let size = usize::try_from(size).map_err(|_| BadArchive::Short)?;
        let (data, rest) = self.rest.split_at_checked(size).ok_or(BadArchive::Short)?;
        (self.rest, self.tail) = (rest, size.next_multiple_of(BLOCK) - size);
        Ok(data)
    }
}

/// Имя в данных `L` и `K` кончается нулём.
fn without_zero(name: &[u8]) -> &[u8] {
    name.strip_suffix(b"\0").unwrap_or(name)
}

fn decimal(text: &[u8]) -> Option<u64> {
    std::str::from_utf8(text).ok()?.parse().ok()
}
