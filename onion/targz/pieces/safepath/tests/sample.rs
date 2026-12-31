//! Образец: разрезать путь по косой черте и пройти по частям.
use safepath::{Place, place};

fn sample(path: &str) -> Place {
    let parts: Vec<&str> = path.split('/').filter(|part| !part.is_empty() && *part != ".").collect();
    if parts.contains(&"..") {
        Place::Outside
    } else if parts.is_empty() {
        Place::Root
    } else {
        Place::Inside(parts.join("/").into())
    }
}

#[test]
fn same_as_sample() {
    let parts = ["", ".", "..", "a", "..b", "c..", "...", " "];
    let mut kinds = [0; 3];
    for code in 0..8usize.pow(4) {
        let path = (0..4).map(|i| parts[code / 8usize.pow(i) % 8]).collect::<Vec<_>>().join("/");
        let ours = place(path.as_bytes());
        assert_eq!(ours, sample(&path), "{path}");
        kinds[match ours {
            Place::Inside(_) => 0,
            Place::Root => 1,
            Place::Outside => 2,
        }] += 1;
    }
    assert!(kinds.iter().all(|n| *n >= 16), "мало разных путей: {kinds:?}");
}
