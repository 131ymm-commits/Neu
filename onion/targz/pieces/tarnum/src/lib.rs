//! Числа в заголовке tar: восьмеричные цифры или, для больших, двоичная запись GNU.
//!
//! Переварено из tar 0.4.47 (MIT OR Apache-2.0), `src/header.rs`: `octal_from`, `num_field_wrapper_from`,
//! `numeric_extended_from`.

mod field;

pub use field::{NotNumber, number, octal};
