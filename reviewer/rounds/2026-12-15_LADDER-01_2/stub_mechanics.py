"""LADDER-01, раунд 2: короткие проверки механики kid/ladder.py на заглушках (без опыта; < 1 мин процессора).
python3 stub_mechanics.py <путь к kid>
(а) отсечение нормы градиента: доля пачек с ‖g‖ > 5 у свежей сети и после 3 суток детства — эквивалентность мутантов L03, L04;
(б) замедленная ссылка: шагов Adam на одну консолидацию (новая важность и новый якорь EWC) у R90 и R90slow2/4;
(в) равная порча: σ, нужное для KL сжатия 0,6 после 3 суток детства — мутант D09 (σ ≤ 1)."""
import os, sys
os.environ["KID_TASKS"] = "matmul"
sys.path.insert(0, os.path.abspath(sys.argv[1]))
import numpy as np
import ladder as L


def raw_norm(net, X, Y):
    """Норма градиента до отсечения — те же формулы, что Net.grads, без порога 5."""
    (cache, hT), P = net.fwd(X); p = net.p; n_ = len(Y); d = P.copy(); d[np.arange(n_), Y] -= 1; d /= n_
    g = {k: np.zeros_like(v) for k, v in p.items()}; g["Wo"] = hT.T @ d; g["bo"] = d.sum(0); dh = d @ p["Wo"].T
    for t in range(len(cache) - 1, -1, -1):
        x, h, z, r, n = cache[t]
        dn = dh * (1 - z); dz = dh * (h - n); dhp = dh * z
        dan = dn * (1 - n * n); g["Wn"] += x.T @ dan; g["Un"] += (r * h).T @ dan; g["bn"] += dan.sum(0)
        drh = dan @ p["Un"].T; dr = drh * h; dhp += drh * r
        daz = dz * z * (1 - z); g["Wz"] += x.T @ daz; g["Uz"] += h.T @ daz; g["bz"] += daz.sum(0); dhp += daz @ p["Uz"].T
        dar = dr * r * (1 - r); g["Wr"] += x.T @ dar; g["Ur"] += h.T @ dar; g["br"] += dar.sum(0); dhp += dar @ p["Ur"].T
        dh = dhp
    return float(np.sqrt(sum((v ** 2).sum() for v in g.values())))


def norms(net, k=60, seed=5):
    r = np.random.default_rng(seed); out = []
    for _ in range(k):
        X, Y = L.batch(r, [int(c) for c in r.choice(L.CHILD, 32)]); out.append(raw_norm(net, X, Y))
    return np.array(out)


# (а)
L.DAY = 10000
net = L.Net(np.random.default_rng(1), 90); st = L.new_state(); n0 = norms(net)
for d in range(3): L.live_day(net, st, 1, 0, "child", d, L.CHILD, [], 1.)
n3 = norms(net)
print(f"(а) ‖g‖ до отсечения: свежая — макс {n0.max():.3f}, доля > 5: {(n0 > 5).mean():.3f}; после 3 суток — макс {n3.max():.3f}, доля > 5: {(n3 > 5).mean():.3f}")

# (в) — на сети после 3 суток (та же net)
pr = L.probe_set(L.CHILD); P0 = [net.fwd(X)[1] for X, _ in pr]
trial = L.copy_net(net); L.shrink_perturb(trial, np.random.default_rng(62)); target = L.kl_damage(P0, trial, pr)
sg, got = L.match_damage(L.copy_net(net), target, pr, np.random.default_rng(63))
print(f"(в) после 3 суток детства: KL сжатия {target:.4f}, σ равной порчи {sg:.3f}, достигнутый KL {got:.4f}")

# (б)
cnt = {"c": 0}; orig = L.Net.consolidate
def spy(s, mem, r, make=None):
    cnt["c"] += 1; return orig(s, mem, r, make)
L.Net.consolidate = spy; L.DAY = 640
for k in (1, 2, 4):
    cnt["c"] = 0; net = L.Net(np.random.default_rng(92), 90); st = L.new_state()
    for d in range(4): L.live_day(net, st, 92, 1, "R90", d, L.AREAS[1], L.CHILD, .5, slow=k)
    print(f"(б) slow = {k}: шагов Adam {net.t}, консолидаций {cnt['c']}, шагов на консолидацию {net.t / cnt['c']:.1f}, пачек в памяти {len(st['mem'])}")
L.Net.consolidate = orig
