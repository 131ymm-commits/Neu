use safepath::{Place, place, stays_inside};
use std::collections::BTreeMap;
use std::ffi::OsStr;
use std::fs::{self, File, Permissions};
use std::io::{self, ErrorKind, Write};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{MetadataExt, PermissionsExt, symlink};
use std::path::Path;
use std::time::{Duration, SystemTime};
use tarwalk::{BadArchive, Entry, Kind, walk};

#[derive(Debug)]
pub enum BadUnpack {
    Archive(BadArchive),
    Disk(io::Error),
    /// Запись вышла бы из папки назначения по ссылке, или жёсткая ссылка указывает наружу.
    Outside,
    /// Ссылка без адреса.
    NoLink,
}

impl From<BadArchive> for BadUnpack {
    fn from(why: BadArchive) -> Self {
        BadUnpack::Archive(why)
    }
}

impl From<io::Error> for BadUnpack {
    fn from(why: io::Error) -> Self {
        BadUnpack::Disk(why)
    }
}

/// Сколько записей положено и сколько пропущено из-за `..` в пути.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Done {
    pub written: usize,
    pub skipped: usize,
}

/// Разложить архив в папку `root`; существующие файлы заменяются.
pub fn unpack(archive: &[u8], root: &Path) -> Result<Done, BadUnpack> {
    fs::create_dir_all(root)?;
    let root = root.canonicalize()?;
    let mut done = Done::default();
    let mut dirs = BTreeMap::new();
    for entry in walk(archive) {
        let entry = entry?;
        match place(&entry.path) {
            Place::Inside(path) => {
                let target = root.join(path);
                put(&entry, &root, &target)?;
                done.written += 1;
                if entry.kind == Kind::Dir {
                    dirs.insert(target, entry);
                }
            }
            Place::Root => {}
            Place::Outside => done.skipped += 1,
        }
    }
    // Права и время папок — в конце и вложенных раньше внешних: иначе они помешают тому, что в папке лежит.
    for (target, entry) in dirs.iter().rev() {
        check_inside(&root, target)?; // ссылку по дороге могли с тех пор подменить
        finish(entry, &File::open(target)?)?;
    }
    Ok(done)
}

fn put(entry: &Entry, root: &Path, target: &Path) -> Result<(), BadUnpack> {
    make_parents(root, target.parent().unwrap_or(root))?;
    let link = || entry.link.as_deref().ok_or(BadUnpack::NoLink);
    match entry.kind {
        Kind::Dir => make_dir(target)?,
        Kind::Symlink => {
            let link = link()?;
            clear(target)?;
            symlink(OsStr::from_bytes(link), target)?;
        }
        Kind::HardLink => {
            let Place::Inside(link) = place(link()?) else { return Err(BadUnpack::Outside) };
            let link = root.join(link);
            check_inside(root, link.parent().unwrap_or(root))?;
            // ссылку на саму себя убирать нельзя: другого имени у файла может и не быть
            let source = identity(&link)?;
            if identity(target).ok() != Some(source) {
                clear(target)?;
                fs::hard_link(link, target)?;
            }
        }
        // Незнакомое POSIX велит считать обычным файлом. Устройства и каналы тоже кладутся файлами: создать их может не всякий.
        _ => make_file(entry, target)?,
    }
    Ok(())
}

/// Чем один файл на диске отличается от другого, как бы их ни звали.
fn identity(path: &Path) -> io::Result<(u64, u64)> {
    path.symlink_metadata().map(|about| (about.dev(), about.ino()))
}

/// Недостающие папки по одной, и каждая — только если предыдущая не увела наружу.
fn make_parents(root: &Path, dir: &Path) -> Result<(), BadUnpack> {
    let missing: Vec<&Path> = dir.ancestors().take_while(|dir| dir.symlink_metadata().is_err()).collect();
    for dir in missing.into_iter().rev() {
        check_inside(root, dir.parent().unwrap_or(root))?;
        fs::create_dir(dir)?;
    }
    check_inside(root, dir)
}

fn check_inside(root: &Path, dir: &Path) -> Result<(), BadUnpack> {
    if stays_inside(root, dir)? { Ok(()) } else { Err(BadUnpack::Outside) }
}

fn make_dir(target: &Path) -> io::Result<()> {
    match fs::create_dir(target) {
        Err(why) if why.kind() != ErrorKind::AlreadyExists || !target.symlink_metadata()?.is_dir() => Err(why),
        _ => Ok(()),
    }
}

fn make_file(entry: &Entry, target: &Path) -> io::Result<()> {
    clear(target)?;
    let mut file = File::create_new(target)?;
    file.write_all(entry.data)?;
    finish(entry, &file)
}

/// Старое на этом месте убирается, а не переписывается: под ним может быть ссылка.
fn clear(target: &Path) -> io::Result<()> {
    match fs::remove_file(target) {
        Err(why) if why.kind() != ErrorKind::NotFound => Err(why),
        _ => Ok(()),
    }
}

fn finish(entry: &Entry, file: &File) -> io::Result<()> {
    let (seconds, nanos) = entry.mtime;
    let whole = Duration::from_secs(seconds.unsigned_abs());
    let time = if seconds < 0 { SystemTime::UNIX_EPOCH - whole } else { SystemTime::UNIX_EPOCH + whole };
    file.set_modified(time + Duration::from_nanos(nanos.into()))?;
    file.set_permissions(Permissions::from_mode(entry.mode & 0o777))
}
