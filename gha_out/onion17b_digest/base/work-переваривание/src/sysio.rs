//! Take it when: a program reads files or `-`, writes much output and reports OS errors like a Unix tool.
//! Call: `sysio::read_input(name) -> Result<Vec<u8>, String>`; `sysio::lines(&data, b'\n')`; `let mut o = sysio::Out::new("prog"); writeln!(o, ..); o.warn("msg"); o.finish()`.
//! Promises: `-` is stdin; errors are `name: No such file or directory` (strerror text, no `(os error N)`, name unquoted).
//!   `lines` drops the separator and gives no empty last item. `Out` is buffered; `warn` flushes, prints `prog: msg` to stderr
//!   and makes the exit status 1; a closed pipe ends the program silently with status 0; other write errors print
//!   `prog: write error: ...` and exit 1; `finish` flushes and exits with `status`.
//! Does not promise: death by SIGPIPE (status 141), file name quoting (see `quote`), streaming of huge inputs.
//! Example:
//!   use std::io::Write;
//!   let mut o = kit::sysio::Out::new("p");
//!   for l in kit::sysio::lines(b"a\nb\n", b'\n') { o.write_all(l).unwrap(); }
//! From: uucore's show!/error handling.
//! Checked: `cat` messages on missing files, directories and bad paths, `/dev/full`, a closed pipe.

use std::io::{self, Read, Write};

/// the text of an OS error as C prints it
pub fn os_message(e: &io::Error) -> String {
    let s = e.to_string();
    match s.find(" (os error ") {
        Some(i) => s[..i].to_string(),
        None => s,
    }
}

pub fn read_input(name: &str) -> Result<Vec<u8>, String> {
    let read = || {
        if name == "-" {
            let mut v = Vec::new();
            io::stdin().read_to_end(&mut v)?;
            Ok(v)
        } else {
            std::fs::read(name)
        }
    };
    read().map_err(|e: io::Error| format!("{name}: {}", os_message(&e)))
}

pub fn lines(data: &[u8], separator: u8) -> impl Iterator<Item = &[u8]> {
    data.split_inclusive(move |&b| b == separator).map(move |l| l.strip_suffix(&[separator]).unwrap_or(l))
}

pub struct Out {
    w: io::BufWriter<io::Stdout>,
    pub prog: String,
    pub status: i32,
}

impl Out {
    pub fn new(prog: &str) -> Out {
        Out { w: io::BufWriter::with_capacity(1 << 16, io::stdout()), prog: prog.into(), status: 0 }
    }
    fn check<T>(&self, r: io::Result<T>) -> T {
        r.unwrap_or_else(|e| {
            if e.kind() == io::ErrorKind::BrokenPipe {
                std::process::exit(0);
            }
            eprintln!("{}: write error: {}", self.prog, os_message(&e));
            std::process::exit(1);
        })
    }
    pub fn warn(&mut self, message: &str) {
        let _ = self.flush();
        eprintln!("{}: {message}", self.prog);
        self.status = self.status.max(1);
    }
    pub fn finish(mut self) -> ! {
        let _ = self.flush();
        std::process::exit(self.status)
    }
}

/// never returns an error: failures end the program
impl Write for Out {
    fn write(&mut self, b: &[u8]) -> io::Result<usize> {
        let r = self.w.write_all(b);
        self.check(r);
        Ok(b.len())
    }
    fn flush(&mut self) -> io::Result<()> {
        let r = self.w.flush();
        self.check(r);
        Ok(())
    }
}
