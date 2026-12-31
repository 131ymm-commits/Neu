use mid::capped;

pub fn show(x: i32) -> String {
    capped(x).to_string()
}
