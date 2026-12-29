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

    /// Распаковка по мере чтения: начало готово раньше конца.
    pub fn open<'a>(self, y: &'a [u8], len: usize, base: &[u8]) -> Option<Box<dyn Read + 'a>> {
        Some(match self {
            Codec::Raw => Box::new(y),
            Codec::Zstd => Box::new(zstd::stream::read::Decoder::with_buffer(y).ok()?),
            Codec::Lzma { lc, lp, pb } => {
                let mut o = options(lc, lp, pb, len, base, Effort::Full);
                let mut l = Lzma { s: unsafe { std::mem::zeroed() }, y: std::marker::PhantomData };
                // образец и настройки библиотека переписывает к себе здесь же
                if unsafe { lz::lzma_raw_decoder(&mut l.s, chain(&mut o).as_ptr()) } != lz::LZMA_OK { return None }
                (l.s.next_in, l.s.avail_in) = (y.as_ptr(), y.len());
                Box::new(l)
            }
            Codec::Ppm => Box::new(ppmd_rust::Ppmd7Decoder::new(y, ORDER, room(len)).ok()?),
        })
    }

    /// `None`, если распаковать не удалось; удавшееся всё равно проверит сверка страниц.
    pub fn unpack(self, y: &[u8], len: usize, base: &[u8]) -> Option<Vec<u8>> {
        let mut out = vec![0; len];
        self.open(y, len, base)?.read_exact(&mut out).ok()?;
        Some(out)
    }
}

/// Распаковщик LZMA. Читает из `y`, пока жив.
struct Lzma<'a> { s: lz::lzma_stream, y: std::marker::PhantomData<&'a [u8]> }

impl Read for Lzma<'_> {
    fn read(&mut self, out: &mut [u8]) -> std::io::Result<usize> {
        (self.s.next_out, self.s.avail_out) = (out.as_mut_ptr(), out.len());
        let r = unsafe { lz::lzma_code(&mut self.s, lz::LZMA_RUN) };
        let got = out.len() - self.s.avail_out;
        if got > 0 || r == lz::LZMA_STREAM_END { Ok(got) } else { Err(std::io::Error::other("не распаковалось")) }
    }
}

impl Drop for Lzma<'_> { fn drop(&mut self) { unsafe { lz::lzma_end(&mut self.s) } } }
