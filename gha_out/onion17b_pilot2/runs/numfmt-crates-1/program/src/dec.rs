// Exact decimal: value = (neg ? -1 : 1) * digits * 10^-scale
#[derive(Clone, Debug)]
pub struct Dec {
    pub neg: bool,
    pub d: Vec<u8>,
    pub scale: u32,
}

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Method { Up, Down, FromZero, TowardsZero, Nearest }

const EXTRA: u32 = 40;

fn strip(d: &mut Vec<u8>) {
    let mut i = 0;
    while i + 1 < d.len() && d[i] == b'0' { i += 1; }
    if i > 0 { d.drain(..i); }
    if d.is_empty() { d.push(b'0'); }
}

impl Dec {
    pub fn from_parts(neg: bool, int: &str, frac: &str) -> Dec {
        let mut d: Vec<u8> = int.bytes().chain(frac.bytes()).collect();
        strip(&mut d);
        Dec { neg, d, scale: frac.len() as u32 }
    }
    pub fn is_zero(&self) -> bool { self.d.iter().all(|&c| c == b'0') }
    pub fn mul_small(&mut self, m: u32) {
        let mut carry: u64 = 0;
        for c in self.d.iter_mut().rev() {
            let v = (*c - b'0') as u64 * m as u64 + carry;
            *c = b'0' + (v % 10) as u8;
            carry = v / 10;
        }
        while carry > 0 { self.d.insert(0, b'0' + (carry % 10) as u8); carry /= 10; }
        strip(&mut self.d);
    }
    pub fn mul(&self, o: &Dec) -> Dec {
        let x: Vec<u32> = self.d.iter().rev().map(|c| (c - b'0') as u32).collect();
        let y: Vec<u32> = o.d.iter().rev().map(|c| (c - b'0') as u32).collect();
        let mut r = vec![0u32; x.len() + y.len() + 1];
        for (i, &p) in x.iter().enumerate() {
            for (j, &q) in y.iter().enumerate() { r[i + j] += p * q; }
        }
        let mut carry = 0u32;
        for v in r.iter_mut() { let t = *v + carry; *v = t % 10; carry = t / 10; }
        let mut d: Vec<u8> = r.iter().rev().map(|&v| b'0' + v as u8).collect();
        strip(&mut d);
        Dec { neg: self.neg != o.neg, d, scale: self.scale + o.scale }
    }
    /// multiply by 10^k
    pub fn mul10(&mut self, k: u32) {
        for _ in 0..k {
            if self.scale > 0 { self.scale -= 1; } else { self.d.push(b'0'); }
        }
        strip(&mut self.d);
    }
    /// divide by base (1000 or 1024) exactly
    pub fn div_base(&mut self, iec: bool) {
        if iec {
            for _ in 0..10 {
                for _ in 0..5 { self.mul_small(5); }
                self.scale += 1;
            }
        } else {
            self.scale += 3;
        }
    }
    /// multiply by base
    pub fn mul_base(&mut self, iec: bool) {
        if iec { for _ in 0..10 { self.mul_small(2); } } else { self.mul10(3); }
    }
    /// divide by u64 keeping EXTRA decimals (truncated)
    pub fn div_u64(&mut self, u: u64) {
        let mut rem: u128 = 0;
        let mut out: Vec<u8> = Vec::new();
        for &c in &self.d {
            let cur = rem * 10 + (c - b'0') as u128;
            out.push(b'0' + (cur / u as u128) as u8);
            rem = cur % u as u128;
        }
        for _ in 0..EXTRA {
            let cur = rem * 10;
            out.push(b'0' + (cur / u as u128) as u8);
            rem = cur % u as u128;
        }
        strip(&mut out);
        self.d = out;
        self.scale += EXTRA;
    }
    pub fn int_part(&self) -> String {
        let il = self.d.len() as i64 - self.scale as i64;
        if il <= 0 { return "0".to_string(); }
        String::from_utf8(self.d[..il as usize].to_vec()).unwrap()
    }
    pub fn frac_part(&self) -> String {
        let len = self.d.len() as i64;
        (0..self.scale as i64).map(|i| {
            let idx = len - self.scale as i64 + i;
            if idx < 0 { '0' } else { self.d[idx as usize] as char }
        }).collect()
    }
    /// Round to exactly `dec` decimals.
    pub fn round(&self, dec: u32, m: Method) -> Dec {
        if self.scale <= dec {
            let mut d = self.d.clone();
            if dec > self.scale || d == b"0" {
                for _ in 0..(dec - self.scale) { d.push(b'0'); }
            }
            strip(&mut d);
            let neg = self.neg && !d.iter().all(|&c| c == b'0');
            return Dec { neg, d, scale: dec };
        }
        let drop = (self.scale - dec) as usize;
        let len = self.d.len();
        let mut padded = vec![b'0'; drop.saturating_sub(len)];
        padded.extend_from_slice(&self.d);
        let split = padded.len() - drop;
        let mut keep: Vec<u8> = padded[..split].to_vec();
        let dropped = &padded[split..];
        let first = dropped[0] - b'0';
        let nonzero = dropped.iter().any(|&c| c != b'0');
        let inc = match m {
            Method::Up => nonzero && !self.neg,
            Method::Down => nonzero && self.neg,
            Method::FromZero => nonzero,
            Method::TowardsZero => false,
            Method::Nearest => first >= 5,
        };
        if keep.is_empty() { keep.push(b'0'); }
        if inc {
            let mut i = keep.len();
            loop {
                if i == 0 { keep.insert(0, b'1'); break; }
                i -= 1;
                if keep[i] == b'9' { keep[i] = b'0'; } else { keep[i] += 1; break; }
            }
        }
        strip(&mut keep);
        let neg = self.neg && !keep.iter().all(|&c| c == b'0');
        Dec { neg, d: keep, scale: dec }
    }
}
