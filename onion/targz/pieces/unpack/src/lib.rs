//! Разложить записи архива tar по диску.
//!
//! Начато с tar 0.4.47 (MIT OR Apache-2.0): `src/archive.rs` (`_unpack`), `src/entry.rs` (`unpack_in`, `unpack`);
//! где пакет расходится с программой GNU tar, прав GNU tar. Не обещает: владельцев, расширенных свойств, времени у ссылок.

mod disk;

pub use disk::{BadUnpack, Done, unpack};
