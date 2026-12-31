// GNU-flavoured POSIX basic regular expressions: leftmost-longest search,
// with groups, back-references and the GNU word/buffer anchors.
pub enum Node {
    Lit(u8),
    Set(Box<[bool; 256]>),
    Bol,
    Eol,
    WordB,
    NotWordB,
    WordStart,
    WordEnd,
    BufStart,
    BufEnd,
    Group(usize, Box<Node>),
    Backref(usize),
    Seq(Vec<Node>),
    Alt(Vec<Node>),
    Rep(Box<Node>, usize, Option<usize>),
}

pub struct Regex {
    root: Node,
    ng: usize,
}

const UNSET: usize = usize::MAX;
type Caps = Vec<(usize, usize)>;
type St = (usize, Caps);

fn is_word(c: u8) -> bool {
    c.is_ascii_alphanumeric() || c == b'_'
}

fn mkset(f: impl Fn(u8) -> bool) -> Box<[bool; 256]> {
    let mut a = Box::new([false; 256]);
    for c in 0..256usize {
        a[c] = f(c as u8);
    }
    a
}

struct P<'a> {
    s: &'a [u8],
    i: usize,
    ng: usize,
    done: u32,
}

impl<'a> P<'a> {
    fn at_alt_end(&self) -> bool {
        self.i >= self.s.len()
            || (self.s[self.i] == b'\\' && self.i + 1 < self.s.len() && (self.s[self.i + 1] == b')' || self.s[self.i + 1] == b'|'))
    }

    fn alt(&mut self) -> Result<Node, String> {
        let mut alts = vec![self.seq()?];
        while self.i + 1 < self.s.len() && self.s[self.i] == b'\\' && self.s[self.i + 1] == b'|' {
            self.i += 2;
            alts.push(self.seq()?);
        }
        Ok(if alts.len() == 1 { alts.pop().unwrap() } else { Node::Alt(alts) })
    }

    fn seq(&mut self) -> Result<Node, String> {
        let mut items: Vec<Node> = Vec::new();
        while self.i < self.s.len() {
            let c = self.s[self.i];
            if c == b'\\' && self.i + 1 < self.s.len() && (self.s[self.i + 1] == b'|' || self.s[self.i + 1] == b')') {
                break;
            }
            let first = items.is_empty() || (items.len() == 1 && matches!(items[0], Node::Bol));
            let a = self.atom(first)?;
            let a = if matches!(a, Node::Bol) { a } else { self.postfix(a)? };
            items.push(a);
        }
        Ok(Node::Seq(items))
    }

    fn postfix(&mut self, mut a: Node) -> Result<Node, String> {
        loop {
            if self.i >= self.s.len() {
                break;
            }
            let c = self.s[self.i];
            let next = if self.i + 1 < self.s.len() { self.s[self.i + 1] } else { 0 };
            if c == b'*' {
                self.i += 1;
                a = Node::Rep(Box::new(a), 0, None);
            } else if c == b'+' {
                self.i += 1;
                a = Node::Rep(Box::new(a), 1, None);
            } else if c == b'?' {
                self.i += 1;
                a = Node::Rep(Box::new(a), 0, Some(1));
            } else if c == b'\\' && next == b'{' {
                self.i += 2;
                let num = |p: &mut Self| -> Option<usize> {
                    let st = p.i;
                    while p.i < p.s.len() && p.s[p.i].is_ascii_digit() {
                        p.i += 1;
                    }
                    std::str::from_utf8(&p.s[st..p.i]).ok()?.parse().ok()
                };
                let min = num(self).unwrap_or(0);
                let mut max = Some(min);
                if self.i < self.s.len() && self.s[self.i] == b',' {
                    self.i += 1;
                    max = num(self);
                }
                if !(self.i + 1 < self.s.len() && self.s[self.i] == b'\\' && self.s[self.i + 1] == b'}') {
                    return Err("Unmatched \\{".into());
                }
                self.i += 2;
                a = Node::Rep(Box::new(a), min, max);
            } else {
                break;
            }
        }
        Ok(a)
    }

    fn atom(&mut self, first: bool) -> Result<Node, String> {
        let c = self.s[self.i];
        self.i += 1;
        Ok(match c {
            b'\\' => {
                if self.i >= self.s.len() {
                    return Err("Trailing backslash".into());
                }
                let n = self.s[self.i];
                self.i += 1;
                match n {
                    b'(' => {
                        self.ng += 1;
                        let k = self.ng;
                        let inner = self.alt()?;
                        if !(self.i + 1 < self.s.len() && self.s[self.i] == b'\\' && self.s[self.i + 1] == b')') {
                            return Err("Unmatched ( or \\(".into());
                        }
                        self.i += 2;
                        if k < 32 {
                            self.done |= 1 << k;
                        }
                        Node::Group(k, Box::new(inner))
                    }
                    b'1'..=b'9' => {
                        let k = (n - b'0') as usize;
                        if k > 31 || self.done & (1 << k) == 0 {
                            return Err("Invalid back reference".into());
                        }
                        Node::Backref(k)
                    }
                    b'w' => Node::Set(mkset(is_word)),
                    b'W' => Node::Set(mkset(|x| !is_word(x))),
                    b's' => Node::Set(mkset(|x| x == b' ' || (9..=13).contains(&x))),
                    b'S' => Node::Set(mkset(|x| !(x == b' ' || (9..=13).contains(&x)))),
                    b'b' => Node::WordB,
                    b'B' => Node::NotWordB,
                    b'<' => Node::WordStart,
                    b'>' => Node::WordEnd,
                    b'`' => Node::BufStart,
                    b'\'' => Node::BufEnd,
                    _ => Node::Lit(n),
                }
            }
            b'.' => Node::Set(mkset(|_| true)),
            b'^' if first => Node::Bol,
            b'$' if self.at_alt_end() => Node::Eol,
            b'*' | b'+' | b'?' if first => Node::Lit(c),
            b'[' => self.bracket()?,
            _ => Node::Lit(c),
        })
    }

    fn bracket(&mut self) -> Result<Node, String> {
        let mut neg = false;
        if self.i < self.s.len() && self.s[self.i] == b'^' {
            neg = true;
            self.i += 1;
        }
        let mut set = [false; 256];
        let mut first = true;
        loop {
            if self.i >= self.s.len() {
                return Err("Unmatched [, [^, [:, [., or [=".into());
            }
            let c = self.s[self.i];
            if c == b']' && !first {
                self.i += 1;
                break;
            }
            first = false;
            if c == b'[' && self.i + 1 < self.s.len() && self.s[self.i + 1] == b':' {
                let st = self.i + 2;
                let mut e = st;
                while e + 1 < self.s.len() && !(self.s[e] == b':' && self.s[e + 1] == b']') {
                    e += 1;
                }
                if e + 1 >= self.s.len() {
                    return Err("Unmatched [, [^, [:, [., or [=".into());
                }
                let name = &self.s[st..e];
                let f: fn(u8) -> bool = match name {
                    b"alpha" => |x| x.is_ascii_alphabetic(),
                    b"digit" => |x| x.is_ascii_digit(),
                    b"alnum" => |x| x.is_ascii_alphanumeric(),
                    b"upper" => |x| x.is_ascii_uppercase(),
                    b"lower" => |x| x.is_ascii_lowercase(),
                    b"space" => |x| x == b' ' || (9..=13).contains(&x),
                    b"blank" => |x| x == b' ' || x == b'\t',
                    b"punct" => |x| x.is_ascii_punctuation(),
                    b"print" => |x| (32..127).contains(&x),
                    b"graph" => |x| (33..127).contains(&x),
                    b"cntrl" => |x| x < 32 || x == 127,
                    b"xdigit" => |x| x.is_ascii_hexdigit(),
                    _ => return Err("Invalid character class name".into()),
                };
                for x in 0..256usize {
                    if f(x as u8) {
                        set[x] = true;
                    }
                }
                self.i = e + 2;
                continue;
            }
            self.i += 1;
            let mut hi = c;
            if self.i + 1 < self.s.len() && self.s[self.i] == b'-' && self.s[self.i + 1] != b']' {
                hi = self.s[self.i + 1];
                self.i += 2;
                if hi < c {
                    return Err("Invalid range end".into());
                }
            }
            for x in c..=hi {
                set[x as usize] = true;
            }
        }
        if neg {
            for x in set.iter_mut() {
                *x = !*x;
            }
        }
        Ok(Node::Set(Box::new(set)))
    }
}

fn norm(mut v: Vec<St>) -> Vec<St> {
    v.sort();
    v.dedup();
    v
}

fn prev_w(t: &[u8], p: usize) -> bool {
    p > 0 && is_word(t[p - 1])
}

fn next_w(t: &[u8], p: usize) -> bool {
    p < t.len() && is_word(t[p])
}

fn keep(starts: Vec<St>, f: impl Fn(usize) -> bool) -> Vec<St> {
    norm(starts.into_iter().filter(|(p, _)| f(*p)).collect())
}

fn ends(n: &Node, t: &[u8], starts: Vec<St>) -> Vec<St> {
    match n {
        Node::Lit(c) => norm(starts.into_iter().filter(|(p, _)| *p < t.len() && t[*p] == *c).map(|(p, k)| (p + 1, k)).collect()),
        Node::Set(s) => norm(starts.into_iter().filter(|(p, _)| *p < t.len() && s[t[*p] as usize]).map(|(p, k)| (p + 1, k)).collect()),
        Node::Bol => keep(starts, |p| p == 0 || t[p - 1] == b'\n'),
        Node::Eol => keep(starts, |p| p == t.len() || t[p] == b'\n'),
        Node::WordB => keep(starts, |p| prev_w(t, p) != next_w(t, p)),
        Node::NotWordB => keep(starts, |p| prev_w(t, p) == next_w(t, p)),
        Node::WordStart => keep(starts, |p| !prev_w(t, p) && next_w(t, p)),
        Node::WordEnd => keep(starts, |p| prev_w(t, p) && !next_w(t, p)),
        Node::BufStart => keep(starts, |p| p == 0),
        Node::BufEnd => keep(starts, |p| p == t.len()),
        Node::Backref(k) => norm(
            starts
                .into_iter()
                .filter_map(|(p, caps)| {
                    let (a, b) = caps[*k];
                    if a == UNSET {
                        return None;
                    }
                    let l = b - a;
                    if p + l <= t.len() && t[p..p + l] == t[a..b] { Some((p + l, caps)) } else { None }
                })
                .collect(),
        ),
        Node::Group(k, inner) => {
            let mut out = Vec::new();
            for (p, caps) in starts {
                for (e, mut c2) in ends(inner, t, vec![(p, caps.clone())]) {
                    c2[*k] = (p, e);
                    out.push((e, c2));
                }
            }
            norm(out)
        }
        Node::Seq(v) => {
            let mut cur = starts;
            for ch in v {
                cur = ends(ch, t, cur);
                if cur.is_empty() {
                    break;
                }
            }
            cur
        }
        Node::Alt(v) => {
            let mut out = Vec::new();
            for ch in v {
                out.extend(ends(ch, t, starts.clone()));
            }
            norm(out)
        }
        Node::Rep(c, min, max) => {
            let mut result = Vec::new();
            if *min == 0 {
                result.extend(starts.iter().cloned());
            }
            let mut cur = starts;
            let mut k = 0usize;
            loop {
                if let Some(m) = max {
                    if k >= *m {
                        break;
                    }
                }
                if k > t.len() + 2 {
                    break;
                }
                let prev = cur.clone();
                cur = ends(c, t, cur);
                k += 1;
                if cur.is_empty() {
                    break;
                }
                if k >= *min {
                    result.extend(cur.iter().cloned());
                    if cur == prev {
                        break;
                    }
                }
            }
            norm(result)
        }
    }
}

impl Regex {
    pub fn new(pat: &[u8]) -> Result<Regex, String> {
        let mut p = P { s: pat, i: 0, ng: 0, done: 0 };
        let root = p.alt()?;
        if p.i < pat.len() {
            return Err("Unmatched ) or \\)".into());
        }
        Ok(Regex { root, ng: p.ng })
    }

    /// Leftmost-longest match starting at or after `from`.
    pub fn search(&self, t: &[u8], from: usize) -> Option<(usize, usize)> {
        for s in from..=t.len() {
            let e = ends(&self.root, t, vec![(s, vec![(UNSET, UNSET); self.ng + 1])]);
            if let Some(m) = e.iter().map(|x| x.0).max() {
                return Some((s, m));
            }
        }
        None
    }
}
