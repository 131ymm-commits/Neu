use mid::{capped, quad};

#[test]
fn quads() {
    assert_eq!(quad(3), 12);
}

#[test]
fn small_is_not_capped() {
    assert_eq!(capped(1), 4);
}
