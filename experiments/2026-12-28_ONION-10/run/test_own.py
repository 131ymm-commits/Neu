"""ONION-10: own.py на крайних случаях, без cargo. python3 -B test_own.py"""
import json, subprocess, tempfile, tomllib
from pathlib import Path
import own as O
# запись TOML: что прочли, то и записали
doc = {"package": {"name": "а-б", "authors": ["X \"y\" \\ z"], "n": 3, "yes": True, "x": 1.5}, "dependencies": {"a.b": {"version": "1", "features": ["q", "w"], "default-features": False}}, "target": {'cfg(any(unix, target_os = "wasi"))': {"dependencies": {"c": "2"}}}, "bin": [{"name": "one"}, {"name": "two", "test": False}]}
assert tomllib.loads("".join(f"{json.dumps(k)} = {O.toml(v)}\n" for k, v in doc.items())) == doc
assert O.origin("git+https://h/x.git?rev=a%2Fb#abc") == {"git": "https://h/x.git", "rev": "a/b"} and O.origin("git+https://h/x.git#abc") == {"git": "https://h/x.git"}
assert O.store("git+https://h/x.git?rev=a#b") == O.store("git+https://h/x?rev=a#b") != O.store("git+https://h/x?rev=c#d") and O.store("git+https://h/x.git") == "git+https://h/x" and O.store("git+https://h/x.github?rev=a") == "git+https://h/x.github?rev=a"
assert [O.line(x) for x in ("^0.17.1", "1.2", "=2.0.0", "0.0.3", "1")] == [(0, 17), (1,), (2,), (0, 0), (1,)]
# дерево cargo: рядом предупреждения с чертой, повтор со звёздочкой, пакет-макрос, один и тот же пакет из двух источников
packs = {"r": {"name": "zip", "version": "2.0.0", "source": "registry+https://index", "manifest_path": "/reg/zip/Cargo.toml"}, "g": {"name": "lib", "version": "0.1.0", "source": "git+https://h/x.git?rev=abc#abcdef", "manifest_path": "/git/lib/Cargo.toml"}, "old": {"name": "lib", "version": "0.1.0", "source": "git+https://h/x.git?rev=old#old123", "manifest_path": "/git/old/Cargo.toml"},
         "m": {"name": "mac", "version": "1.0.0", "source": "git+https://h/x.git?rev=abc#abcdef", "manifest_path": "/git/mac/Cargo.toml"}, "k": {"name": "key", "version": "2.0.0", "source": "registry+https://index", "manifest_path": "/reg/key/Cargo.toml"}, "p": {"name": "prog", "version": "0.3.0", "source": None, "manifest_path": "/work/prog/Cargo.toml"}, "z": {"name": "zip", "version": "2.0.0", "source": None, "manifest_path": "/work/own/zip/Cargo.toml"}}
said = "warning: unused manifest key: strange\n --> ../clones/x/Cargo.toml:3:1\n  |\n3 | strange = 1 | 2\n  |\nПАКЕТ zip v2.0.0|deflate,std\nПАКЕТ lib v0.1.0 (https://h/x.git?rev=abc#abcdef)|\nПАКЕТ mac v1.0.0 (proc-macro) (https://h/x.git?rev=abc#abcdef)|x\nПАКЕТ key v2.0.0 (proc-macro)|\nПАКЕТ zip v2.0.0|deflate,std (*)\nПАКЕТ prog v0.3.0 (/work/prog)|default\n"; asked = []
O.T.run = lambda *cmd, **how: (asked.append(cmd), (0, said))[1]
found, signs = O.way(Path("/"), "prog", "id#zip", packs); assert signs == ["deflate", "std"] and found == {"r": "zip v2.0.0", "g": "lib v0.1.0 (https://h/x.git?rev=abc#abcdef)", "m": "mac v1.0.0 (https://h/x.git?rev=abc#abcdef)", "k": "key v2.0.0", "p": "prog v0.3.0 (/work/prog)"}, (found, signs)
said = "ПАКЕТ lib v0.1.0 (https://h/x?rev=abc#abcdef)|\n"; assert O.way(Path("/"), "prog", "x", packs)[0] == {"g": "lib v0.1.0 (https://h/x?rev=abc#abcdef)"}          # то же хранилище, записанное без «.git»
assert O.store("lib v0.1.0 (https://h/x.git)") == "lib v0.1.0 (https://h/x)" and O.store("lib v0.1.0 (https://h/x.git?rev=a#b)") == "lib v0.1.0 (https://h/x?rev=a#b)" and O.store("zip v2.0.0") == "zip v2.0.0"
assert asked[0][:6] == ("cargo", "tree", "-p", "one-prog", "-i", "id#zip")
said = "ПАКЕТ zip v2.0.0 (/work/own/zip)|\n"; assert O.way(Path("/"), "prog", "x", packs)[0] == {"z": "zip v2.0.0 (/work/own/zip)"}
said = "ПАКЕТ lib v9.9.9|\n"
try: O.way(Path("/"), "prog", "x", packs); raise SystemExit("незнакомый пакет пропущен")
except RuntimeError: pass
# обёртка компилятора: замечания глушатся только у копий
with tempfile.TemporaryDirectory() as d:
    w = O.quiet(Path(d)); ask = lambda place: subprocess.run([w, "echo", "x"], env={"CARGO_MANIFEST_DIR": place, "PATH": "/usr/bin:/bin"}, capture_output=True, text=True).stdout.strip()
    assert [ask(p) for p in (f"{d}/own/cc/zip-2.0.0", f"{d}/clones/cc", "/registry/zip-2.0.0", "")] == ["x --cap-lints allow", "x", "x", "x"]
print("своя копия читает дерево верно")
