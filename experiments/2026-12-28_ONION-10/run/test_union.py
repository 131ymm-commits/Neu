"""Общий список версий: самая новая или как у большинства. python3 -B test_union.py"""
import tomllib, tree as T
REG = "registry+https://github.com/rust-lang/crates.io-index"
pack = lambda n, v, deps=(), src=REG: f'[[package]]\nname = "{n}"\nversion = "{v}"\n' + (f'source = "{src}"\nchecksum = "{n}{v}"\n' if src == REG else f'source = "{src}"\n' if src else "") + (f"dependencies = {list(deps)}\n".replace("'", '"') if deps else "")
lock = lambda *p: "version = 4\n\n" + "\n".join(p)
one = lock(pack("a", "0.1.0", ["x", "y"], None), pack("x", "0.6.8"), pack("y", "1.0.1", ["x"]), pack("z", "2.0.0"))
two = lock(pack("b", "0.1.0", ["x"], None), pack("x", "0.6.8"), pack("y", "1.0.3"), pack("z", "2.0.1"), pack("x2", "0.5.0"))
three = lock(pack("c", "0.1.0", None or ["y"], None), pack("x", "0.6.10"), pack("y", "1.0.3"), pack("z", "2.0.1"), pack("x2", "0.6.0"), pack("pre", "1.0.0-rc.1"), pack("pre", "1.0.0-rc.2"))
have = lambda text: {(p["name"], p["version"]) for p in tomllib.loads(text)["package"]}
new, changed = T.union([one, two, three]); got = have(new); assert {("x", "0.6.10"), ("y", "1.0.3"), ("z", "2.0.1"), ("x2", "0.5.0"), ("x2", "0.6.0")} < got and ("x", "0.6.8") not in got and changed["x 0.6.8 → 0.6.10"] == [0, 1], (got, changed)
# x 0.6.10 стоит в списке третьей, но ею не собирается: остаётся 0.6.8; у y поровну — более новая; z никем не собирается — более новая
built = [{"a 0.1.0", "x 0.6.8", "y 1.0.1"}, {"b 0.1.0", "x 0.6.8"}, {"c 0.1.0", "y 1.0.3"}]
new, changed = T.union([one, two, three], built); got = have(new); assert {("x", "0.6.8"), ("y", "1.0.3"), ("z", "2.0.1")} < got and ("x", "0.6.10") not in got and changed["x 0.6.10 → 0.6.8"] == [2], (got, changed)
assert all(f'"{d}"' in new for d in ("x 0.6.8", "y 1.0.3")) and 'checksum = "x0.6.8"' in new and 'checksum = "x0.6.10"' not in new, new
assert T.strange({"a 0.1.0", "x 0.6.10", "y 1.0.3", "z 2.0.1", "x2 0.5.0"}, built) == {"x 0.6.10"}          # z и x2 никто не собирает: чужой версией это не считается
print("общий список верен")
