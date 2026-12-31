//! Записи архива tar по порядку: длинные имена GNU и свойства PAX уже применены.
//!
//! Переварено из tar 0.4.47 (MIT OR Apache-2.0), `src/archive.rs` (`EntriesFields`) и `src/entry.rs`.
//! Не умеет: файлы с дырами (`GNU sparse`) — отказ, а не догадка.

mod walk;

pub use tarhead::Kind;
pub use walk::{BadArchive, Entry, Walk, walk};
