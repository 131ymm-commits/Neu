//! Куда положить файл из архива, чтобы он не вышел из папки назначения.
//!
//! Переварено из tar 0.4.47 (MIT OR Apache-2.0), `src/entry.rs`: `unpack_in` и `validate_inside_dst`.

mod place;

pub use place::{Place, place, stays_inside};
