"""Проверки чистых функций layer.py на заглушках: python3 -B run/test_layer.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from layer import beside, changed, compare, copies, full, layer, lift, lodgers, merge, middle, outcomes, patches, price, said, sources, stable, swap, why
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
clone = '[workspace]\nmembers = ["a"]\n[patch.crates-io]\nsimplecss = { git = "https://github.com/storytold/craft-libs", rev = "1" }\nwinit = { git = "https://github.com/storytold/winit", rev = "old" }\nmine = { path = "crates/mine" }\n[profile.dev]\nopt-level = 1\n'
theirs = '[patch.crates-io]\nwinit = { git = "https://github.com/storytold/winit", rev = "new" }\nsweep = { path = "crates/sweep" }\nmine = { path = "x" }\n'
import tomllib
new, added, gone = patches(clone, theirs, D); it = tomllib.loads(new); p = it["patch"]["crates-io"]
assert (added, gone) == (["sweep"], ["simplecss"]) and p["winit"]["rev"] == "new" and p["mine"] == {"path": "crates/mine"} and p["sweep"] == {"git": "https://github.com/storytold/craft-libs", "rev": D} and it["profile"]["dev"]["opt-level"] == 1
pack = lambda n, v, *deps, src='source = "registry+x"\nchecksum = "c' : f'[[package]]\nname = "{n}"\nversion = "{v}"\n' + (f'{src}{v}"\n' if src else "") + (f'dependencies = [\n "{deps[0]}",\n]\n' if deps else "") + "\n"
mine = "version = 4\n\n" + pack("a", "1.2.0") + pack("b", "0.3.1") + pack("c", "0.3.1", "a 1.2.0") + pack("d", "2.0.0") + pack("e", "1.0.0-rc.1") + pack("fork", "1.0.5") + pack("fork", "2.0.5") + pack("app", "0.1.0", "a 1.2.0", src="")
new, up = lift(mine, pack("a", "1.4.0") + pack("a", "2.0.0") + pack("b", "0.4.0") + pack("c", "0.3.9", "a 1.4.0") + pack("d", "1.9.0") + pack("e", "1.0.0") + pack("fork", "1.0.3", src=""), {"fork"})
assert up == [("a", "1.2.0", "1.4.0"), ("c", "0.3.1", "0.3.9")] and '"a 1.4.0"' in new and "1.2.0" not in new and 'checksum = "c1.4.0"' in new and new.count('name = "fork"') == 1 and 'version = "2.0.5"' in new and new.count("[[package]]") == 7, new
assert lift(mine, "", set()) == (mine, [])
assert said("    Updating git\nerror: patch location does not contain\nhelp: check\n")["иначе"] == ["error: patch location does not contain", "help: check"]
one = lambda n, src, *d: f'[[package]]\nname = "{n}"\nversion = "1.0.0"\n' + (f'source = "git+https://github.com/storytold/{src}"\n' if src else "") + (f"dependencies = [{', '.join(repr(x) for x in d)}]\n" if d else "").replace("'", '"') + "\n"
build = one("app", "", f"color 1.0.0 (git+https://github.com/storytold/craft-libs?rev={A})", "eps") + one("color", f"craft-libs?rev={A}#{A}") + one("color", f"craft-libs?rev={B}#{B}") + one("pdf", f"craft-libs?rev={B}#{B}", f"color 1.0.0 (git+https://github.com/storytold/craft-libs?rev={B})") + one("eps", f"vectorcraft.git?rev={C}#{C}", "pdf")
assert lodgers(build, A) == {f"pdf {B[:12]}": ["eps (storytold/vectorcraft)"]} and lodgers(build.replace(B, A), A) == {}
library = one("pdf", "") + one("pdf", f"craft-libs?rev={B}#{B}") + one("tool", "", "pdf 1.0.0") + one("eps", f"vectorcraft.git?rev={C}#{C}", f"pdf 1.0.0 (git+https://github.com/storytold/craft-libs?rev={B})")
assert lodgers(library, A) == {f"pdf {B[:12]}": ["eps (storytold/vectorcraft)"]}      # tool держит местный pdf, а не старый
import json
msg = lambda level, line, text, primary=True: json.dumps({"reason": "compiler-message", "message": {"level": level, "message": text, "rendered": f"{level}: {text}", "spans": [{"is_primary": primary, "file_name": "a.rs", "line_start": line}]}}, separators=(",", ":"))
assert full("\n".join([msg("error", 3, "x"), msg("error", 3, "x"), msg("warning", 4, "y"), "    Checking a", msg("error", 5, "z", False)])) == {"a.rs:3": "error: x"}
new = "#[cfg(test)]\nuse x;\nfn a() {\n    f(1);\n    g();\n}\n#[cfg(test)]\nmod tests {\n    h(1);\n}\n"
patch = "diff --git a/src/a.rs b/src/a.rs\nindex 1..2 100644\n--- a/src/a.rs\n+++ b/src/a.rs\n@@ -3,4 +3,4 @@\n fn a() {\n-    f();\n+    f(1);\n     g();\n }\n@@ -8,3 +8,3 @@\n mod tests {\n-    h();\n+    h(1);\n }\ndiff --git a/Cargo.toml b/Cargo.toml\n--- a/Cargo.toml\n+++ b/Cargo.toml\n@@ -1 +1 @@\n-x\n+y\n"
got, bad = price(patch, lambda f: new); assert [(v["добавлено"], v["убрано"], v["файлов"]) for v in got.values()] == [(1, 1, 1)] * 3 and bad == [], (got, bad)
for wrong in ("+    todo!()", "+#[ignore]", "-    assert_eq!(a, 1);", "+    unsafe { f() }"): assert price(patch.replace("+    f(1);", "+    f(1);\n" + wrong), lambda f: new)[1], wrong
assert why('<testsuites><testsuite name="s"><testcase name="t"><failure message="boom">at x</failure></testcase><testcase name="u"/></testsuite></testsuites>', {"s t", "s u"}) == {"s t": "boom\nat x"}
root = '# x = { path = "../far/a" }\n[patch.crates-io]\nryu = { path = "vendor/ryu" }\nmine = { path = "crates/mine" }\n[patch."https://github.com/storytold/near"]\nnear-a = { path = "../near/crates/a" }\nnear-b = { path = "../near/crates/b" }\nout = { path = "../other/b" }\n'
theirs = '[patch.crates-io]\nryu = { git = "https://github.com/storytold/forks.git", rev = "new" }\nmine = { git = "https://github.com/other/mine", rev = "new" }\n'
assert beside(root, {"near", "far"}) == ["near"] and beside("", {"near"}) == []              # закомментированная строка и чужая папка не считаются
assert copies(root, theirs) == {"ryu": ("vendor/ryu", "forks")} and copies("", theirs) == {}
base = "a\nb\nc\nd\ne\nf\ng\n"; ours, new = base.replace("b\n", "b\nсвоё\n"), base.replace("f\n", "F\n")
assert merge(base, ours, new) == (new.replace("b\n", "b\nсвоё\n"), 0) and merge(base, base, new) == (new, 0) and merge(base, base.replace("f\n", "мой f\n"), new)[1] == 1
assert changed(base, ours) == (1, 0) and changed(base, new) == (1, 1) and changed(base, base) == (0, 0)
assert middle([(0, 6)], set()) == 3 and middle([(0, 6)], {3}) == 2 and middle([(4, 5), (0, 1)], set()) is None and middle([], set()) is None     # соседние ревизии и пустой список: мерить нечего
assert middle([(0, 2), (3, 9)], set()) == 6 and middle([(0, 2)], {1}) is None and middle([(0, 3), (5, 7)], {1, 2}) == 6                            # широкий промежуток вперёд; где всё не собирается — берётся следующий
print("верно")
