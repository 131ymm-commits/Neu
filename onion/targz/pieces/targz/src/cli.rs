use gzip::gunzip;
use std::ffi::OsString;
use std::io::Write;
use std::path::Path;
use tarwalk::walk;
use unpack::unpack;

const USAGE: &str = include_str!("../usage.txt");

/// Больше этого не распаковываем: крошечный архив может развернуться в терабайты.
pub const LIMIT: usize = 1 << 30;

/// Выполнить команду; ошибка — готовая строка для человека.
pub fn run(args: &[OsString], out: &mut impl Write) -> Result<(), String> {
    let words: Vec<&str> = args.iter().map(|arg| arg.to_str().unwrap_or("")).collect();
    match words[..] {
        ["--help"] => write!(out, "{USAGE}").map_err(said),
        ["--version"] => writeln!(out, "targz {}: {}", env!("CARGO_PKG_VERSION"), env!("TARGZ_PIECES")).map_err(said),
        ["t", _] => {
            for entry in walk(&read(&args[1])?) {
                let entry = entry.map_err(|why| format!("архив испорчен: {why:?}"))?;
                out.write_all(&entry.path).and_then(|()| out.write_all(b"\n")).map_err(said)?;
            }
            Ok(())
        }
        ["x", _, _] => {
            let done = unpack(&read(&args[1])?, Path::new(&args[2])).map_err(|why| format!("не вышло: {why:?}"))?;
            if done.skipped > 0 {
                writeln!(out, "пропущено записей с путём наружу: {}", done.skipped).map_err(said)?;
            }
            Ok(())
        }
        _ => Err(format!("не понял команду\n{USAGE}")),
    }
}

/// Прочесть архив; сжатый узнаётся по первым двум байтам. Пустой файл — не архив, а чаще всего сорванная загрузка.
fn read(path: &OsString) -> Result<Vec<u8>, String> {
    let bytes = std::fs::read(path).map_err(|why| format!("{}: {why}", path.display()))?;
    if bytes.is_empty() {
        return Err(format!("{}: пустой файл", path.display()));
    }
    if bytes.starts_with(&[0x1f, 0x8b]) {
        gunzip(&bytes, LIMIT).map_err(|why| format!("{}: не gzip или испорчен: {why:?}", path.display()))
    } else {
        Ok(bytes)
    }
}

fn said(why: std::io::Error) -> String {
    why.to_string()
}
