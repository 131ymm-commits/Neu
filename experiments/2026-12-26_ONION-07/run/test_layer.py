"""Проверки чистых функций layer.py на заглушках: python3 -B run/test_layer.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from layer import compare, layer, outcomes, said, sources, stable, swap
A, B, C, D = "a" * 40, "b" * 40, "c" * 40, "d" * 40
lock = f'source = "git+https://github.com/storytold/craft-libs?rev={A[:9]}#{A}"\nsource = "git+https://github.com/storytold/egui.git#{B}"\nsource = "git+https://github.com/other/egui#{C}"\n'
assert sources(lock) == {"craft-libs": {A}, "egui": {B}}
text = f'x = {{ git = "https://github.com/storytold/craft-libs", rev = "{A[:9]}" }}\n[dependencies.y]\ngit = "https://github.com/storytold/egui"\nrev = "{B}"\nz = {{ git = "https://github.com/other/z", rev = "{C}" }}\n'
new, n = swap(text, {A: D, B: B}); assert n == 1 and D in new and A[:9] not in new and B in new and C in new
assert swap(text, {A: A})[1] == 0                                                   # своя же ревизия: замены нет
two = lock + f'source = "git+https://github.com/storytold/egui?rev=x#{C}"\n'
assert layer(two, f'rev = "{C[:10]}"', D) == {"craft-libs": D, "egui": C} and layer("", "", D) == {"craft-libs": D}
out = said("crates/a/src/x.rs:3:5: error[E0599]: no method named `f`\ncrates/a/src/x.rs:3:5: error[E0599]: no method named `f`\n/root/.cargo/git/checkouts/l/src/y.rs:1:1: error: bad\nerror: could not compile `a` (lib) due to 1 previous error\n")
assert (out["ошибок в клоне"], out["ошибок в библиотеке"], out["пакеты с ошибкой"], out["файлов клона с ошибкой"], out["иначе"]) == (1, 1, ["a"], 1, [])
assert said("error: no matching package named `craft-x` found\n")["иначе"] and said("warning: x\n")["пакеты с ошибкой"] == []
xml = lambda **t: "<testsuites><testsuite name='a::b'>" + "".join(f"<testcase name='{k}'>{'' if v else '<failure/>'}</testcase>" for k, v in t.items()) + "</testsuite></testsuites>"
assert outcomes(xml(p=1, q=0)) == {"a::b p": True, "a::b q": False}
r = lambda **t: outcomes(xml(**t)); got = compare([r(p=1, q=1, s=1, u=0, w=1)] * 2, [r(p=1, q=0, u=1, w=1), r(p=1, q=0, u=1, w=0)])
assert [got[k] for k in ["проверок, проходящих на своей", "из них проходят на общей", "сломались", "исчезли", "то так, то эдак", "починились"]] == [4, 1, 1, 1, 1, 1], got
print("верно")
