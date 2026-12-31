//! Чтение по битам, младший бит байта первым, — как в DEFLATE.
//!
//! Мысль — из `decompress` в miniz_oxide 0.9.1 (MIT OR Zlib OR Apache-2.0), записано заново: у оригинала чтение
//! вплетено в разбор.

mod reader;

pub use reader::{BitReader, Short};
