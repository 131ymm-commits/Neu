//! Заголовок tar: 512 байт перед каждой записью архива.
//!
//! Переварено из tar 0.4.47 (MIT OR Apache-2.0): `src/header.rs`, `src/entry_type.rs`, сверка суммы — из `src/archive.rs`.

mod block;
mod kind;

pub use block::{BLOCK, BadHeader, Flavor, Header, parse};
pub use kind::Kind;
