// Line-by-line exact propagation over colour-masks plus DFS.
pub type Clue = (u32, u8);

/// Given clue list and per-cell colour masks (bit c = colour c allowed),
/// return the restricted masks, or None if the line is impossible.
pub fn line_poss_scalar(clues: &[Clue], masks: &[u32]) -> Option<Vec<u32>> {
    let k = clues.len();
    let n = masks.len();
    let w = n + 1;
    let white = |p: usize| masks[p] & 1 != 0;
    let block_ok = |i: usize, p: usize| -> bool {
        let (l, c) = clues[i];
        let l = l as usize;
        if p + l > n {
            return false;
        }
        (p..p + l).all(|x| masks[x] >> c & 1 != 0)
    };
    let differ = |i: usize| i > 0 && clues[i - 1].1 != clues[i].1;
    // backward: gw/gb[i][p]
    let mut gw = vec![false; (k + 1) * w];
    let mut gb = vec![false; (k + 1) * w];
    for i in (0..=k).rev() {
        for p in (0..=n).rev() {
            let mut vw = false;
            let mut vb = false;
            if p < n && white(p) {
                let t = gw[i * w + p + 1];
                vw |= t;
                vb |= t;
            }
            if i < k && block_ok(i, p) {
                let l = clues[i].0 as usize;
                let t = gb[(i + 1) * w + p + l];
                vw |= t;
                if differ(i) {
                    vb |= t;
                }
            }
            if i == k && p == n {
                vw = true;
                vb = true;
            }
            gw[i * w + p] = vw;
            gb[i * w + p] = vb;
        }
    }
    if !gw[0] {
        return None;
    }
    // forward
    let mut fw = vec![false; (k + 1) * w];
    let mut fb = vec![false; (k + 1) * w];
    fw[0] = true;
    let mut out = vec![0u32; n];
    for p in 0..=n {
        for i in 0..=k {
            let f_w = fw[i * w + p];
            let f_b = fb[i * w + p];
            if !f_w && !f_b {
                continue;
            }
            if p < n && white(p) {
                if gw[i * w + p + 1] {
                    out[p] |= 1;
                }
                if f_w || f_b {
                    fw[i * w + p + 1] = true;
                }
            }
            if i < k && (f_w || (f_b && differ(i))) && block_ok(i, p) {
                let (l, c) = clues[i];
                let l = l as usize;
                if gb[(i + 1) * w + p + l] {
                    for x in p..p + l {
                        out[x] |= 1 << c;
                    }
                }
            }
            if i < k && block_ok(i, p) {
                let (l, _) = clues[i];
                let l = l as usize;
                if f_w {
                    fb[(i + 1) * w + p + l] = true;
                }
                if f_b && differ(i) {
                    fb[(i + 1) * w + p + l] = true;
                }
            }
        }
    }
    let mut res = Vec::with_capacity(n);
    for x in 0..n {
        let m = masks[x] & out[x];
        if m == 0 {
            return None;
        }
        res.push(m);
    }
    Some(res)
}


/// Bit-parallel line solver for lines of at most 127 cells.
pub fn line_poss(clues: &[Clue], masks: &[u32]) -> Option<Vec<u32>> {
    let n = masks.len();
    if n > 127 {
        return line_poss_scalar(clues, masks);
    }
    let k = clues.len();
    let maxc = clues.iter().map(|cl| cl.1 as usize).max().unwrap_or(0) + 1;
    // A[c]: cells allowing colour c
    let mut a = vec![0u128; maxc];
    for c in 0..maxc {
        for x in 0..n {
            if masks[x] >> c & 1 != 0 {
                a[c] |= 1u128 << x;
            }
        }
    }
    let w = a[0];
    let full: u128 = if n == 127 { (1u128 << 127) - 1 } else { (1u128 << (n + 1)) - 1 };
    // closure helpers over white cells
    // ms[j] bit p: white covers [p, p+2^j)
    let mut ms = vec![w];
    while (1usize << ms.len()) <= n {
        let s = 1usize << (ms.len() - 1);
        let last = *ms.last().unwrap();
        ms.push(last & (last >> s));
    }
    // forward closure: move right over white cells (>=0 steps)
    let fwd_closure = |seed: u128| -> u128 {
        let mut reach = seed;
        for (j, &m) in ms.iter().enumerate() {
            let s = 1usize << j;
            if s > n {
                break;
            }
            reach |= (reach & m) << s;
        }
        reach
    };
    // backward closure: gw[p] = X[p] | (W[p] & gw[p+1])
    let bwd_closure = |seed: u128| -> u128 {
        let mut reach = seed;
        for (j, &m) in ms.iter().enumerate() {
            let s = 1usize << j;
            if s > n {
                break;
            }
            // target q may move to q-s if white covers [q-s, q)
            let nm = (m << s) & full;
            reach |= (reach & nm) >> s;
        }
        reach
    };
    let fit = |c: usize, l: usize| -> u128 {
        // bit p: cells p..p+l-1 all allow colour c
        let mut f = a[c];
        let mut len = 1usize;
        while len * 2 <= l {
            f &= f >> len;
            len *= 2;
        }
        if len < l {
            f &= f >> (l - len);
        }
        f
    };
    let dilate = |p: u128, l: usize| -> u128 {
        let mut res = p;
        let mut len = 1usize;
        while len * 2 <= l {
            res |= res << len;
            len *= 2;
        }
        if len < l {
            res |= res << (l - len);
        }
        res
    };
    let differ = |i: usize| i > 0 && clues[i - 1].1 != clues[i].1;
    // backward
    let mut gw = vec![0u128; k + 1];
    let mut gb = vec![0u128; k + 1];
    let bit_n = 1u128 << n;
    gw[k] = bwd_closure(bit_n);
    gb[k] = (w & (gw[k] >> 1)) | bit_n;
    let mut bok = vec![0u128; k];
    for i in (0..k).rev() {
        let (l, c) = clues[i];
        let l = l as usize;
        let b = fit(c as usize, l) & (gb[i + 1] >> l);
        bok[i] = fit(c as usize, l);
        let x = b;
        gw[i] = bwd_closure(x);
        gb[i] = (w & (gw[i] >> 1)) | if differ(i) { x } else { 0 };
    }
    if gw[0] & 1 == 0 {
        return None;
    }
    // forward
    let mut fb = 0u128; // flag: last placed was block
    let mut outc = vec![0u128; maxc];
    let mut outw = 0u128;
    let mut fw0 = 1u128;
    for i in 0..=k {
        let seed = fw0 | fb;
        let fw_i = fw0 | fwd_closure(((seed & w) << 1) & full);
        let fb_i = fb;
        let reached = fw_i | fb_i;
        outw |= w & reached & (gw[i] >> 1);
        if i == k {
            break;
        }
        let (l, c) = clues[i];
        let l = l as usize;
        let ok_from = fw_i | if differ(i) { fb_i } else { 0 };
        let p_starts = bok[i] & ok_from & (gb[i + 1] >> l);
        if p_starts != 0 {
            outc[c as usize] |= dilate(p_starts, l);
        }
        fb = (bok[i] & ok_from) << l;
        fw0 = 0;
        let _ = fb_i;
    }
    let mut out = vec![0u32; n];
    for x in 0..n {
        let mut m = 0u32;
        if outw >> x & 1 != 0 {
            m |= 1;
        }
        for c in 0..maxc {
            if outc[c] >> x & 1 != 0 {
                m |= 1 << c;
            }
        }
        out[x] = m & masks[x];
        if out[x] == 0 {
            return None;
        }
    }
    Some(out)
}

pub struct Grid {
    pub r: usize,
    pub c: usize,
    pub rows: Vec<Vec<Clue>>,
    pub cols: Vec<Vec<Clue>>,
}

/// Propagate until fixpoint using a queue of dirty lines.
/// Line ids: 0..r are rows, r..r+c are columns. Returns false on contradiction.
pub fn propagate(g: &Grid, cells: &mut [u32]) -> bool {
    let all: Vec<usize> = (0..g.r + g.c).collect();
    propagate_from(g, cells, all)
}

pub fn propagate_from(g: &Grid, cells: &mut [u32], start: Vec<usize>) -> bool {
    let nl = g.r + g.c;
    let mut inq = vec![false; nl];
    let mut queue = std::collections::VecDeque::new();
    for l in start {
        if !inq[l] {
            inq[l] = true;
            queue.push_back(l);
        }
    }
    let mut m: Vec<u32> = Vec::with_capacity(g.r.max(g.c));
    while let Some(l) = queue.pop_front() {
        inq[l] = false;
        let (cl, len, base, stride) = if l < g.r {
            (&g.rows[l], g.c, l * g.c, 1)
        } else {
            let x = l - g.r;
            (&g.cols[x], g.r, x, g.c)
        };
        m.clear();
        m.extend((0..len).map(|t| cells[base + t * stride]));
        match line_poss(cl, &m) {
            None => return false,
            Some(nm) => {
                for t in 0..len {
                    if nm[t] != m[t] {
                        let cell = base + t * stride;
                        cells[cell] = nm[t];
                        let (y, x) = (cell / g.c, cell % g.c);
                        for other in [y, g.r + x] {
                            if other != l && !inq[other] {
                                inq[other] = true;
                                queue.push_back(other);
                            }
                        }
                    }
                }
            }
        }
    }
    true
}

pub fn solve(g: &Grid, ncol: u32) -> Option<Vec<u32>> {
    let mut cells = vec![(1u32 << ncol) - 1; g.r * g.c];
    dfs(g, &mut cells)
}

fn lines_of(g: &Grid, i: usize) -> Vec<usize> {
    vec![i / g.c, g.r + i % g.c]
}

fn dfs(g: &Grid, cells: &mut Vec<u32>) -> Option<Vec<u32>> {
    if !propagate(g, cells) {
        return None;
    }
    // failed-literal probing
    loop {
        let mut changed = false;
        for i in 0..cells.len() {
            let m = cells[i];
            if m.count_ones() <= 1 {
                continue;
            }
            for c in 0..32 {
                if m >> c & 1 == 0 || cells[i] >> c & 1 == 0 || cells[i].count_ones() <= 1 {
                    continue;
                }
                let mut t = cells.clone();
                t[i] = 1 << c;
                if !propagate_from(g, &mut t, lines_of(g, i)) {
                    cells[i] &= !(1 << c);
                    if cells[i] == 0 {
                        return None;
                    }
                    if !propagate_from(g, cells, lines_of(g, i)) {
                        return None;
                    }
                    changed = true;
                }
            }
        }
        if !changed {
            break;
        }
    }
    // choose undecided cell with fewest options
    let mut best: Option<(u32, usize)> = None;
    for (i, &m) in cells.iter().enumerate() {
        let cnt = m.count_ones();
        if cnt > 1 && best.map_or(true, |(b, _)| cnt < b) {
            best = Some((cnt, i));
        }
    }
    match best {
        None => Some(cells.clone()),
        Some((_, i)) => {
            let m = cells[i];
            for c in 0..32 {
                if m >> c & 1 != 0 {
                    let mut nc = cells.clone();
                    nc[i] = 1 << c;
                    if !propagate_from(g, &mut nc, lines_of(g, i)) {
                        continue;
                    }
                    if let Some(s) = dfs(g, &mut nc) {
                        return Some(s);
                    }
                }
            }
            None
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn bit_vs_scalar() {
        let mut seed: u64 = 12345;
        let mut rnd = |m: u64| -> u64 {
            seed ^= seed << 13;
            seed ^= seed >> 7;
            seed ^= seed << 17;
            seed % m
        };
        for _ in 0..200000 {
            let n = 1 + rnd(60) as usize;
            let ncol = 2 + rnd(2) as u32;
            let masks: Vec<u32> = (0..n)
                .map(|_| {
                    let mut m = 0u32;
                    for c in 0..ncol {
                        if rnd(3) != 0 { m |= 1 << c; }
                    }
                    if m == 0 { m = 1; }
                    m
                })
                .collect();
            let k = rnd(6) as usize;
            let clues: Vec<Clue> = (0..k).map(|_| (1 + rnd(8) as u32, 1 + rnd(ncol as u64 - 1) as u8)).collect();
            let a = line_poss(&clues, &masks);
            let b = line_poss_scalar(&clues, &masks);
            assert_eq!(a, b, "n={} masks={:?} clues={:?}", n, masks, clues);
        }
    }
}
