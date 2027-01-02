"""Раннер моих мутантов (LADDER-01, раунд 2). Копии kid/ — в work/<id>/ папки раунда; общий код не трогается.
python3 run_mutants.py <цель> [id ...]   цель: author (kid/test_ladder.py и kid/ladder_read.py --selftest автора)
                                          | mine (мои проверки: test_ladder_wiring.py и selftest_read.py из папки раунда)
                                          | patched (самопроверка автора с моими патчами — после правок)
Пишет results_<цель>.json: id → {"killed": bool, "rc": код, "fail": провалившиеся проверки}. --list — только список."""
import json, os, shutil, subprocess, sys, importlib.util
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
spec = importlib.util.spec_from_file_location("ms", os.path.join(HERE, "mutants_spec.py")); ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
FILES = ["ladder.py", "ladder_read.py", "test_ladder.py", "kid2.py", "gru.py", "tstat.py"]
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")


def tests_for(target, f):
    """Команды проверок (из корня копии). Мои проверки лежат в папке раунда и зовут модули копии по пути."""
    if target == "author":
        return [["python3", "kid/test_ladder.py"]] if f.endswith("ladder.py") and "read" not in f else [["python3", "kid/ladder_read.py", "--selftest"]]
    if target == "patched":  # самопроверка автора с моими патчами и мои проверки — вместе
        if "read" in f: return [["python3", "kid/ladder_read.py", "--selftest"], ["python3", os.path.join(HERE, "selftest_read.py"), "kid"]]
        return [["python3", "kid/test_ladder.py"], ["python3", os.path.join(HERE, "test_ladder_wiring.py"), "kid"]]
    if target == "mine":
        return [["python3", os.path.join(HERE, "test_ladder_wiring.py"), "kid"]] if "read" not in f else [["python3", os.path.join(HERE, "selftest_read.py"), "kid"]]
    raise SystemExit("цель: author | mine | patched")


def run_one(m, target):
    mid, f, old, new, what = m
    w = os.path.join(HERE, "work", f"{target}_{mid}"); shutil.rmtree(w, ignore_errors=True); os.makedirs(os.path.join(w, "kid"))
    for x in FILES: shutil.copy(os.path.join(ROOT, "kid", x), os.path.join(w, "kid", x))
    if target == "patched":
        for d in ("ladder.diff", "ladder_read.diff", "test_ladder.diff"):
            subprocess.run(["patch", "-s", "-p1", "-i", os.path.join(HERE, "patch", d)], cwd=w, check=True)
    p = os.path.join(w, f); s = open(p).read()
    if target == "patched" and s.count(old) != 1:  # строку мутанта переписал мой патч — мутант к исправленному коду неприменим
        shutil.rmtree(w, ignore_errors=True)
        return mid, {"what": what, "file": f, "killed": None, "skip": "строка изменена патчем", "rc": [], "fail": []}
    assert s.count(old) == 1, (mid, s.count(old)); open(p, "w").write(s.replace(old, new))
    out = {"what": what, "file": f, "killed": False, "rc": [], "fail": []}
    for cmd in tests_for(target, f):
        try:
            r = subprocess.run(cmd, cwd=w, env=ENV, capture_output=True, text=True, timeout=600)
            rc, txt = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            rc, txt = -9, "таймаут"
        out["rc"].append(rc)
        if rc != 0:
            out["killed"] = True
            out["fail"] += [ln[:160] for ln in txt.splitlines() if ln.startswith("ПРОВАЛ") or "Error" in ln or "таймаут" in ln][:6]
    shutil.rmtree(w, ignore_errors=True)
    return mid, out


def main():
    if "--list" in sys.argv:
        for m in ms.MUTANTS: print(m[0], m[1], m[4])
        return
    target = sys.argv[1]; ids = sys.argv[2:]
    todo = [m for m in ms.MUTANTS if not ids or m[0] in ids]
    with ThreadPoolExecutor(4) as ex: res = dict(ex.map(lambda m: run_one(m, target), todo))
    path = os.path.join(HERE, f"results_{target}.json")
    old = json.load(open(path)) if os.path.exists(path) and ids else {}
    old.update(res); json.dump(old, open(path, "w"), ensure_ascii=False, indent=1)
    alive = [k for k, v in res.items() if v["killed"] is False]
    skip = [k for k, v in res.items() if v["killed"] is None]
    print(f"{target}: мутантов {len(res)}, неприменимо {len(skip)} ({' '.join(skip)}), убито {len(res) - len(alive) - len(skip)}, живых {len(alive)}: {' '.join(alive)}")


if __name__ == "__main__":
    main()
