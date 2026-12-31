/// Данные кончились раньше, чем просили.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Short;

#[derive(Clone, Debug)]
pub struct BitReader<'a> {
    data: &'a [u8],
    next: usize,
    hold: u64,
    have: u32,
}

impl<'a> BitReader<'a> {
    pub fn new(data: &'a [u8]) -> Self {
        BitReader { data, next: 0, hold: 0, have: 0 }
    }

    /// Следующие `n` бит числом; `n` не больше 32.
    pub fn bits(&mut self, n: u32) -> Result<u32, Short> {
        while self.have < n {
            let byte = *self.data.get(self.next).ok_or(Short)?;
            self.hold |= (byte as u64) << self.have;
            self.next += 1;
            self.have += 8;
        }
        let value = self.hold & ((1 << n) - 1);
        self.hold >>= n;
        self.have -= n;
        Ok(value as u32)
    }

    /// `n` целых байт; остаток начатого байта пропадает.
    pub fn bytes(&mut self, n: usize) -> Result<&'a [u8], Short> {
        self.hold = 0;
        self.have = 0;
        let part = self.data[self.next..].get(..n).ok_or(Short)?;
        self.next += n;
        Ok(part)
    }

    /// Сколько байт уже начато или прочитано.
    pub fn position(&self) -> usize {
        self.next
    }
}
