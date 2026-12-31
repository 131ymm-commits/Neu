use low::{clamp, double};

pub fn quad(x: i32) -> i32 {
    double(double(x))
}

pub fn capped(x: i32) -> i32 {
    clamp(quad(x))
}
