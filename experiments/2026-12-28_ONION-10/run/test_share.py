"""Делит ли компилятор отпечатки между пакетами: игрушка из трёх пакетов. python3 -B test_share.py [выпуск компилятора, например 1.101.0]
Функция big одна, тип один (u32), зовут её три пакета. Считаем, сколько её копий осталось в готовом файле."""
import os, subprocess, sys, tempfile
from pathlib import Path
LOW = '''pub fn big<T: std::fmt::Debug + Clone + PartialOrd>(v: &[T]) -> String {
    let mut s = String::new(); let mut w: Vec<T> = v.to_vec(); let n = w.len();
    for i in 0..n { for j in 0..n { if w[i] < w[j] { w.swap(i, j); } } }
    for x in &w { let y = x.clone(); s.push_str(&format!("{:?};", y)); if s.len() > 1000 { s.clear(); s.push_str(&format!("{:#?}", w.first())); } if s.contains("7;7") { s = s.replace("7", "8"); } }
    s
}
pub fn here() -> String { big(&[1u32, 2, 3]) }
'''
MID = 'extern crate low; pub fn there(v: &[u32]) -> String { let a = low::big(v); a + &low::big(&v[1..]) }\n'
TOP = 'extern crate low; extern crate mid; fn main() { let v = [4u32, 5]; println!("{} {} {} {}", low::here(), mid::there(&v), low::big(&v), low::big(&v[..1])); }\n'
rustc = ["rustc", *([f"+{sys.argv[1]}"] if len(sys.argv) > 1 else [])]
def copies(*keys, special=False):
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "RUSTC_BOOTSTRAP": "1"} if special else {k: v for k, v in os.environ.items() if k != "RUSTC_BOOTSTRAP"}
        for name, text in (("low", LOW), ("mid", MID), ("top", TOP)):
            (Path(d) / f"{name}.rs").write_text(text); subprocess.run([*rustc, *keys, *(["--crate-type", "rlib"] if name != "top" else []), f"{name}.rs", "-L", "."], cwd=d, env=env, check=True, capture_output=True)
        said = subprocess.run([f"{d}/top"], capture_output=True, text=True, check=True).stdout.strip(); assert said == "1;2;3; 4;5;5; 4;5; 4;", said
        return sum(" T " in l or " t " in l for l in subprocess.run(["nm", "-C", f"{d}/top"], capture_output=True, text=True, check=True).stdout.splitlines() if "low::big" in l)
got = {level: copies("-C", f"opt-level={level}") for level in ("3", "2", "1", "s", "z")}; asked = copies("-C", "opt-level=3", "-Z", "share-generics=y", special=True)
refused = subprocess.run([*rustc, "-Z", "share-generics=y", "-"], input="fn main() {}", text=True, capture_output=True, env={k: v for k, v in os.environ.items() if k != "RUSTC_BOOTSTRAP"})
print(got, "с опытным ключом при 3:", asked); assert got["3"] > 1 and got["2"] > 1, "обычная оптимизация копий не плодит"; assert got["1"] == got["s"] == got["z"] == 1 == asked; assert refused.returncode and "only accepted on the nightly" in refused.stderr
print("при обычной оптимизации у каждого пакета своя копия; при сборке на малый размер и с опытным ключом — одна на всех")
