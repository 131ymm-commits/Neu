use std::ffi::OsStr;
use std::io;
use std::os::unix::ffi::OsStrExt;
use std::path::{Component, Path, PathBuf};

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Place {
    /// Путь внутри папки назначения.
    Inside(PathBuf),
    /// Сама папка назначения.
    Root,
    /// Путь ведёт наружу.
    Outside,
}

/// Косая черта в начале и точки не считаются; `..` где угодно — уже наружу.
pub fn place(path: &[u8]) -> Place {
    let mut inside = PathBuf::new();
    for part in Path::new(OsStr::from_bytes(path)).components() {
        match part {
            Component::Normal(name) => inside.push(name),
            Component::ParentDir => return Place::Outside,
            Component::CurDir | Component::RootDir | Component::Prefix(_) => {}
        }
    }
    if inside.as_os_str().is_empty() { Place::Root } else { Place::Inside(inside) }
}

/// Лежит ли `path` внутри `root` на самом деле, после всех ссылок. Оба должны существовать.
pub fn stays_inside(root: &Path, path: &Path) -> io::Result<bool> {
    Ok(path.canonicalize()?.starts_with(root.canonicalize()?))
}
