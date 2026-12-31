//! Записи архива tar по порядку: длинные имена GNU и свойства PAX уже применены.
//!
//! Начато с tar 0.4.47 (MIT OR Apache-2.0), `src/archive.rs` (`EntriesFields`) и `src/entry.rs`; где пакет расходится
//! с программой GNU tar, прав GNU tar. Не умеет: файлы с дырами, многотомные архивы и снимки папок — отказ, а не догадка.

mod walk;

pub use tarhead::{BadHeader, Kind};
pub use walk::{BadArchive, Entry, Walk, walk};
