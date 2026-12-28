"""ONION-10: предел приёма «своя копия рядом». Две программы не могут держать каждая свою копию одного и того же пакета одной версии: список версий cargo не различает папки. python3 -B test_two_copies.py"""
import subprocess, sys, tempfile
from pathlib import Path
def pack(at, name, deps="", more=""): (at / "src").mkdir(parents=True); (at / "src/lib.rs").write_text(""); (at / "Cargo.toml").write_text(f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\n{deps}{more}')
def ask(second):
    """Общий корень и две программы; у первой копия пакета same лежит в a, у второй — в second."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); [pack(d / k, "same") for k in "ab"]; [pack(d / f"p{i}", f"p{i}", f'same = {{ path = "../{at}" }}\n') for i, at in ((1, "a"), (2, second))]; pack(d / "root", "root", 'p1 = { path = "../p1" }\np2 = { path = "../p2" }\n', "[workspace]\n")
        p = subprocess.run(["cargo", "metadata", "--format-version", "1", "--offline", "--quiet"], cwd=d / "root", capture_output=True, text=True); return p.returncode, p.stderr
assert ask("a") == (0, "")                                                             # одна копия на двоих — можно
code, said = ask("b"); assert code and "package collision in the lockfile" in said, (code, said)      # две копии в разных папках — нельзя
print("две копии одного пакета одной версии cargo не берёт;", subprocess.run(["cargo", "--version"], capture_output=True, text=True).stdout.strip())
