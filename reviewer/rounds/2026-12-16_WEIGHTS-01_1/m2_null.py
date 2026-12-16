"""Нулевой уровень М2: изотропный Δ (гаусс) и Δ со случайными знаками при тех же |Δ| — доля калибровки по коду kid/wdiary.gauge_share."""
import os, sys
sys.path.insert(0, sys.argv[1]); import numpy as np, wdiary as W
for IN, H in ((55, 210), (61, 240)):
    rng = np.random.default_rng(7); sh = []
    shp = {"Wz": (IN, H), "Wr": (IN, H), "Wn": (IN, H), "Uz": (H, H), "Ur": (H, H), "Un": (H, H), "bz": (H,), "br": (H,), "bn": (H,), "Wo": (H, 10), "bo": (10,)}
    for _ in range(20):
        D = {k: rng.normal(size=s) for k, s in shp.items()}; sh.append([W.gauge_share(D, IN)[x] for x in ("share_S", "share_all")])
    sh = np.array(sh); NS = 3 * IN * H + 3 * H + 10 * H + 10; NA = NS + 3 * H * H
    print(f"IN {IN} H {H}: share_S {sh[:,0].mean():.4f} ± {sh[:,0].std():.4f} (формула (10H+1)/N_S = {(10*H+1)/NS:.4f}); share_all {sh[:,1].mean():.4f} (формула {(10*H+1)/NA:.4f})")
