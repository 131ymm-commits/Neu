//! Распаковка DEFLATE (RFC 1951).
//!
//! Переварено из miniz_oxide 0.9.1 (MIT OR Zlib OR Apache-2.0), `src/inflate/core.rs`: таблицы и все отказы те же.
//! Устройство другое: у оригинала — одна машина состояний, здесь — разбор по блокам, как в puff.c Марка Адлера (zlib).

mod block;
mod codes;
mod output;

pub use block::{BadDeflate, Inflated, inflate};
