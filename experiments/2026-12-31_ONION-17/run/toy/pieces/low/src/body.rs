use crate::table::LIMIT;

pub fn double(x: i32) -> i32 {
    x * 2
}

pub fn clamp(x: i32) -> i32 {
    if x > LIMIT[0] { LIMIT[0] } else { x }
}

pub fn count(x: i32) -> i32 {
    let mut n = 0;
    while n < x {
        n += 1;
    }
    n
}
