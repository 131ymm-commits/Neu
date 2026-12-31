use crate::table::TABLE;

/// Сумма, которую считают по частям, и длина посчитанного по модулю 2^32.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Crc32 {
    sum: u32,
    amount: u32,
}

impl Crc32 {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn update(&mut self, data: &[u8]) {
        let mut crc = !self.sum;
        let mut blocks = data.chunks_exact(8);
        for b in &mut blocks {
            let low = u32::from_le_bytes([b[0], b[1], b[2], b[3]]) ^ crc;
            crc = TABLE[7][(low & 0xff) as usize]
                ^ TABLE[6][((low >> 8) & 0xff) as usize]
                ^ TABLE[5][((low >> 16) & 0xff) as usize]
                ^ TABLE[4][(low >> 24) as usize]
                ^ TABLE[3][b[4] as usize]
                ^ TABLE[2][b[5] as usize]
                ^ TABLE[1][b[6] as usize]
                ^ TABLE[0][b[7] as usize];
        }
        for &b in blocks.remainder() {
            crc = (crc >> 8) ^ TABLE[0][((crc ^ b as u32) & 0xff) as usize];
        }
        self.sum = !crc;
        self.amount = self.amount.wrapping_add(data.len() as u32);
    }

    pub fn sum(&self) -> u32 {
        self.sum
    }

    pub fn amount(&self) -> u32 {
        self.amount
    }
}

/// Сумма целого куска сразу.
pub fn crc32(data: &[u8]) -> u32 {
    let mut crc = Crc32::new();
    crc.update(data);
    crc.sum()
}
