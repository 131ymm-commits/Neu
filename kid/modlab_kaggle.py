"""MODLAB: сборка одного файла для ноутбука Kaggle. kid2.py, gru.py, modlab.py вкладываются целиком (base64) с суммами sha256;
ноутбук сверяет суммы, гоняет modlab.py с одним потоком BLAS на процесс и пишет сводку по плану (modlab.py --summary).
python3 kid/modlab_kaggle.py <выход.py> [аргументы modlab.py, например --steps 100000 --seeds 0-9 --mods 3,7 --par 4]"""
import base64, hashlib, json, os, sys

H = os.path.dirname(os.path.abspath(__file__))
NAMES = ("kid2.py", "gru.py", "modlab.py")
RUNNER = r'''
import base64, hashlib, json, os, platform, subprocess, sys, time
W = "/kaggle/working"; C = os.path.join(W, "code"); OUT = os.path.join(W, "out"); os.makedirs(C, exist_ok=True); os.makedirs(OUT, exist_ok=True)
log = {"start": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "args": ARGS, "sha256": {n: v[0] for n, v in FILES.items()}}
bad = []
for name, (sha, b64) in FILES.items():
    data = base64.b64decode(b64); open(os.path.join(C, name), "wb").write(data)
    if hashlib.sha256(data).hexdigest() != sha: bad.append(name)
log["hash_mismatch"] = bad
import numpy
log["versions"] = {"python": platform.python_version(), "numpy": numpy.__version__}; log["cpu"] = os.cpu_count()
def save(): json.dump(log, open(os.path.join(OUT, "log.json"), "w"), ensure_ascii=False, indent=1)
save()
if bad: sys.exit("суммы sha256 не сошлись: " + ", ".join(bad))
env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
t0 = time.time()
r = subprocess.run([sys.executable, os.path.join(C, "modlab.py"), OUT] + ARGS, env=env)
log["returncode"] = r.returncode; log["seconds"] = round(time.time() - t0, 1); save()
r = subprocess.run([sys.executable, os.path.join(C, "modlab.py"), OUT, "--summary"], env=env)
log["summary_returncode"] = r.returncode; log["end"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()); save()
'''


def main():
    out, args = sys.argv[1], sys.argv[2:]
    files = {}
    for n in NAMES:
        data = open(os.path.join(H, n), "rb").read()
        files[n] = (hashlib.sha256(data).hexdigest(), base64.b64encode(data).decode())
    head = "# MODLAB (KIDLAB-01, волна 12): собрано kid/modlab_kaggle.py; суммы sha256 вложенных файлов:\n"
    head += "".join(f"#   {n} {files[n][0]}\n" for n in NAMES)
    open(out, "w", encoding="utf-8").write(head + f"ARGS = {json.dumps(args)}\nFILES = {json.dumps(files)}\n" + RUNNER)
    print(out, {n: files[n][0][:12] for n in NAMES})


if __name__ == "__main__":
    main()
