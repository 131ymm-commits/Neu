//! Распаковка gzip (RFC 1952): заголовок, DEFLATE, сумма и длина в конце; частей может быть несколько подряд.
//!
//! Переварено из flate2 1.2.0 (MIT OR Apache-2.0), `src/gz/mod.rs` и `src/gz/bufread.rs` (`MultiGzDecoder`).

mod header;
mod member;

pub use member::{BadGzip, gunzip};
