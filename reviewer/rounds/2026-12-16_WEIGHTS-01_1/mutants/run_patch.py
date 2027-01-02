"""Живые мутанты против дополнения проверяющего test_wdiary_r1.py (и вместе с самопроверками автора).
python3 run_patch.py ID … → дописывает patch_r1.json"""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(HERE, "..")
RES = os.path.join(HERE, "patch_r1.json"); res = json.load(open(RES)) if os.path.exists(RES) else {}
for mid in sys.argv[1:]:
    d = os.path.join(R, "_tmp", "mut", mid); shutil.copy(os.path.join(R, "test_wdiary_r1.py"), d); os.makedirs(os.path.join(d, "tmp"), exist_ok=True)
    t = time.time()
    p = subprocess.run([sys.executable, os.path.join(d, "test_wdiary_r1.py")], capture_output=True, text=True, timeout=200,
                       env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", TMPDIR=os.path.join(d, "tmp")))
    out = p.stdout.strip().splitlines(); alive = p.returncode == 0 and out and out[-1].startswith("ИТОГ: всё прошло")
    fails = [l[5:60] for l in out if l.startswith("СБОЙ")] or ([] if alive else ["падение: " + ((p.stderr.strip().splitlines() or ["?"])[-1])[:120]])
    res[mid] = {"alive_on_patch": bool(alive), "fails": fails, "sec": round(time.time() - t, 1)}
    print(mid, "ЖИВ" if alive else "убит", fails[:2], res[mid]["sec"], flush=True)
    shutil.rmtree(os.path.join(d, "tmp"), ignore_errors=True)
json.dump(res, open(RES, "w"), ensure_ascii=False, indent=1)
