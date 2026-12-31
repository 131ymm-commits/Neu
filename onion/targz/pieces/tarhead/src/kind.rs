/// Что описывает заголовок.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    File,
    HardLink,
    Symlink,
    CharDevice,
    BlockDevice,
    Dir,
    Fifo,
    Contiguous,
    /// GNU: следующая запись называется так, как написано в данных этой.
    LongName,
    /// GNU: следующая запись ссылается туда, куда написано в данных этой.
    LongLink,
    /// GNU: файл с дырами.
    Sparse,
    /// PAX: свойства следующей записи.
    Pax,
    /// PAX: свойства всех записей дальше, до следующих таких же.
    PaxGlobal,
    Other(u8),
}

impl Kind {
    pub fn new(byte: u8) -> Kind {
        match byte {
            0 | b'0' => Kind::File,
            b'1' => Kind::HardLink,
            b'2' => Kind::Symlink,
            b'3' => Kind::CharDevice,
            b'4' => Kind::BlockDevice,
            b'5' => Kind::Dir,
            b'6' => Kind::Fifo,
            b'7' => Kind::Contiguous,
            b'L' => Kind::LongName,
            b'K' => Kind::LongLink,
            b'S' => Kind::Sparse,
            // `X` — то же самое, как его писал Solaris
            b'x' | b'X' => Kind::Pax,
            b'g' => Kind::PaxGlobal,
            other => Kind::Other(other),
        }
    }
}
