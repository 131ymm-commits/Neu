use pax::{BadRecord, decimal, last, records, time};
use tarhead::{BLOCK, BadHeader, Header, Kind, parse};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BadArchive {
    /// Архив кончился посреди записи; длинное имя и свойства без самой записи — тоже.
    Short,
    Header(BadHeader),
    /// Свойства PAX не разобрать.
    Pax,
    /// То, чего кусок не умеет: файл с дырами, часть или метка тома, снимок папки.
    Unsupported,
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
    pub mode: u32,
    /// Время изменения: секунды от начала 1970 года, бывает и меньше нуля, и сколько миллиардных сверх них.
    pub mtime: (i64, u32),
    pub data: &'a [u8],
}

/// Перебор записей; после отказа записей больше нет.
#[derive(Clone, Debug)]
pub struct Walk<'a> {
    rest: &'a [u8],
    /// Хвост последней записи до целого блока, ещё не пропущенный.
    tail: usize,
    /// Общие свойства PAX: действуют на все записи до следующих общих.
    common: Vec<(&'a [u8], &'a [u8])>,
}

pub fn walk(archive: &[u8]) -> Walk<'_> {
    Walk { rest: archive, tail: 0, common: Vec::new() }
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
        let (mut long_name, mut long_link, mut extra) = (None, None, None);
        while let Some(head) = self.header()? {
            match head.kind {
                Kind::LongName => long_name = Some(self.take(head.size)?),
                Kind::LongLink => long_link = Some(self.take(head.size)?),
                Kind::Pax => extra = Some(self.take(head.size)?),
                Kind::PaxGlobal => self.common = records(self.take(head.size)?)?,
                Kind::Sparse | Kind::Other(b'D' | b'M' | b'V') => return Err(BadArchive::Unsupported),
                _ => return self.described(head, long_name, long_link, extra).map(Some),
            }
        }
        if long_name.or(long_link).or(extra).is_some() { Err(BadArchive::Short) } else { Ok(None) }
    }

    /// Собрать запись из заголовка и всего, что сказано о ней раньше. Свойства PAX главнее длинного имени GNU, свои — главнее общих.
    fn described(
        &mut self,
        head: Header,
        long_name: Option<&[u8]>,
        long_link: Option<&[u8]>,
        extra: Option<&'a [u8]>,
    ) -> Result<Entry<'a>, BadArchive> {
        let said = [&self.common[..], &records(extra.unwrap_or_default())?].concat();
        if said.iter().any(|(key, _)| key.starts_with(b"GNU.sparse.")) {
            return Err(BadArchive::Unsupported);
        }
        let path = last(&said, "path").filter(|path| !path.is_empty()).or(long_name.map(until_zero));
        let link = last(&said, "linkpath").or(long_link.map(until_zero));
        let mtime = last(&said, "mtime").map(time).transpose()?.unwrap_or((head.mtime, 0));
        let size = last(&said, "size").map(decimal).transpose()?.unwrap_or(head.size);
        let path = path.map_or(head.path, <[u8]>::to_vec);
        // Косая черта в конце имени отмечала папку, пока у папок не было своего вида.
        let slash = matches!(head.kind, Kind::File | Kind::Contiguous) && path.ends_with(b"/");
        let has_data = matches!(head.kind, Kind::File | Kind::Contiguous | Kind::Other(_));
        Ok(Entry {
            kind: if slash { Kind::Dir } else { head.kind },
            path,
            link: link.map(<[u8]>::to_vec).or(head.link),
            mode: head.mode,
            mtime,
            // у папок и ссылок данных нет, что бы ни стояло в размере
            data: if has_data { self.take(size)? } else { &[] },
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

/// Имя в данных `L` и `K` кончается первым нулём.
fn until_zero(name: &[u8]) -> &[u8] {
    name.split(|b| *b == 0).next().unwrap_or(name)
}
