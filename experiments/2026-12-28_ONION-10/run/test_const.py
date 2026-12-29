"""Почему большой вшитый файл лежит в программе несколько раз: игрушка из трёх пакетов. python3 -B test_const.py [выпуск компилятора, например 1.101.0]
Файл вшит один раз, в пакете low, и нужен трём пакетам. Считаем, сколько раз он лежит в готовой программе, когда он объявлен как const и как static."""
import random, subprocess, sys, tempfile
from pathlib import Path
rustc = ["rustc", *([f"+{sys.argv[1]}"] if len(sys.argv) > 1 else [])]; DATA = random.Random(1).randbytes(200_000)
LOW = 'pub WORD BIG: &[u8] = include_bytes!("big.bin"); #[inline(never)] pub fn here(i: usize) -> u8 { BIG[i] }\n'; MID = 'extern crate low; #[inline(never)] pub fn there(i: usize) -> u8 { low::BIG[i + 1] }\n'
TOP = 'extern crate low; extern crate mid; fn main() { let i = std::env::args().count(); println!("{} {} {}", low::here(i), mid::there(i), low::BIG[i + 2]); }\n'
def copies(word, level="3"):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "big.bin").write_bytes(DATA)
        for name, text in (("low", LOW.replace("WORD", word)), ("mid", MID), ("top", TOP)):
            (Path(d) / f"{name}.rs").write_text(text); subprocess.run([*rustc, "-C", f"opt-level={level}", *(["--crate-type", "rlib"] if name != "top" else []), f"{name}.rs", "-L", "."], cwd=d, check=True, capture_output=True)
        said = subprocess.run([f"{d}/top"], capture_output=True, text=True, check=True).stdout.split(); assert said == [str(DATA[i]) for i in (1, 2, 3)], said
        return (Path(d) / "top").read_bytes().count(DATA)
got = {(w, l): copies(w, l) for w in ("const", "static") for l in ("3", "s")}; print(got)
assert all(got["static", l] == 1 for l in "3s") and all(got["const", l] > 1 for l in "3s"), got
print("const: копия у каждого пакета, который берёт файл; static: одна на всех")
