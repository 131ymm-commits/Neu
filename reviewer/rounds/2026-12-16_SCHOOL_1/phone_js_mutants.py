"""Положительные контроли правды Г5 (SCHOOL р1): страница 24748b79 с одной правкой формулы задачи предмета 1 — сверка автора
kid/test_phone_js.py (NOAH_SUBJ=1) должна упасть. Точная копия страницы — пройти (прогон phone_patched_test_js.log — на странице с моим патчем;
копия без правок — прогон координатора). Запуск: python3 phone_js_mutants.py → phone_js_mutants.json"""
import json, os, shutil, subprocess, sys
SP = "/tmp/claude-0/s/165575337334/scratchpad"; HERE = os.path.dirname(os.path.abspath(__file__)); REPO = "/home/user/Neu"; C = "24748b79"
JM = [("JM1", "if(c>bc){bc=c;best=d}", "if(c>=bc){bc=c;best=d}", "самая частая цифра: при ничьей большая цифра"),
      ("JM2", "return k<s.length?+s[s.length-1-k]:0", "return k<s.length?+s[k]:0", "цифра в разряде (b mod 7): счёт от старшей"),
      ("JM3", "return Math.min(9,d.indexOf(Math.max(...d)))", "return Math.min(9,d.lastIndexOf(Math.max(...d)))", "место наибольшей: последнее вхождение"),
      ("JM4", "return Math.min(9,d.indexOf(Math.min(...d)))", "return d.indexOf(Math.min(...d))", "место наименьшей: без обрезки до 9 (разряды 10–12 у 11–13-значных)")]
page = subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{C}:apps/phone/index.html"], capture_output=True, text=True, check=True).stdout
out = {}
ids = sys.argv[1:] or [j[0] for j in JM]
for jid, old, new, what in JM:
    if jid not in ids: continue
    assert page.count(old) == 1, (jid, page.count(old))
    R = os.path.join(SP, "jm", jid); shutil.rmtree(R, ignore_errors=True); os.makedirs(os.path.join(R, "apps", "phone"))
    shutil.copytree(os.path.join(SP, "phroot", "kid"), os.path.join(R, "kid")); os.symlink(os.path.join(REPO, ".git"), os.path.join(R, ".git"))
    open(os.path.join(R, "apps", "phone", "index.html"), "w").write(page.replace(old, new))
    tmp = os.path.join(SP, "tmpjm", jid); os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, NOAH_SUBJ="1", GIT_OPTIONAL_LOCKS="0", TMPDIR=tmp, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "kid/test_phone_js.py"], cwd=R, env=env, capture_output=True, text=True, timeout=900)
    out[jid] = {"what": what, "rc": p.returncode, "caught": p.returncode != 0, "tail": (p.stderr or p.stdout)[-300:]}
    print(jid, out[jid]["caught"], flush=True); shutil.rmtree(R, ignore_errors=True)
prev = json.load(open(os.path.join(HERE, "phone_js_mutants.json"))) if os.path.exists(os.path.join(HERE, "phone_js_mutants.json")) else {}
prev.update(out); json.dump(prev, open(os.path.join(HERE, "phone_js_mutants.json"), "w"), ensure_ascii=False, indent=1)
