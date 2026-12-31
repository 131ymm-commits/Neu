//! Разложить записи архива tar по диску.
//!
//! Переварено из tar 0.4.47 (MIT OR Apache-2.0): `src/archive.rs` (`_unpack`), `src/entry.rs` (`unpack_in`, `unpack`).
//! Не обещает: владельцев, расширенных свойств, времени у ссылок.

mod disk;

pub use disk::{BadUnpack, Done, unpack};
