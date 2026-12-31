use crate::block::BadDeflate;

/// Распакованное: растёт только вперёд и не больше разрешённого.
pub(crate) struct Output {
    bytes: Vec<u8>,
    limit: usize,
}

impl Output {
    pub(crate) fn new(limit: usize) -> Self {
        Output { bytes: Vec::new(), limit }
    }

    pub(crate) fn extend(&mut self, part: &[u8]) -> Result<(), BadDeflate> {
        if part.len() > self.limit - self.bytes.len() {
            return Err(BadDeflate::TooBig);
        }
        self.bytes.extend_from_slice(part);
        Ok(())
    }

    /// Повторить `len` байт, начавшихся `distance` байт назад. Кусок может перекрывать сам себя.
    pub(crate) fn repeat(&mut self, distance: usize, len: usize) -> Result<(), BadDeflate> {
        let from = self.bytes.len().checked_sub(distance).ok_or(BadDeflate::TooFar)?;
        if len > self.limit - self.bytes.len() {
            return Err(BadDeflate::TooBig);
        }
        for i in from..from + len {
            self.bytes.push(self.bytes[i]);
        }
        Ok(())
    }

    pub(crate) fn into_bytes(self) -> Vec<u8> {
        self.bytes
    }
}
