"""FMM-01, раунд 1 проверяющего: раннер мутантов.
Для каждого мутанта (mutants.py): копия кода коммита 2a9c9469 → одна правка → (1) самопроверка автора fmm/test_fmm.py;
(2) мера «меняет поведение»: для Python-модулей — проба probe.py, для C — нормированный вывод прогонов моей самопроверки
(без секунд) против исходного; (3) моя самопроверка test_fmm_c.py (часть А) — только у живых на самопроверке автора.
python3 run_mutants.py ПАПКА_FMM РАБОЧАЯ_ПАПКА [id ...] → results.json и results.md в папке раунда."""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
SRC, WORK = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
ONLY = set(sys.argv[3:])
sys.path.insert(0, HERE)
from mutants import M  # noqa: E402
FILES = ["flip.c", "pool.c", "flipcore.h", "scheme.py", "verify.py", "flip.py", "test_fmm.py"]
ENV = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")


def sh(cmd, cwd=None, timeout=120):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=ENV)
        return r.returncode, r.stdout, time.time() - t0
    except subprocess.TimeoutExpired:
        return -9, "", time.time() - t0


def prep(d, patch=None):
    if os.path.exists(d): shutil.rmtree(d)
    os.makedirs(d)
    for f in FILES: shutil.copy(os.path.join(SRC, f), d)
    if patch:
        _, f, old, new, _ = patch; p = os.path.join(d, f); s = open(p).read()
        assert s.count(old) == 1, (patch[0], s.count(old))
        open(p, "w").write(s.replace(old, new))


orig = os.path.join(WORK, "orig"); prep(orig)
rc, out, sec = sh([sys.executable, os.path.join(HERE, "test_fmm_c.py"), orig, "--json", os.path.join(WORK, "orig_suite.json"), "--c"])
assert rc == 0, out
rc, out, sec = sh([sys.executable, os.path.join(HERE, "test_fmm_c.py"), orig])
assert rc == 0, out
sh([sys.executable, os.path.join(HERE, "probe.py"), orig, os.path.join(WORK, "orig_probe.json")])
SUITE0 = json.load(open(os.path.join(WORK, "orig_suite.json"))); PROBE0 = json.load(open(os.path.join(WORK, "orig_probe.json")))
rows = []; t_all = time.time()
for mut in M:
    mid, f = mut[0], mut[1]
    if ONLY and mid not in ONLY: continue
    d = os.path.join(WORK, mid); prep(d, mut)
    rca, outa, _ = sh([sys.executable, "test_fmm.py"], cwd=d, timeout=120)
    alive_author = rca == 0
    diff = []
    if f.endswith(".py"):
        pj = os.path.join(WORK, mid + "_probe.json"); sh([sys.executable, os.path.join(HERE, "probe.py"), d, pj])
        pr = json.load(open(pj)) if os.path.exists(pj) else {}
        diff = sorted(k for k in set(PROBE0) | set(pr) if PROBE0.get(k) != pr.get(k))
        changed = bool(diff) or not pr
    killed_mine = None; changed_c = None
    if alive_author or not f.endswith(".py"):
        sj = os.path.join(WORK, mid + "_suite.json")
        if os.path.exists(sj): os.remove(sj)
        rcm, outm, secm = sh([sys.executable, os.path.join(HERE, "test_fmm_c.py"), d, "--json", sj] + ([] if f.endswith(".py") else ["--c"]), timeout=300)
        killed_mine = rcm != 0
        fails = [l[len("ПРОВАЛ "):].split("  [")[0][:60] for l in outm.split("\n") if l.startswith("ПРОВАЛ")]
        if not f.endswith(".py"):
            su = json.load(open(sj)) if os.path.exists(sj) else None
            if su is None: changed_c = True; diff = ["нет json (сборка или падение)"]
            else:
                diff = sorted(k for k in set(SUITE0) | set(su) if SUITE0.get(k) != su.get(k)); changed_c = bool(diff)
            changed = changed_c
    else:
        fails = []
    rows.append(dict(id=mid, file=f, what=mut[4], alive_author=alive_author, changed=changed, killed_mine=killed_mine,
                     diff=diff[:6], n_diff=len(diff), mine_fails=fails[:4]))
    print(mid, f, "жив у автора" if alive_author else "убит автором", "| меняет" if changed else "| не меняет",
          "| моя: убит" if killed_mine else ("| моя: жив" if killed_mine is False else ""), flush=True)
json.dump(dict(rows=rows, cpu_wall_s=round(time.time() - t_all, 1)), open(os.path.join(HERE, "results.json"), "w"), ensure_ascii=False, indent=1)
# сводка
by = {}
for r in rows:
    g = {"scheme.py": "правда: scheme.py", "verify.py": "правда: verify.py", "flip.py": "эталон: flip.py"}.get(r["file"], "перебор: " + r["file"])
    b = by.setdefault(g, dict(n=0, alive=0, alive_changed=0, alive_changed_mine_alive=0))
    b["n"] += 1; b["alive"] += r["alive_author"]; b["alive_changed"] += r["alive_author"] and r["changed"]
    b["alive_changed_mine_alive"] += r["alive_author"] and r["changed"] and r["killed_mine"] is False
L = ["| Группа | Мутантов | Живы на fmm/test_fmm.py | из них меняют поведение | из них живы и на моей самопроверке |", "|---|---|---|---|---|"]
for g, b in by.items(): L.append(f"| {g} | {b['n']} | {b['alive']} | {b['alive_changed']} | {b['alive_changed_mine_alive']} |")
tot = {k: sum(b[k] for b in by.values()) for k in ("n", "alive", "alive_changed", "alive_changed_mine_alive")}
L.append(f"| **всего** | {tot['n']} | {tot['alive']} | {tot['alive_changed']} | {tot['alive_changed_mine_alive']} |")
L += ["", "| id | файл | правка | жив у автора | меняет поведение | моя самопроверка | чем видно |", "|---|---|---|---|---|---|---|"]
for r in rows:
    mine = "—" if r["killed_mine"] is None else ("убит" if r["killed_mine"] else "**жив**")
    L.append(f"| {r['id']} | {r['file']} | {r['what']} | {'да' if r['alive_author'] else 'нет'} | {'да' if r['changed'] else 'нет'} | {mine} | "
             + "; ".join(r["mine_fails"][:2] or r["diff"][:2]).replace("|", "/") + " |")
open(os.path.join(HERE, "results.md"), "w").write("\n".join(L) + "\n")
print(json.dumps(tot, ensure_ascii=False), "время", round(time.time() - t_all, 1), "с")
