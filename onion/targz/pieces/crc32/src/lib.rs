//! Контрольная сумма CRC-32 — та, что в gzip, zip и png.
//!
//! Переварено из crc32fast 1.5.6 (MIT OR Apache-2.0): `src/baseline.rs`, `src/table.rs`, `src/lib.rs`.
//! Таблицы не записаны числами, а считаются при сборке; ускорений под отдельные процессоры нет.

mod crc;
mod table;

pub use crc::{Crc32, crc32};
