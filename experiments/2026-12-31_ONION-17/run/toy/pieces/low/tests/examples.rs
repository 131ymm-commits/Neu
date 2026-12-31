use low::{clamp, count, double};

/// Слабый пример: 2 + 2 тоже 4.
#[test]
fn doubles() {
    assert_eq!(double(2), 4);
}

/// Слабый пример: до предела не доходит.
#[test]
fn small_stays() {
    assert_eq!(clamp(5), 5);
}

#[test]
fn counts() {
    assert_eq!(count(3), 3);
}
