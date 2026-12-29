"""Моя игрушка: сколько копий большого вшитого файла даёт ОДИН пакет, который берёт его в нескольких местах. python3 -I -B cgu.py [выпуск]
low — пакет, где файл объявлен (const или static); mid — один пакет с тремя модулями, каждый берёт файл; top — программа, сама файл не берёт."""
import random, subprocess, sys, tempfile
from pathlib import Path
rustc = ["rustc", *([f"+{sys.argv[1]}"] if len(sys.argv) > 1 else [])]; DATA = random.Random(7).randbytes(300_000)
LOW = 'pub WORD BIG: &[u8] = include_bytes!("big.bin");\n'
MID = "".join(f'pub mod m{k} {{ #[inline(never)] pub fn f(i: usize) -> u8 {{ low::BIG[i + {k}] }} #[inline(never)] pub fn g(x: &[u8]) -> bool {{ x == low::BIG }} }}\n' for k in range(3))
TOP = 'fn main() { let i = std::env::args().count(); let v = vec![0u8; i]; println!("{} {} {} {}", mid::m0::f(i), mid::m1::f(i), mid::m2::f(i), mid::m0::g(&v) | mid::m1::g(&v) | mid::m2::g(&v)); }\n'
def copies(word, units):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / "big.bin").write_bytes(DATA)
        for name, text in (("low", LOW.replace("WORD", word)), ("mid", MID), ("top", TOP)):
            (d / f"{name}.rs").write_text(text)
            subprocess.run([*rustc, "--edition", "2021", "-C", "opt-level=3", "-C", f"codegen-units={units}", *(["--crate-type", "rlib"] if name != "top" else []), f"{name}.rs", "-L", ".", *(["--extern", "low=liblow.rlib"] if name != "low" else []), *(["--extern", "mid=libmid.rlib"] if name == "top" else [])], cwd=d, check=True, capture_output=True)
        said = subprocess.run([str(d / "top")], capture_output=True, text=True, check=True).stdout.split(); assert said[:3] == [str(DATA[1 + k]) for k in range(3)], said
        return (d / "top").read_bytes().count(DATA)
print("берёт файл один пакет (mid), в трёх модулях")
for word in ("const", "static"):
    for units in (16, 1): print(f"{word:6} частей у пакета {units:2}: копий", copies(word, units))
