//! Числа в заголовке tar: восьмеричные цифры или, для больших, двоичная запись GNU.
//!
//! Начато с tar 0.4.47 (MIT OR Apache-2.0), `src/header.rs`; пустые поля, знак и отказы — как у программы GNU tar.

mod field;

pub use field::{NotNumber, number, octal};
