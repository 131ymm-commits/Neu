//! Кодеки. Архив не верит их описаниям: пробует на самой упаковке и считает настоящий размер и настоящее время.
use liblzma_sys as lz;
use std::io::{Read, Write};
use std::ptr::null;
use zstd::zstd_safe::CParameter;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Codec {
    Raw,
    Zstd,
    /// LZMA: сколько старших битов прошлого байта, младших битов места для букв и для повторов учитывать.
    Lzma { lc: u8, lp: u8, pb: u8 },
    /// PPMd: предсказание буквы по нескольким предыдущим, хорошо для текстов.
    Ppm,
}

/// Проба или настоящая укладка: проба ищет повторы не так старательно.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Effort { Quick, Full }

pub const LZMA_CODE: Codec = Codec::Lzma { lc: 3, lp: 0, pb: 2 };
pub const LZMA_TEXT: Codec = Codec::Lzma { lc: 4, lp: 0, pb: 0 };
pub const LZMA_FOURS: Codec = Codec::Lzma { lc: 0, lp: 2, pb: 2 };
const ORDER: u32 = 16;

fn room(len: usize) -> u32 { (len as u32).saturating_mul(12).clamp(1 << 22, 1 << 28) }

/// Настройки LZMA. `base` — образец, известный обеим сторонам: повторы ищутся и в нём.
fn options(lc: u8, lp: u8, pb: u8, len: usize, base: &[u8], how: Effort) -> lz::lzma_options_lzma {
    unsafe {
        let mut o: lz::lzma_options_lzma = std::mem::zeroed();
        lz::lzma_lzma_preset(&mut o, if how == Effort::Full { 9 | 1 << 31 } else { 4 });
        (o.lc, o.lp, o.pb) = (lc as u32, lp as u32, pb as u32);
        o.dict_size = (len + base.len()).clamp(4096, 1 << 30) as u32;
        if !base.is_empty() { (o.preset_dict, o.preset_dict_size) = (base.as_ptr(), base.len() as u32) }
        o
    }
}

fn chain(o: &mut lz::lzma_options_lzma) -> [lz::lzma_filter; 2] {
    [lz::lzma_filter { id: lz::LZMA_FILTER_LZMA2, options: std::ptr::from_mut(o).cast() }, lz::lzma_filter { id: u64::MAX, options: std::ptr::null_mut() }]
}

impl Codec {
    /// Умеет ли кодек искать повторы в образце.
    pub fn takes_base(self) -> bool { matches!(self, Codec::Lzma { .. }) }

    pub fn pack(self, x: &[u8], base: &[u8], how: Effort) -> Vec<u8> {
        assert!(base.is_empty() || self.takes_base());
        match self {
            Codec::Raw => x.to_vec(),
            Codec::Zstd => {
                let mut c = zstd::bulk::Compressor::new(19).unwrap();
                c.set_parameter(CParameter::WindowLog((usize::BITS - x.len().max(1024).leading_zeros()).min(27))).unwrap();
                c.compress(x).unwrap()
            }
            Codec::Lzma { lc, lp, pb } => {
                let mut o = options(lc, lp, pb, x.len(), base, how);
                let (mut out, mut at) = (vec![0; x.len() + x.len() / 1000 + 1024], 0);
                let r = unsafe { lz::lzma_raw_buffer_encode(chain(&mut o).as_ptr(), null(), x.as_ptr(), x.len(), out.as_mut_ptr(), &mut at, out.len()) };
                assert_eq!(r, lz::LZMA_OK);
                out.truncate(at);
                out
            }
            Codec::Ppm => {
                let mut e = ppmd_rust::Ppmd7Encoder::new(Vec::new(), ORDER, room(x.len())).unwrap();
                e.write_all(x).unwrap();
                e.finish(false).unwrap()
            }
        }
    }

    /// `None`, если распаковать не удалось; удавшееся всё равно проверит сверка страниц.
    pub fn unpack(self, y: &[u8], len: usize, base: &[u8]) -> Option<Vec<u8>> {
        let mut out;
        match self {
            Codec::Raw => out = y.to_vec(),
            Codec::Zstd => out = zstd::bulk::decompress(y, len).ok()?,
            Codec::Lzma { lc, lp, pb } => {
                let mut o = options(lc, lp, pb, len, base, Effort::Full);
                out = vec![0; len];
                let (mut from, mut at) = (0, 0);
                let r = unsafe { lz::lzma_raw_buffer_decode(chain(&mut o).as_ptr(), null(), y.as_ptr(), &mut from, y.len(), out.as_mut_ptr(), &mut at, len) };
                if r != lz::LZMA_OK || at != len { return None }
            }
            Codec::Ppm => {
                out = vec![0; len];
                ppmd_rust::Ppmd7Decoder::new(y, ORDER, room(len)).ok()?.read_exact(&mut out).ok()?;
            }
        }
        (out.len() == len).then_some(out)
    }
}
