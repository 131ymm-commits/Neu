//! Записать в программу, из каких кусков она собрана: это покажет `targz --version`.
use std::fs;

fn main() {
    let manifest = fs::read_to_string("Cargo.toml").expect("Cargo.toml рядом");
    let pieces: Vec<&str> = manifest.lines().filter_map(|line| line.strip_suffix(".workspace = true")).filter(|key| !FIELDS.contains(key)).collect();
    println!("cargo:rustc-env=TARGZ_PIECES={}", pieces.join(" "));
    println!("cargo:rerun-if-changed=Cargo.toml");
}

const FIELDS: [&str; 4] = ["version", "edition", "license", "publish"];
