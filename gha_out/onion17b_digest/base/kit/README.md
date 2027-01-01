- `args`. Take it when: the program has Unix-style options (`-abc`, `--long=v`, `--`) with GNU getopt_long errors.
  Call: `args::parse(spec: &str, argv: &[String]) -> Result<Args, String>`; `a.has("all")`, `a.get("n") -> Option<&str>`, `a.all("e")`, `a.opts`, `a.operands`.
- `bits`. Take it when: a compression or binary format reads and writes bit fields or Huffman codes.
  Call: `bits::Writer::new(msb)`: `put(v, n)`, `code(c, len)`, `align()`, `finish()`; `Reader::new(data, msb)`: `get(n) -> Option<u32>`, `align()`; `lengths(&freqs, max) -> Vec<u8>`; `codes(&lengths)`; `Decoder::new(&lengths)?.read(&mut r)`.
- `cfmt`. Take it when: numbers or columns must print as C printf / awk / Python `%` do (`%5.2f`, `%-8s`, `%g`, `%e`, `%#x`), or floats as Python repr.
  Call: `cfmt::format(fmt: &str, args: &[Val]) -> Result<Vec<u8>, String>`; `Val::{Int(i128), Float(f64), Str(&[u8])}`; `cfmt::g(x: f64, prec: usize) -> String` (`%.*g`); `cfmt::repr(x: f64) -> String`.
- `diag`. Take it when: a compiler, linter or interpreter reports `line:column` for byte offsets, with gcc-style source carets.
  Call: `let m = diag::LineMap::new(src)`; `m.position(off) -> (line, col)`; `m.column(off)` (display); `m.text(line)`; `m.snippet(off, len) -> String`.
- `digest`. Take it when: checksums or keyed hashes are needed: md5/sha*, HMAC, PBKDF2, CRC-32/32C/64, Adler-32, `cksum`.
  Call: `digest::hash(Alg::Sha256, data) -> Vec<u8>`; `Alg::from_name("sha-1")`; `hmac(alg, key, data)`; `pbkdf2(alg, pw, salt, rounds, len)`; `hex(&bytes)`, `unhex(s)`; `crc32`, `crc32c`, `crc64`, `adler32`, `cksum(data) -> u32`.
- `escapes`. Take it when: backslash escapes must be decoded: `echo -e`, printf format or `%b`, `tr` sets, string literals of a language.
  Call: `escapes::decode(s: &[u8], mode: Mode) -> (Vec<u8>, bool)`; `Mode::{Echo, PrintfB, Format}`; the bool is true when `\c` cut the output.
- `json`. Take it when: JSON is read or written: key order and number text kept, exact layout (jq, Python, compact), positioned errors.
  Call: `json::parse(text: &str) -> Result<Value, Error>`; `parse_stream(text) -> Result<Vec<Value>, Error>`; `v.write(&Style::{compact(), pretty(2), python()}) -> String`.
- `order`. Take it when: strings are sorted as numbers, human sizes or versions (`sort -n`, `-h`, `-V`, `ls -v`).
  Call: `order::numeric(a: &[u8], b: &[u8]) -> Ordering`; `order::human(a, b)`; `order::version(a, b)`.
- `posix_re`. Take it when: the program accepts grep/sed/awk/expr patterns (POSIX BRE or ERE with GNU extensions).
  Call: `posix_re::translate(pat: &str, extended: bool) -> Result<String, String>` (Rust regex syntax); `posix_re::compile(pat, extended, ignore_case) -> Result<regex::bytes::Regex, String>`.
- `quote`. Take it when: a file name or argument is echoed in a message or listing as GNU tools quote it.
  Call: `quote::always(s: &[u8]) -> String` (`'a b'`, as in "cannot access 'x'"); `quote::needed(s)` (`printf %q`); `quote::c(s)` (`"a\n"`); `quote::locale(s)` (`‘x’`).
- `ranges`. Take it when: the program takes a list such as `-f 1,3-5,7-` (cut-style fields, lines, columns).
  Call: `ranges::parse(list: &str) -> Result<Ranges, String>`; `r.contains(n)`, `r.iter()` (merged `(lo, hi)`, `hi = usize::MAX` for open), `r.complement()`.
- `seq`. Take it when: bioinformatics input: FASTA/FASTQ records, reverse complement, DNA to protein, wrapped sequence output.
  Call: `seq::records(data) -> Result<Vec<Record>, String>` (`id`, `desc`, `seq`, `qual`); `revcomp(s)`; `translate(s)`; `write_fasta(&mut out, header, seq, width)`.
- `sizes`. Take it when: byte counts print as `1.5K`, `10M`, `2.0k` (ls -h, du -h, numfmt) or options like `-c 10K` are read.
  Call: `sizes::human(n: u64, unit: Unit, round: Round) -> String`; `sizes::parse(s: &str) -> Option<u64>`.
- `sysio`. Take it when: a program reads files or `-`, writes much output and reports OS errors like a Unix tool.
  Call: `sysio::read_input(name) -> Result<Vec<u8>, String>`; `sysio::lines(&data, b'\n')`; `let mut o = sysio::Out::new("prog"); writeln!(o, ..); o.warn("msg"); o.finish()`.
