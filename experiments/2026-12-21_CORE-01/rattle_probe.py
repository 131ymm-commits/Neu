# CORE-01: проба сборки Rattle (anthropics/rattle, bootstrap.sh) на Kaggle CPU — дойдёт ли за 11 ч; без анализа.
import subprocess, time, os
t = time.time(); log = open("/kaggle/working/rattle_probe.txt", "w")
def sh(c, to=None):
    log.write(f"\n$ {c}\n"); log.flush()
    r = subprocess.run(c, shell=True, stdout=log, stderr=subprocess.STDOUT, timeout=to); log.write(f"[код {r.returncode}, {int(time.time()-t)} с]\n"); log.flush(); return r.returncode
sh("nproc; free -g; df -h /kaggle/working | tail -1")
sh("curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal")
os.environ["PATH"] = os.path.expanduser("~/.cargo/bin") + ":" + os.environ["PATH"]
sh("git clone -q --depth 1 https://github.com/anthropics/rattle /kaggle/temp/rattle")
try: sh("cd /kaggle/temp/rattle/rattle && ./bootstrap.sh", to=11 * 3600 - int(time.time() - t) - 600)
except subprocess.TimeoutExpired: log.write("\nОСТАНОВЛЕНО ПО ВРЕМЕНИ\n")
sh("ls -la /kaggle/temp/rattle/rattle/build 2>&1 | head; /kaggle/temp/rattle/rattle/build/rattle --version 2>&1 | head -3")
