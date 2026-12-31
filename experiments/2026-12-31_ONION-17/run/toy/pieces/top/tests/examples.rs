use top::show;

#[test]
fn big_is_capped() {
    assert_eq!(show(1000), "100");
}
