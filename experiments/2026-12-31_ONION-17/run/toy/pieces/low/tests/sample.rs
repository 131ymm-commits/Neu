use low::count;

#[test]
fn same_as_sample() {
    for x in 0..5 {
        assert_eq!(count(x), (0..x).fold(0, |n, _| n + 1));
    }
}
