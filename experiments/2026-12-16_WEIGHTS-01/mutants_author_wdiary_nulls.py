"""Мутанты автора для новых нулей kid/wdiary.py (четвёртый пилот: М5⊥ — ст. откл. и z, М2 — 199 выборок, М6 — n и z перестановки).
Каждый мутант — копия kid/*.py во временной папке с одной правкой wdiary.py; убит, если kid/test_wdiary.py там падает.
Запуск: python3 mutants_author_wdiary_nulls.py (≈ 35 с на мутант)."""
import glob, os, shutil, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
M = [
 ("N01", "s = float(np.sqrt(((x * y) ** 2).sum())) / (nx * ny)", "s = float(np.sqrt(np.abs(x * y).sum())) / (nx * ny)"),
 ("N02", "s = float(np.sqrt(((x * y) ** 2).sum())) / (nx * ny)", "s = float(((x * y) ** 2).sum()) / (nx * ny)"),
 ("N03", 'out["z_all"] = (out["all"] / s)', 'out["z_all"] = (out["all"] * s)'),
 ("N04", "s = float(np.sqrt(((x * y) ** 2).sum())) / (nx * ny)", "s = float(np.sqrt(((x * y) ** 2).sum())) / (nx * nx)"),
 ("N05", "int(sum(x >= obs[key] for x in v))", "int(sum(x > obs[key] for x in v))"),
 ("N06", "v = [f[key] for f in fl[:mc]]", "v = [f[key] for f in fl[reps:]]"),
 ("N07", '"z_perm": float(rho * np.sqrt(n - 1))', '"z_perm": float(rho * np.sqrt(n))'),
 ("N08", "rho = spearman(f, np.sqrt(d2)); n = int(f.size)", "rho = spearman(f, np.sqrt(d2)); n = int(f.size) - 1"),
 ("N09", 'f"mc_sd_{s}": float(np.std(v))', 'f"mc_sd_{s}": float(np.var(v))'),
 ("N10", "v = [f[key] for f in fl[:mc]]", "v = [f[key] for f in fl[:reps]]"),
 ("N11", '"signs_S": mean("share_S", reps)', '"signs_S": mean("share_S", mc)'),
 ("N12", 'f"mc_max_{s}": float(max(v))', 'f"mc_max_{s}": float(min(v))'),
]
EQUIV = {"N05": "равенство доли выборки и наблюдённой — событие меры ноль (непрерывная величина); при доле 0 (14к) все выборки строго больше"}
if __name__ == "__main__":
    src = open(os.path.join(R, "kid", "wdiary.py"), encoding="utf-8").read(); alive = []
    for mid, old, new in M:
        assert src.count(old) == 1, (mid, old)
        d = tempfile.mkdtemp()
        for f in glob.glob(os.path.join(R, "kid", "*.py")): shutil.copy(f, d)
        open(os.path.join(d, "wdiary.py"), "w", encoding="utf-8").write(src.replace(old, new))
        r = subprocess.run([sys.executable, os.path.join(d, "test_wdiary.py")], capture_output=True, text=True, timeout=300,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1"}, cwd=R)
        st = "убит" if r.returncode != 0 else ("жив (эквивалентен: " + EQUIV[mid] + ")" if mid in EQUIV else "ЖИВ"); print(mid, st, flush=True)
        if r.returncode == 0: alive.append(mid)
        shutil.rmtree(d, ignore_errors=True)
    real = [m for m in alive if m not in EQUIV]
    print(f"ИТОГ: мутантов {len(M)}, убито {len(M) - len(alive)}, живых {len(alive)} (из них эквивалентных {len(alive) - len(real)}): {', '.join(real) or 'нет'}")
