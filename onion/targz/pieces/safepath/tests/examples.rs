//! Примеры из обещания.
use safepath::{Place, place, stays_inside};
use std::fs;
use std::os::unix::fs::symlink;

#[test]
fn ordinary_paths() {
    assert_eq!(place(b"a/b.txt"), Place::Inside("a/b.txt".into()));
    assert_eq!(place(b"/etc//passwd"), Place::Inside("etc/passwd".into()));
    assert_eq!(place(b"./a/./b/"), Place::Inside("a/b".into()));
}

#[test]
fn root_and_outside() {
    assert_eq!(place(b"./"), Place::Root);
    assert_eq!(place(b""), Place::Root);
    assert_eq!(place(b"../x"), Place::Outside);
    assert_eq!(place(b"a/../b"), Place::Outside);
}

#[test]
fn symlink_leads_outside() {
    let base = std::env::temp_dir().join(format!("safepath-{}", std::process::id()));
    fs::create_dir_all(base.join("root/in")).unwrap();
    symlink("..", base.join("root/out")).unwrap();
    let inside = |path: &str| stays_inside(&base.join("root"), &base.join("root").join(path));
    assert!(inside("in").unwrap());
    assert!(!inside("out").unwrap());
    assert!(inside("нет такого").is_err());
    fs::remove_dir_all(&base).unwrap();
}
