"""Почему большой вшитый файл лежит в программе несколько раз: две игрушки. python3 -B test_const.py [выпуск компилятора, например 1.101.0]
Файл вшит один раз, в пакете low. Считаем, сколько раз он лежит в готовой программе, когда он объявлен как const и как static.
Первая игрушка: файл нужен трём пакетам, в каждом его берёт одна функция. Вторая: файл нужен одному пакету, а берут его три модуля; части пакета (codegen-units) компилятор собирает порознь."""
import random, subprocess, sys, tempfile
from pathlib import Path
rustc = ["rustc", *([f"+{sys.argv[1]}"] if len(sys.argv) > 1 else [])]; DATA = random.Random(1).randbytes(200_000)
LOW = '#[inline(never)] pub fn here(i: usize) -> u8 { BIG[i] }\n'; BIG = 'pub WORD BIG: &[u8] = include_bytes!("big.bin");\n'
MID = 'extern crate low; #[inline(never)] pub fn there(i: usize) -> u8 { low::BIG[i + 1] }\n'; TOP = 'extern crate low; extern crate mid; fn main() { let i = std::env::args().count(); println!("{} {} {}", low::here(i), mid::there(i), low::BIG[i + 2]); }\n'
MODS = 'extern crate low; ' + " ".join(f'pub mod m{n} {{ #[inline(never)] pub fn take(i: usize) -> u8 {{ low::BIG[i + {n}] }} }}' for n in range(3)) + '\n'; ONE = 'extern crate mid; fn main() { let i = std::env::args().count(); println!("{} {} {}", mid::m0::take(i), mid::m1::take(i), mid::m2::take(i)); }\n'
def copies(word, level, parts, packages):
    """Сколько раз файл лежит в программе. packages — берут три пакета, иначе один пакет в трёх модулях."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "big.bin").write_bytes(DATA)
        for name, text in (("low", BIG.replace("WORD", word) + (LOW if packages else "")), ("mid", MID if packages else MODS), ("top", TOP if packages else ONE)):
            (Path(d) / f"{name}.rs").write_text(text); subprocess.run([*rustc, "-C", f"opt-level={level}", "-C", f"codegen-units={parts}", *(["--crate-type", "rlib"] if name != "top" else []), f"{name}.rs", "-L", "."], cwd=d, check=True, capture_output=True)
        said = subprocess.run([f"{d}/top"], capture_output=True, text=True, check=True).stdout.split(); assert said == [str(DATA[i]) for i in (1, 2, 3)], said
        return (Path(d) / "top").read_bytes().count(DATA)
got = {(w, l, n, "три пакета" if p else "один пакет, три модуля"): copies(w, l, n, p) for w in ("const", "static") for l in ("3", "s") for n in (16, 1) for p in (True, False)}
for k, v in got.items(): print(*k, "→", v)
for (w, l, n, who), v in got.items(): assert v == (1 if w == "static" or (n == 1 and who != "три пакета") else 3), (w, l, n, who, v)
print("const: копия в каждой части каждого пакета, где файл берут; static: одна на всех")
