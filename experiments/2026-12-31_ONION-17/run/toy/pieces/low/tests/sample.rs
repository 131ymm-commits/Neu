use low::count;

/// Вызов нарочно стоит вне макроса: внутрь `assert_eq!` заглядывают не все инструменты.
#[test]
fn same_as_sample() {
    for x in 0..5 {
        let got = count(x);
        assert_eq!(got, (0..x).fold(0, |n, _| n + 1));
    }
}
