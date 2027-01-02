"""Вторая волна FMM-01 р4: новые одиночные правки escape.py, не из первой волны — не подогнан ли мой патч к своим мутантам."""
M2 = [
 ("F02", 'ins = [t for t in terms if inside(t, sub, full)]', 'ins = [t for t in terms if inside(t, full, sub)]'),
 ("F03", '        n += sum(v * (v - 1) // 2 for v in cnt.values())', '        n = sum(v * (v - 1) // 2 for v in cnt.values())'),
 ("F04", 'cur[i] += 1; out.append(tuple(cur))', 'out.append(tuple(cur)); cur[i] += 1'),
 ("F07", 'str(seed), str(steps), str(L_PLUS)', 'str(seed), str(steps + 1), str(L_PLUS)'),
 ("F08", '"".join(f"{a:x} {b:x} {c:x}\\n" for a, b, c in init)', '"".join(f"{a:x} {c:x} {b:x}\\n" for a, b, c in init)'),
 ("F09", 'hit = [(rk, sec) for rk, _, sec in res["traj"]', 'hit = [(rk, sec) for rk, sec, _ in res["traj"]'),
 ("F10", '"best": len(best_full),', '"best": len(res["best"]),'),
 ("F12", 'self.r["best"] = len(self.best)', 'self.r["best"] = len(last_cur)'),
 ("F15", '        used += steps; k += 1\n', '        used += steps\n'),
 ("F16", 'return R.done(cur if cur is not None else S.standard(*FULL))', 'return R.done(S.standard(*FULL))'),
 ("F17", 'for lad in range(P["ladders"]):', 'for lad in range(P["ladders"] - 1):'),
 ("F19", 'f48 = [r["first48"]["iters_before"] for r in recs if r["first48"]]', 'f48 = [r["first48"]["call"] for r in recs if r["first48"]]'),
 ("F20", '"best_min": min(best)', '"best_min": max(best)'),
 ("F21", 'summ = summary(good) if good else {"runs": 0, "truth": False}', 'summ = summary(recs) if good else {"runs": 0, "truth": False}'),
 ("F22", 'seeds = [s + DRY_SHIFT for s in SEEDS[a.branch]][:2] if a.dry else list(SEEDS[a.branch])', 'seeds = [s + DRY_SHIFT for s in SEEDS[a.branch]][:2] if a.dry else list(SEEDS[a.branch])[:5]'),
]
