use kit::digest::*;
use std::process::Command;

const PY: &str = r#"
import hashlib, hmac, zlib, sys, subprocess
d = open(sys.argv[1], 'rb').read()
def crc(d, poly, ones):
    c = ones
    for b in d:
        c ^= b
        for _ in range(8): c = (c >> 1) ^ (poly if c & 1 else 0)
    return c ^ ones
for n in list(range(0, 300, 1)) + [1000, 70000]:
    x = d[:n]
    out = [hashlib.new(a, x).hexdigest() for a in ('md5','sha1','sha224','sha256','sha384','sha512')]
    if n % 13 == 0 or n in (64, 65, 128, 129):
        out += [hmac.new(x, d[:50], a).hexdigest() for a in ('md5','sha1','sha256','sha384','sha512','sha224')]
    out += ['%d' % zlib.crc32(x), '%d' % zlib.adler32(x)]
    if n % 7 == 0:
        out += ['%d' % crc(x, 0x82f63b78, 0xffffffff), '%d' % crc(x, 0xc96c5795d7870f42, (1<<64)-1), subprocess.run(['cksum'], input=x, capture_output=True).stdout.split()[0].decode()]
    print(' '.join(out))
d = b'\xff' * 70000
print(zlib.adler32(d))
for r, l in ((1, 20), (2, 32), (3, 0), (5, 100), (100, 65)):
    print(*[hashlib.pbkdf2_hmac(a, b'password', b'salt', r, l).hex() if l else '' for a in ('sha1','sha256','sha512')])
"#;

const ALGS: [Alg; 6] = [Alg::Md5, Alg::Sha1, Alg::Sha224, Alg::Sha256, Alg::Sha384, Alg::Sha512];

#[test]
fn against_python() {
    let mut r: u64 = 9;
    let data: Vec<u8> = (0..70000)
        .map(|_| {
            r = r.wrapping_mul(6364136223846793005).wrapping_add(1);
            (r >> 40) as u8
        })
        .collect();
    let file = std::env::temp_dir().join(format!("kit_digest_{}", std::process::id()));
    std::fs::write(&file, &data).unwrap();
    let o = Command::new("python3").args(["-c", PY]).arg(&file).output().unwrap();
    std::fs::remove_file(&file).unwrap();
    let mut want = std::str::from_utf8(&o.stdout).unwrap().lines();
    for n in (0..300).chain([1000, 70000]) {
        let x = &data[..n];
        let mut out: Vec<String> = ALGS.iter().map(|&a| hex(&hash(a, x))).collect();
        if n % 13 == 0 || [64, 65, 128, 129].contains(&n) {
            use Alg::*;
            out.extend([Md5, Sha1, Sha256, Sha384, Sha512, Sha224].map(|a| hex(&hmac(a, x, &data[..50]))));
        }
        out.extend([crc32(x).to_string(), adler32(x).to_string()]);
        if n % 7 == 0 {
            out.extend([crc32c(x).to_string(), crc64(x).to_string(), cksum(x).to_string()]);
        }
        assert_eq!(out.join(" "), want.next().unwrap(), "length {n}");
    }
    assert_eq!(adler32(&[0xff; 70000]).to_string(), want.next().unwrap());
    for (rounds, len) in [(1, 20), (2, 32), (3, 0), (5, 100), (100, 65)] {
        let got = [Alg::Sha1, Alg::Sha256, Alg::Sha512].map(|a| hex(&pbkdf2(a, b"password", b"salt", rounds, len)));
        assert_eq!(got.join(" "), want.next().unwrap());
    }
}

#[test]
fn names_and_hex() {
    for (name, a) in ["MD5", "sha1", "SHA-224", "Sha256", "sha-384", "sha512"].iter().zip(ALGS) {
        assert_eq!(Alg::from_name(name), Some(a));
    }
    assert_eq!(Alg::from_name("sha3"), None);
    let all: Vec<u8> = (0..=255).collect();
    assert_eq!(unhex(&hex(&all).to_uppercase()), Some(all));
    for bad in ["a", "0g", "+1", "é"] {
        assert_eq!(unhex(bad), None, "{bad}");
    }
}
