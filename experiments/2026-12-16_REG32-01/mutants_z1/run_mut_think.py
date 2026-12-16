# Мои мутанты ветвей шагов на размышление kid/reg32.py (think, thinkpre, base2; замысел REG32-01, 16.12.2026). Запуск из корня:
#   python3 experiments/2026-12-16_REG32-01/mutants_z1/run_mut_think.py
# Как run_mut.py: копия kid/reg32.py с одной правкой во временной папке; убит, если его самопроверка падает.
import os, subprocess, sys, shutil, tempfile
SRC = "kid/reg32.py"; s0 = open(SRC).read(); TMP = tempfile.mkdtemp(prefix="reg32_mutt_")
M = [
 ("T01 think: пустой шаг перед числом", 'return np.ascontiguousarray(np.concatenate([X, Z] if w == "post" else [Z, X]))', 'return np.ascontiguousarray(np.concatenate([Z, X]))'),
 ("T02 thinkpre: пустой шаг после числа", 'return np.ascontiguousarray(np.concatenate([X, Z] if w == "post" else [Z, X]))', 'return np.ascontiguousarray(np.concatenate([X, Z]))'),
 ("T03 think без пустого шага", 'PAUSE = {"think": "post", "thinkpre": "pre"}', 'PAUSE = {"thinkpre": "pre"}'),
 ("T04 пустой шаг — не ноль (цифра 0 у a)", 'Z = np.zeros((THINK,) + X.shape[1:], X.dtype)', 'Z = np.zeros((THINK,) + X.shape[1:], X.dtype); Z[..., 0] = 1'),
 ("T05 два пустых шага", 'THINK = 1  #', 'THINK = 2  #'),
 ("T06 пустой шаг в середине числа", 'return np.ascontiguousarray(np.concatenate([X, Z] if w == "post" else [Z, X]))', 'return np.ascontiguousarray(np.concatenate([X[:1], Z, X[1:]] if w == "post" else [Z, X]))'),
 ("T07 итог без пустого шага", 'final={f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in LENS}', 'final={f"acc{L}": acc(net, TS[L][0], TS[L][1]) for L in LENS}'),
 ("T08 кривая без пустого шага", 'curve.append({"step": it, **{f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in CURVE}})', 'curve.append({"step": it, **{f"acc{L}": acc(net, TS[L][0], TS[L][1]) for L in CURVE}})'),
 ("T09 пробник без пустого шага", 'probe=probe(net, (pad(arm, PS[0]), PS[1], PS[2]))', 'probe=probe(net, PS)'),
 ("T10 обучение без пустого шага", 'X = pad(arm, encode(a, b, T)); Y = truth(a, b)', 'X = encode(a, b, T); Y = truth(a, b)'),
 ("T11 base2 — другие веса", 'ri = np.random.default_rng([seed, 32])', 'ri = np.random.default_rng([seed, 32] + ([1] if arm == "base2" else []))'),
 ("T12 think с головами", '"think": "",', '"think": "a",'),
 ("T13 λ в json и у ветвей без голов", 'lam=lam if ARMS[arm] else 0.', 'lam=lam if arm != "base" else 0.'),
 ("T14 think лишний раз берёт числа", 'T, a, b = numbers(rng, B); X = pad(arm, encode(a, b, T)); Y = truth(a, b)', 'T, a, b = numbers(rng, B); X = pad(arm, encode(a, b, T)); Y = truth(a, b)\n        if arm == "think": rng.random()'),
 ("T15 нет отказа головам с пустыми шагами", '    assert arm not in PAUSE, "головы и пустые шаги', '    assert True or arm not in PAUSE, "головы и пустые шаги'),
 ("T16 pad меняет вход ветвей без шагов", '    if not w or not THINK: return X', '    if not THINK: return X\n    if not w: return np.ascontiguousarray(np.concatenate([X, np.zeros((1,) + X.shape[1:], X.dtype)]))'),
]
alive = []
for nm, a, b in M:
    assert s0.count(a) == 1, (nm, s0.count(a))
    d = os.path.join(TMP, nm.split()[0]); os.makedirs(d, exist_ok=True)
    for f in ("subjects.py", "gru.py", "kid2.py", "probe32.py"): shutil.copy(os.path.join("kid", f), d)
    open(f"{d}/reg32.py", "w").write(s0.replace(a, b))
    r = subprocess.run([sys.executable, f"{d}/reg32.py", "--selftest"], capture_output=True, text=True, timeout=600, env={**os.environ, "TMPDIR": os.path.abspath(d)})
    killed = r.returncode != 0
    fails = [l for l in r.stdout.splitlines() if l.startswith("✗")]
    print(("убит " if killed else "ЖИВ  ") + nm + (f"  ({len(fails)} провалов; {fails[0][:90] if fails else r.stderr.strip().splitlines()[-1][:90] if r.stderr.strip() else ''})" if killed else "  " + r.stdout.strip().splitlines()[-1]), flush=True)
    if not killed: alive.append(nm)
print(f"ИТОГ: живых {len(alive)} из {len(M)}" + (": " + "; ".join(alive) if alive else ""))
