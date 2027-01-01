//! Take it when: bioinformatics input: FASTA/FASTQ records, reverse complement, DNA to protein, wrapped sequence output.
//! Call: `seq::records(data) -> Result<Vec<Record>, String>` (`id`, `desc`, `seq`, `qual`); `revcomp(s)`; `translate(s)`; `write_fasta(&mut out, header, seq, width)`.
//! Promises: FASTA and FASTQ may mix; sequences and qualities over several lines; CRLF and blank lines between records are fine;
//!   `id` is the header up to the first blank, `desc` the rest trimmed; `revcomp` knows IUPAC codes, keeps case, maps U to A;
//!   `translate` uses the standard code, frame 0, upper or lower case, U as T, `*` stop, `X` unresolved codon, drops a partial codon.
//! Does not promise: alphabet checking, gzip input, other codon tables, a given program's error texts.
//! Example:
//!   let r = &kit::seq::records(b">s1 demo\nATGG\nCC\n").unwrap()[0];
//!   assert_eq!((r.id.as_str(), kit::seq::translate(&r.seq)), ("s1", b"MA".to_vec()));
//! From: the FASTA and FASTQ formats, NCBI translation table 1.
//! Checked: a second implementation in python3 on generated files, all 125 codons over ACGTN, all letters.

#[derive(Debug, Default, Clone, PartialEq)]
pub struct Record {
    pub id: String,
    pub desc: String,
    pub seq: Vec<u8>,
    /// None for FASTA
    pub qual: Option<Vec<u8>>,
}

pub fn records(data: &[u8]) -> Result<Vec<Record>, String> {
    let mut lines = data.split(|&b| b == b'\n').map(|l| l.strip_suffix(b"\r").unwrap_or(l)).enumerate().peekable();
    let mut out = Vec::new();
    while let Some((n, line)) = lines.next() {
        if line.is_empty() {
            continue;
        }
        if line[0] != b'>' && line[0] != b'@' {
            return Err(format!("line {}: expected '>' or '@'", n + 1));
        }
        let header = String::from_utf8_lossy(&line[1..]);
        let (id, desc) = header.split_once([' ', '\t']).unwrap_or((&header, ""));
        let mut r = Record { id: id.into(), desc: desc.trim().into(), ..Record::default() };
        let fastq = line[0] == b'@';
        let end = |l: &[u8]| if fastq { l.starts_with(b"+") } else { l.starts_with(b">") || l.starts_with(b"@") };
        while let Some((_, l)) = lines.next_if(|(_, l)| !end(l)) {
            r.seq.extend_from_slice(l);
        }
        if fastq {
            lines.next().ok_or_else(|| format!("record {}: missing '+' line", r.id))?;
            let mut q = Vec::new();
            // a quality line may start with '@' or '+', so count instead
            while q.len() < r.seq.len() {
                q.extend_from_slice(lines.next().ok_or_else(|| format!("record {}: quality too short", r.id))?.1);
            }
            if q.len() > r.seq.len() {
                return Err(format!("record {}: quality longer than sequence", r.id));
            }
            r.qual = Some(q);
        }
        out.push(r);
    }
    Ok(out)
}

pub fn complement(b: u8) -> u8 {
    const FROM: &[u8] = b"ACGTURYSWKMBDHVN";
    const TO: &[u8] = b"TGCAAYRSWMKVHDBN";
    match FROM.iter().position(|&f| f == b.to_ascii_uppercase()) {
        Some(i) if b.is_ascii_lowercase() => TO[i].to_ascii_lowercase(),
        Some(i) => TO[i],
        None => b,
    }
}

pub fn revcomp(s: &[u8]) -> Vec<u8> {
    s.iter().rev().map(|&b| complement(b)).collect()
}

pub fn translate(s: &[u8]) -> Vec<u8> {
    // codons in TCAG order
    const AA: &[u8] = b"FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG";
    let base = |b: &u8| match b.to_ascii_uppercase() {
        b'T' | b'U' => Some(0),
        b'C' => Some(1),
        b'A' => Some(2),
        b'G' => Some(3),
        _ => None,
    };
    s.chunks_exact(3)
        .map(|c| c.iter().try_fold(0, |n, b| Some(n * 4 + base(b)?)).map_or(b'X', |n| AA[n]))
        .collect()
}

/// `>header` and the sequence in lines of `width` (0: one line)
pub fn write_fasta(out: &mut Vec<u8>, header: &str, seq: &[u8], width: usize) {
    out.push(b'>');
    out.extend_from_slice(header.as_bytes());
    out.push(b'\n');
    for line in seq.chunks(if width == 0 { seq.len().max(1) } else { width }) {
        out.extend_from_slice(line);
        out.push(b'\n');
    }
}
