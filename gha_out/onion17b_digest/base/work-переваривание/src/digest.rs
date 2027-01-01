//! Take it when: checksums or keyed hashes are needed: md5/sha*, HMAC, PBKDF2, CRC-32/32C/64, Adler-32, `cksum`.
//! Call: `digest::hash(Alg::Sha256, data) -> Vec<u8>`; `Alg::from_name("sha-1")`; `hmac(alg, key, data)`; `pbkdf2(alg, pw, salt, rounds, len)`; `hex(&bytes)`, `unhex(s)`; `crc32`, `crc32c`, `crc64`, `adler32`, `cksum(data) -> u32`.
//! Promises: MD5, SHA-1, SHA-224/256/384/512 as one-shot; HMAC (RFC 2104); PBKDF2 (RFC 8018); CRC-32 (zlib, gzip), CRC-32C,
//!   CRC-64/XZ, Adler-32, POSIX `cksum` CRC; lower-case hex; `unhex` takes either case and returns None on odd or bad input.
//! Does not promise: streaming, constant-time comparison, SHA-3 or BLAKE (the `sha3`, `blake2`, `blake3` packages are there).
//! Example:
//!   use kit::digest::*;
//!   assert_eq!(hex(&hash(Alg::Md5, b"")), "d41d8cd98f00b204e9800998ecf8427e");
//! From: the sha2, sha1, md-5 packages; uutils cksum.
//! Checked: python3 hashlib, hmac, zlib and `cksum` on lengths 0..300 and long inputs.

use sha2::Digest;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Alg {
    Md5,
    Sha1,
    Sha224,
    Sha256,
    Sha384,
    Sha512,
}

impl Alg {
    /// "SHA256", "sha-256", "md5", ...
    pub fn from_name(name: &str) -> Option<Alg> {
        Some(match name.to_ascii_lowercase().replace('-', "").as_str() {
            "md5" => Alg::Md5,
            "sha1" => Alg::Sha1,
            "sha224" => Alg::Sha224,
            "sha256" => Alg::Sha256,
            "sha384" => Alg::Sha384,
            "sha512" => Alg::Sha512,
            _ => return None,
        })
    }
    /// input block size in bytes, as HMAC uses it
    pub fn block(self) -> usize {
        match self {
            Alg::Sha384 | Alg::Sha512 => 128,
            _ => 64,
        }
    }
}

pub fn hash(alg: Alg, data: &[u8]) -> Vec<u8> {
    match alg {
        Alg::Md5 => md5::Md5::digest(data).to_vec(),
        Alg::Sha1 => <sha1::Sha1 as sha1::Digest>::digest(data).to_vec(),
        Alg::Sha224 => sha2::Sha224::digest(data).to_vec(),
        Alg::Sha256 => sha2::Sha256::digest(data).to_vec(),
        Alg::Sha384 => sha2::Sha384::digest(data).to_vec(),
        Alg::Sha512 => sha2::Sha512::digest(data).to_vec(),
    }
}

pub fn hmac(alg: Alg, key: &[u8], data: &[u8]) -> Vec<u8> {
    let mut k = if key.len() > alg.block() { hash(alg, key) } else { key.to_vec() };
    k.resize(alg.block(), 0);
    let pad = |x: u8, tail: &[u8]| {
        let mut v: Vec<u8> = k.iter().map(|b| b ^ x).collect();
        v.extend_from_slice(tail);
        hash(alg, &v)
    };
    pad(0x5c, &pad(0x36, data))
}

pub fn pbkdf2(alg: Alg, password: &[u8], salt: &[u8], rounds: u32, len: usize) -> Vec<u8> {
    let mut out = Vec::new();
    let mut block = 1u32;
    while out.len() < len {
        let mut u = hmac(alg, password, &[salt, &block.to_be_bytes()].concat());
        let mut t = u.clone();
        for _ in 1..rounds {
            u = hmac(alg, password, &u);
            t.iter_mut().zip(&u).for_each(|(a, b)| *a ^= b);
        }
        out.extend(t);
        block += 1;
    }
    out.truncate(len);
    out
}

pub fn hex(b: &[u8]) -> String {
    b.iter().map(|b| format!("{b:02x}")).collect()
}

pub fn unhex(s: &str) -> Option<Vec<u8>> {
    if s.len() % 2 != 0 || !s.bytes().all(|b| b.is_ascii_hexdigit()) {
        return None;
    }
    (0..s.len()).step_by(2).map(|i| u8::from_str_radix(&s[i..i + 2], 16).ok()).collect()
}

/// reflected CRC with all-ones start and end
fn reflected(poly: u64, ones: u64, data: &[u8]) -> u64 {
    let table: [u64; 256] = std::array::from_fn(|i| (0..8).fold(i as u64, |c, _| if c & 1 == 1 { (c >> 1) ^ poly } else { c >> 1 }));
    !data.iter().fold(ones, |c, &b| table[(c as u8 ^ b) as usize] ^ (c >> 8)) & ones
}

pub fn crc32(data: &[u8]) -> u32 {
    reflected(0xedb8_8320, 0xffff_ffff, data) as u32
}

pub fn crc32c(data: &[u8]) -> u32 {
    reflected(0x82f6_3b78, 0xffff_ffff, data) as u32
}

pub fn crc64(data: &[u8]) -> u64 {
    reflected(0xc96c_5795_d787_0f42, u64::MAX, data)
}

pub fn adler32(data: &[u8]) -> u32 {
    let (mut a, mut b) = (1u32, 0u32);
    for chunk in data.chunks(5552) {
        for &x in chunk {
            a += u32::from(x);
            b += a;
        }
        a %= 65521;
        b %= 65521;
    }
    (b << 16) | a
}

/// the first number printed by `cksum`
pub fn cksum(data: &[u8]) -> u32 {
    let table: [u32; 256] = std::array::from_fn(|i| (0..8).fold((i as u32) << 24, |c, _| (c << 1) ^ if c >> 31 == 1 { 0x04c1_1db7 } else { 0 }));
    let step = |c: u32, b: u8| (c << 8) ^ table[((c >> 24) as u8 ^ b) as usize];
    let mut c = data.iter().fold(0, |c, &b| step(c, b));
    let mut n = data.len();
    while n > 0 {
        c = step(c, n as u8);
        n >>= 8;
    }
    !c
}
