"""Сухой прогон всей цепочки на игрушке: библиотека из трёх ревизий и один клон. python3 -B run/test_chain.py ПУСТАЯ_ПАПКА [who] [tests]
Ревизия 1 — своя. Ревизия 2 держится на подмене (itoa) и на более новой версии чужого пакета (either). Ревизия 3 переименовала функцию, которую зовёт клон."""
import json, os, shutil, subprocess, sys
from pathlib import Path
T, HERE = Path(sys.argv[1]).resolve(), Path(__file__).resolve().parent; LIB, APP = T / "git/craft-libs", T / "git/toy"
env = dict(os.environ, GIT_CONFIG_COUNT="5", GIT_CONFIG_KEY_0=f"url.file://{T}/git/.insteadOf", GIT_CONFIG_VALUE_0="https://github.com/storytold/", GIT_CONFIG_KEY_1="uploadpack.allowFilter", GIT_CONFIG_VALUE_1="true",
           GIT_CONFIG_KEY_2="uploadpack.allowAnySHA1InWant", GIT_CONFIG_VALUE_2="true", GIT_CONFIG_KEY_3="user.name", GIT_CONFIG_VALUE_3="t", GIT_CONFIG_KEY_4="user.email", GIT_CONFIG_VALUE_4="t@t", CARGO_NET_GIT_FETCH_WITH_CLI="true", CARGO_HOME=str(T / "cargo"))
def sh(d, *a): return subprocess.run(a, cwd=d, env=env, check=True, capture_output=True, text=True).stdout.strip()
def write(root, files):
    for name, text in files.items(): (root / name).parent.mkdir(parents=True, exist_ok=True); (root / name).write_text(text)
def commit(root, files): write(root, files); sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "x"); return sh(root, "git", "rev-parse", "HEAD")
for d in (LIB, APP): d.mkdir(parents=True); sh(d, "git", "init", "-q", "-b", "main"); (d / ".gitignore").write_text("target\n")
root = '[workspace]\nmembers = ["crates/a"]\nresolver = "2"\n'; toml = '[package]\nname = "craft-a"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\nitoa = "1"\neither = "1"\n'
write(LIB, {"Cargo.toml": root, "crates/a/Cargo.toml": toml, "crates/a/src/lib.rs": "pub fn f() -> u32 { 1 }\n"}); sh(LIB, "cargo", "generate-lockfile"); sh(LIB, "cargo", "update", "either", "--precise", "1.8.1"); sh(LIB, "cargo", "update", "itoa", "--precise", "1.0.5"); r1 = commit(LIB, {})
fork = {"Cargo.toml": root.replace("crates/a", "crates/a").replace("[workspace]", '[workspace]\nexclude = ["vendor"]') + '[patch.crates-io]\nitoa = { path = "vendor/itoa" }\n', "vendor/itoa/Cargo.toml": '[package]\nname = "itoa"\nversion = "1.0.3"\nedition = "2021"\n', "vendor/itoa/src/lib.rs": "pub fn extra() -> u32 { 1 }\n"}
write(LIB, {**fork, "crates/a/src/lib.rs": "pub fn f() -> u32 { let x: either::Either<u32, u32> = either::Either::Left(itoa::extra()); x.map_either(|a| a, |b| b).into_inner() }\n"}); (LIB / "Cargo.lock").unlink(); sh(LIB, "cargo", "generate-lockfile"); r2 = commit(LIB, {})
r3 = commit(LIB, {"crates/a/src/lib.rs": (LIB / "crates/a/src/lib.rs").read_text().replace("fn f()", "fn g()")})
write(APP, {"Cargo.toml": '[workspace]\nmembers = ["app"]\nresolver = "2"\n[workspace.dependencies]\ncraft-a = { git = "https://github.com/storytold/craft-libs", rev = "%s" }\n' % r1, "app/Cargo.toml": '[package]\nname = "app"\nversion = "0.1.0"\nedition = "2021"\n[dependencies]\ncraft-a = { workspace = true }\n',
            "app/src/main.rs": 'fn main() { println!("{}", craft_a::f()); }\n#[test]\nfn one() { assert_eq!(craft_a::f(), 1); }\n#[test]\nfn bad() { assert_eq!(craft_a::f(), 2); }\n'})
sh(APP, "cargo", "generate-lockfile"); sh(APP, "cargo", "update", "either", "--precise", "1.8.1"); sh(APP, "cargo", "update", "itoa", "--precise", "1.0.5"); snap = commit(APP, {})
(T / "run").mkdir(); shutil.copy(HERE / "layer.py", T / "run"); shutil.copy(HERE / "nextest.toml", T / "run"); (T / "run/layers.json").write_text(json.dumps({"свежая": r2, "клоны": {"toy": {"снимок": snap, "ревизии": [r1[:12]]}, "other": {"снимок": "", "ревизии": [r3[:12]]}}}))
for mode in ["matrix", *sys.argv[2:]]:
    (T / mode).mkdir(); p = subprocess.run([sys.executable, "-B", str(T / "run/layer.py"), "toy", str(T / f"work-{mode}"), str(T / mode)], env=dict(env, MODE=mode), capture_output=True, text=True); assert p.returncode == 0, p.stderr[-1500:]
    got = json.loads((T / mode / f"{mode}.json").read_text())
    if mode == "tests": assert (got["сравнение"]["проверок, проходящих на своей"], got["сравнение"]["из них проходят на общей"], got["сравнение"]["сломались"]) == (1, 1, 0) and got["своя"]["не прошли оба раза"] == 1 and got["общая, полный слой"]["поднялось"] == 1, got; continue
    if mode == "who": assert got["код"] == 0 and got["как опубликован"] == got["на свежей, полный слой"] == got["в самой библиотеке"] == {}, got; continue
    a, b, c = (got["ревизии"][r[:12]] for r in (r1, r2, r3))
    assert got["как опубликован"]["код"] == 0 and a["номера"]["код"] == a["полный слой"]["код"] == 0, got
    assert b["номера"]["ошибок в библиотеке"] > 0 and b["номера"]["ошибок в клоне"] == 0 and b["полный слой"]["код"] == 0 and b["полный слой"]["подмен добавлено"] == ["itoa"] and b["полный слой"]["поднялось"] == b["полный слой"]["поднять пакетов"] == 1, b
    assert c["полный слой"]["код"] and c["полный слой"]["ошибок в клоне"] >= 1 and c["полный слой"]["ошибок в библиотеке"] == 0, c
print("цепочка верна:", " ".join(["matrix", *sys.argv[2:]]))
