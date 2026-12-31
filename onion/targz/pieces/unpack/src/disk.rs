use safepath::{Place, place, stays_inside};
use std::ffi::OsStr;
use std::fs::{self, File, FileTimes, Permissions};
use std::io::{self, ErrorKind, Write};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{PermissionsExt, symlink};
use std::path::Path;
use std::time::{Duration, SystemTime};
use tarwalk::{BadArchive, Entry, Kind, walk};

#[derive(Debug)]
pub enum BadUnpack {
    Archive(BadArchive),
    Disk(io::Error),
    /// Запись вышла бы из папки назначения по ссылке.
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
    let mut dirs = Vec::new();
    for entry in walk(archive) {
        let entry = entry?;
        if entry.kind == Kind::Dir {
            dirs.push(entry);
        } else {
            put(&entry, &root, &mut done)?;
        }
    }
    // Папки — в конце и вложенные раньше внешних: иначе права и время папки помешают тому, что в ней лежит.
    dirs.sort_by(|a, b| b.path.cmp(&a.path));
    for dir in &dirs {
        put(dir, &root, &mut done)?;
    }
    Ok(done)
}

fn put(entry: &Entry, root: &Path, done: &mut Done) -> Result<(), BadUnpack> {
    let target = match place(&entry.path) {
        Place::Inside(path) => root.join(path),
        Place::Root => return Ok(()),
        Place::Outside => {
            done.skipped += 1;
            return Ok(());
        }
    };
    make_parents(root, target.parent().unwrap_or(root))?;
    match entry.kind {
        Kind::Dir => make_dir(entry, &target)?,
        Kind::Symlink => {
            let link = entry.link.as_deref().ok_or(BadUnpack::NoLink)?;
            clear(&target)?;
            symlink(OsStr::from_bytes(link), &target)?;
        }
        Kind::HardLink => {
            let link = root.join(OsStr::from_bytes(entry.link.as_deref().ok_or(BadUnpack::NoLink)?));
            if !stays_inside(root, &link)? {
                return Err(BadUnpack::Outside);
            }
            fs::hard_link(link, &target)?;
        }
        Kind::LongName | Kind::LongLink | Kind::Pax | Kind::PaxGlobal => return Ok(()),
        // Незнакомое POSIX велит считать обычным файлом. Устройства и каналы оригинал тоже кладёт файлами.
        _ => make_file(entry, &target)?,
    }
    done.written += 1;
    Ok(())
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

fn make_dir(entry: &Entry, target: &Path) -> io::Result<()> {
    if let Err(why) = fs::create_dir(target) {
        if why.kind() != ErrorKind::AlreadyExists || !target.symlink_metadata()?.is_dir() {
            return Err(why);
        }
    }
    finish(entry, &File::open(target)?)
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

/// Время и права. Нулевое время оригинал заменяет единицей: не все программы понимают ноль.
fn finish(entry: &Entry, file: &File) -> io::Result<()> {
    if let Some(mtime) = entry.mtime {
        let time = SystemTime::UNIX_EPOCH + Duration::from_secs(mtime.max(1));
        file.set_times(FileTimes::new().set_accessed(time).set_modified(time))?;
    }
    if let Some(mode) = entry.mode {
        file.set_permissions(Permissions::from_mode(mode & 0o777))?;
    }
    Ok(())
}
