"""Мутанты генератора заданий docs/school/jobs/make_day.py (SCHOOL р2). Самопроверки генератора у автора нет; его проверка — --check
дней 2 и 3 с параметрами журнала («совпадает», make_day.py, докстринг). Мутант жив у автора, если обе --check дают код 0.
python3 mutants_gen.py   — пишет results_gen.jsonl"""
import json, os, shutil, subprocess, sys, tempfile
REPO = "/home/user/Neu"; COMMIT = "274798af6fc633d6062bd5f2ea9f070c34535fa0"; HERE = os.path.dirname(os.path.abspath(__file__))
G = "docs/school/jobs/make_day.py"
M = [
 ("MD01", "if i != 2)", "if i != 3)", "сверка пропускает строку 4, а не 3"),
 ("MD02", "ok = len(have) == len(want) and all(", "ok = all(", "длина не сверяется (обрезанное или удлинённое задание проходит)"),
 ("MD03", '("__REF__", REF)', '("__REF__", PREV)', "опора ворот = состояние прошлого дня"),
 ("MD04", "and all(a == b for", "and any(a == b for", "любая совпавшая строка — «совпадает»"),
 ("MD05", 'out = f"gha_par/school_d{int(NN):02d}.sh"', 'out = f"gha_par/school_d{int(NN)}.sh"', "номер дня без нуля"),
 ("MD06", 'f"# Школа Ноя, учебный день {int(NN)}"', 'f"# Школа Ноя, учебный день {int(NN) - 1}"', "номер дня в заголовке"),
 ("MD07", "sys.exit(0 if ok else 1)", "sys.exit(0)", "--check всегда код 0"),
 ("MD08", "a == b for i, (a, b)", "a.strip() == b.strip() for i, (a, b)", "пробелы по краям строк не сверяются"),
 ("MD09", '("__GROWS__", GROWS), ("__MIN__", MIN)', '("__GROWS__", GROWS), ("__MIN__", GROWS)', "бюджет = рост"),
 ("MD10", '("__PREVSUM__", PREVSUM), ("__PREV__", PREV)', '("__PREV__", PREV), ("__PREVSUM__", PREVSUM)', "порядок замен (ожидаю эквивалент: __PREV__ не входит в __PREVSUM__)"),
 ("MD11", "    left = re.findall", "    left = []  # re.findall", "незаменённое место не ловится"),
 ("MD12", "if len(args) != 7:", "if len(args) < 6:", "шесть параметров принимаются"),
]
def base(p): return subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:{p}"], check=True, capture_output=True, text=True).stdout
def make(mut):
    d = tempfile.mkdtemp(prefix="gen_", dir="/tmp/claude-0/s/165575337334/scratchpad/rv2")
    for f in (G, "docs/school/jobs/school_day.sh", "gha_par/school_d02.sh", "gha_par/school_d03.sh"):
        os.makedirs(os.path.join(d, os.path.dirname(f)), exist_ok=True); t = base(f)
        if mut and f == G: assert t.count(mut[1]) == 1, (mut[0], t.count(mut[1])); t = t.replace(mut[1], mut[2])
        open(os.path.join(d, f), "w").write(t)
    shutil.copy(os.path.join(HERE, "test_make_day.py"), os.path.join(d, "docs/school/jobs/test_make_day.py")); return d
D2 = ["2", "gha_out/school_d01/state", "gha_out/school_d01_v2/summary.json", "gha_out/kid6_grow/state", "1", "29:30", "155"]
D3 = ["3", "gha_out/school_d02/state", "gha_out/school_d02/summary.json", "gha_out/kid6_grow/state", "1", "29:30", "155"]
def run(mut):
    d = make(mut); env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    a = [subprocess.run([sys.executable, G, "--check", *P], cwd=d, capture_output=True, text=True, env=env).returncode for P in (D2, D3)]
    r = subprocess.run([sys.executable, "docs/school/jobs/test_make_day.py", "--all"], cwd=d, capture_output=True, text=True, env=env)
    fails = [l[:90] for l in r.stdout.splitlines() if l.startswith("ПРОВАЛ")]
    shutil.rmtree(d, ignore_errors=True)
    return {"author_check_rc": a, "author": "alive" if a == [0, 0] else "killed", "mine": "alive" if r.returncode == 0 and not fails else "killed",
            "mine_fails": fails, "tail": r.stdout[-150:] + r.stderr[-200:]}
if __name__ == "__main__":
    out = []
    b = run(None); b["id"] = "BASE"; out.append(b); print(json.dumps(b, ensure_ascii=False))
    for m in M:
        r = run(m); r.update(id=m[0], note=m[3]); out.append(r); print(json.dumps(r, ensure_ascii=False)[:400])
    open(os.path.join(HERE, "results_gen.jsonl"), "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out))
