# Мои мутанты kid/reg32.py (замысел REG32-01, 16.12.2026). Запуск из корня репозитория:
#   python3 experiments/2026-12-16_REG32-01/mutants_z1/run_mut.py
# Каждый мутант — копия kid/reg32.py с одной правкой во временной папке (рядом — копии модулей, которые он импортирует);
# убит, если его самопроверка падает. Папки мутантов — в системной временной папке, в репозиторий не пишутся.
import os, subprocess, sys, shutil, tempfile
SRC = "kid/reg32.py"; s0 = open(SRC).read(); TMP = tempfile.mkdtemp(prefix="reg32_mut_")
M = [
 ("M01 головы a от младшей", "pa = np.stack([a // 10 ** (T - 1 - t) for t in range(T)])", "pa = np.stack([a % 10 ** (t + 1) for t in range(T)])"),
 ("M02 голова на h_t вместо h_{t+1}", "dh = dh + s._head(hT if t == T_ - 1 else cache[t + 1][1], t, n_, w, T_, g)", "dh = dh + s._head(cache[t][1], t, n_, w, T_, g)"),
 ("M03 без головы на последнем шаге", "if s.heads and s.lam:\n", "if s.heads and s.lam and t < T_ - 1:\n"),
 ("M04 вес без деления на число голов", "c = s.lam * w / (n_ * T_ * nh)", "c = s.lam * w / (n_ * T_)"),
 ("M05 regshuf без перестановки", "pm = rp.permutation(B); tg = {k: v[:, pm] for k, v in tg.items()}", "pm = rp.permutation(B)"),
 ("M06 regshuf из потока чисел", "pm = rp.permutation(B)", "pm = rng.permutation(B)"),
 ("M07 инициализация зависит от ветви", "ri = np.random.default_rng([seed, 32])", "ri = np.random.default_rng([seed, 32, len(arm)])"),
 ("M08 голова b по модулю 10", "out[\"b\"] = (pb % 7).astype(np.int64)", "out[\"b\"] = (pb % 10 % 7).astype(np.int64)"),
 ("M09 правда b mod 10", "FN = next(f for nm, f in subjects.tasks(1) if nm == TASK)", "FN = lambda a, b: subjects._dig(a, b % 10 % 7 if b % 10 < 7 else 0)"),
 ("M10 вход не развёрнут (lsb)", "return np.ascontiguousarray(X[::-1])", "return np.ascontiguousarray(X)"),
 ("M11 угадывание по первому классу", "guess={f\"guess{L}\": float(np.bincount(TS[L][1], minlength=10).max() / NTEST) for L in LENS}", "guess={f\"guess{L}\": float((TS[L][1] == 0).mean()) for L in LENS}"),
 ("M12 мерные наборы от сида", "r = np.random.default_rng(3240); out = {}", "r = np.random.default_rng(3240 + int(time.time()) % 2); out = {}"),
 ("M13 пробник b mod 10", "y = (b % 7).astype(np.int64); out[\"bmod7\"] = ridge_probe(hT[tr], y[tr], hT[te], y[te], 7)", "y = (b % 10 % 7).astype(np.int64); out[\"bmod7\"] = ridge_probe(hT[tr], y[tr], hT[te], y[te], 7)"),
 ("M14 dh заменён, а не прибавлен", "dh = dh + s._head(hT if t == T_ - 1 else cache[t + 1][1], t, n_, w, T_, g)", "dh = s._head(hT if t == T_ - 1 else cache[t + 1][1], t, n_, w, T_, g) + 0 * dh"),
 ("M15 голова без веса примера", "c = s.lam * w / (n_ * T_ * nh)", "c = s.lam * np.ones_like(w) / (n_ * T_ * nh)"),
 ("M16 голова b без градиента в сеть", "g[\"Rb\"] += hh.T @ Q; g[\"rb\"] += Q.sum(0); dh = dh + Q @ s.p[\"Rb\"].T", "g[\"Rb\"] += hh.T @ Q; g[\"rb\"] += Q.sum(0)"),
 ("M17 точность голов: голова k по разряду 0", "out.update({f\"a{k}\": float((Z[:, k].argmax(1) == tg[\"a\"][T - 1][:, k]).mean()) for k in range(7)})", "out.update({f\"a{k}\": float((Z[:, k].argmax(1) == tg[\"a\"][T - 1][:, 0]).mean()) for k in range(7)})"),
 ("M18 regb без головы b", "\"regb\": \"ab\"", "\"regb\": \"a\""),
 ("M19 пробник: обучение и проверка — одни примеры", "tr, te = slice(0, 4000), slice(4000, NPROBE)", "tr, te = slice(0, 4000), slice(0, 2000)"),
 ("M20 числа обучения: длины 1–6", "T = nd or int(rng.integers(1, TRAIN_D + 1))", "T = nd or int(rng.integers(1, TRAIN_D))"),
 ("M21 общие веса RegGRU из другого потока", "super().__init__(rng); H = kid2.H", "super().__init__(np.random.default_rng(1)); H = kid2.H"),
 ("M22 головы: цифра k+1", "out[\"a\"] = np.stack([(pa // 10 ** k) % 10 for k in range(7)], 2)", "out[\"a\"] = np.stack([(pa // 10 ** (k + 1)) % 10 for k in range(7)], 2)"),
 ("M23 обрезка нормы градиента 50", "if nrm > 5: g = {k: v * 5 / nrm for k, v in g.items()}\n        return g, P\n\n    def head_acc", "if nrm > 50: g = {k: v * 50 / nrm for k, v in g.items()}\n        return g, P\n\n    def head_acc"),
]
alive = []
for nm, a, b in M:
    assert s0.count(a) == 1, (nm, s0.count(a))
    d = os.path.join(TMP, nm.split()[0]); os.makedirs(d, exist_ok=True)
    for f in ("subjects.py", "gru.py", "kid2.py", "probe32.py"): shutil.copy(os.path.join("kid", f), d)
    open(f"{d}/reg32.py", "w").write(s0.replace(a, b))
    r = subprocess.run([sys.executable, f"{d}/reg32.py", "--selftest"], capture_output=True, text=True, timeout=600, env={**os.environ, "TMPDIR": os.path.abspath(d)})
    killed = r.returncode != 0
    print(("убит " if killed else "ЖИВ  ") + nm + ("" if killed else "  " + r.stdout.strip().splitlines()[-1]))
    if not killed: alive.append(nm)
print(f"живых {len(alive)} из {len(M)}")
