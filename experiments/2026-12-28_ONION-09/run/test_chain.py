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
for again in ("1", "2"):                                                    # режим move: ревизия 3 переименовала функцию; без правки ошибки, с правкой всё собирается
    (T / "run/patches").mkdir(exist_ok=True); layers = json.loads((T / "run/layers.json").read_text()); (T / "run/layers.json").write_text(json.dumps({**layers, "свежая": r3}))
    if again == "2": main = APP / "app/src/main.rs"; main.write_text(main.read_text().replace("craft_a::f()", "craft_a::g()")); (T / "run/patches/toy.patch").write_text(subprocess.run(["git", "diff"], cwd=APP, env=env, capture_output=True, text=True).stdout); sh(APP, "git", "checkout", "-q", "--", ".")
    (T / "move").mkdir(exist_ok=True); p = subprocess.run([sys.executable, "-B", str(T / "run/layer.py"), "toy", str(T / f"work-move{again}"), str(T / "move")], env=dict(env, MODE="move", ROUND=again), capture_output=True, text=True); assert p.returncode == 0, p.stderr[-1500:]
    got = json.loads((T / "move" / f"move{again}.json").read_text()); text = (T / "move" / f"errors{again}.txt").read_text()
    if again == "1": assert got["код"]["код"] and got["код"]["ошибок"] == 1 and got["ошибок только в проверках"] == 2 and "cannot find function `f`" in text, got
    else: assert got["код"]["код"] == got["проверки"]["код"] == 0 and got["цена"]["код"] == {"добавлено": 3, "убрано": 3, "файлов": 1} and got["запрещённое"] == [] and text == "", got
    (T / "run/layers.json").write_text(json.dumps(layers))
if "tests" in sys.argv: (T / "run/mutants").mkdir(); main.write_text(main.read_text().replace("craft_a::f()", "craft_a::g()")); sh(APP, "git", "add", "-A"); main.write_text(main.read_text().replace("craft_a::g()", "(craft_a::g() + 1)")); (T / "run/mutants/toy.patch").write_text(subprocess.run(["git", "diff"], cwd=APP, env=env, capture_output=True, text=True).stdout); sh(APP, "git", "reset", "-q", "--hard")
else: (T / "run/patches/toy.patch").unlink()
for mode in (["tests"] if "tests" in sys.argv else ["matrix", *sys.argv[2:]]):   # tests идёт с правкой и неверной правкой на ревизии 3, нужен nextest
    if mode == "tests": (T / "run/layers.json").write_text(json.dumps({**layers, "свежая": r3}))
    (T / mode).mkdir(); p = subprocess.run([sys.executable, "-B", str(T / "run/layer.py"), "toy", str(T / f"work-{mode}"), str(T / mode)], env=dict(env, MODE=mode), capture_output=True, text=True); assert p.returncode == 0, p.stderr[-1500:]
    got = json.loads((T / mode / f"{mode}.json").read_text())
    if mode == "tests": assert (got["сравнение"]["проверок, проходящих на своей"], got["сравнение"]["из них проходят на общей"], got["сравнение"]["сломались"]) == (1, 1, 0) and got["своя"]["не прошли оба раза"] == 1 and got["общая"]["поднялось"] == 1 and got["судья"] == {"пакеты": ["app"], "проверок": 2, "покраснели": 1, "покраснели и во второй раз": ["app::bin/app one"], "замечена": True}, got; continue
    if mode == "who": assert got["код"] == 0 and got["как опубликован"] == got["на свежей, полный слой"] == got["в самой библиотеке"] == {}, got; continue
    a, b, c = (got["ревизии"][r[:12]] for r in (r1, r2, r3))
    assert got["как опубликован"]["код"] == 0 and a["номера"]["код"] == a["полный слой"]["код"] == 0, got
    assert b["номера"]["ошибок в библиотеке"] > 0 and b["номера"]["ошибок в клоне"] == 0 and b["полный слой"]["код"] == 0 and b["полный слой"]["подмен добавлено"] == ["itoa"] and b["полный слой"]["поднялось"] == b["полный слой"]["поднять пакетов"] == 1, b
    assert c["полный слой"]["код"] and c["полный слой"]["ошибок в клоне"] >= 1 and c["полный слой"]["ошибок в библиотеке"] == 0, c
# Второй клон: берёт пакет у соседа (near) и держит свою изменённую копию куска слоя (ryu из forks). Сосед без правки не собирается, с правкой собирается; копия подтягивается слиянием.
NEAR, FORKS, APP2 = T / "git/near", T / "git/forks", T / "git/toy2"
for d in (NEAR, FORKS, APP2): d.mkdir(); sh(d, "git", "init", "-q", "-b", "main"); (d / ".gitignore").write_text("target\n")
crate = lambda n, v, deps="": f'[package]\nname = "{n}"\nversion = "{v}"\nedition = "2021"\n' + (f"[dependencies]\n{deps}" if deps else ""); body = "pub fn one() -> u32 { 1 }\n\n\n\npub fn end() -> u32 { 9 }\n"; g = lambda repo, rev: f'{{ git = "https://github.com/storytold/{repo}", rev = "{rev}" }}'
f1 = commit(FORKS, {"Cargo.toml": '[workspace]\nmembers = ["crates/*"]\nresolver = "2"\n', "crates/ryu/Cargo.toml": crate("ryu", "1.0.90"), "crates/ryu/src/lib.rs": body, "crates/more/Cargo.toml": crate("more", "0.1.0"), "crates/more/src/lib.rs": "pub fn m() -> u32 { 1 }\n"})
f2 = commit(FORKS, {"crates/ryu/src/lib.rs": body.replace("9 }", "9 }\npub fn fresh() -> u32 { 5 }")})
write(LIB, {"Cargo.toml": (LIB / "Cargo.toml").read_text() + f"ryu = {g('forks', f2)}\n", "crates/a/Cargo.toml": toml + 'ryu = "1"\n', "crates/a/src/lib.rs": (LIB / "crates/a/src/lib.rs").read_text() + "pub fn h() -> u32 { ryu::fresh() }\n"}); sh(LIB, "cargo", "generate-lockfile"); r4 = commit(LIB, {})
near = commit(NEAR, {"Cargo.toml": f'[workspace]\nmembers = ["a"]\nresolver = "2"\n[workspace.dependencies]\ncraft-a = {g("craft-libs", r1)}\n', "a/Cargo.toml": crate("near-a", "0.1.0", "craft-a = { workspace = true }\n"), "a/src/lib.rs": "pub fn n() -> u32 { craft_a::f() }\n", "Cargo.lock": (APP / "Cargo.lock").read_text().replace('name = "app"', 'name = "near-a"')})
write(APP2, {"Cargo.toml": f'[workspace]\nmembers = ["app"]\nresolver = "2"\n[workspace.dependencies]\ncraft-a = {g("craft-libs", r1)}\nnear-a = {g("near", near)}\nmore = {g("forks", f1)}\n[patch.crates-io]\nryu = {{ path = "vendor/ryu" }}\n',
             "app/Cargo.toml": crate("app", "0.1.0", 'craft-a = { workspace = true }\nnear-a = { workspace = true }\nmore = { workspace = true }\nryu = "1"\n'), "vendor/ryu/Cargo.toml": crate("ryu", "1.0.90"), "vendor/ryu/src/lib.rs": body.replace("1 }", "1 }\npub fn own() -> u32 { 3 }"),
             "app/src/main.rs": "fn main() { println!(\"{}\", near_a::n() + ryu::own() + more::m()); }\n#[test]\nfn two() { assert_eq!((near_a::n(), ryu::own(), ryu::end(), more::m()), (1, 3, 9, 1)); }\n"}); sh(APP2, "cargo", "generate-lockfile"); snap2 = commit(APP2, {})
patch = lambda d, f, a, b: ((d / f).write_text((d / f).read_text().replace(a, b)), subprocess.run(["git", "diff"], cwd=d, env=env, capture_output=True, text=True).stdout, sh(d, "git", "checkout", "-q", "--", "."))[1]
(T / "run/layers.json").write_text(json.dumps({"свежая": r4, "клоны": {"toy2": {"снимок": snap2, "ревизии": [r1[:12]]}, "near": {"снимок": near, "ревизии": [r1[:12]]}}})); (T / "run/patches/toy2.patch").write_text(patch(APP2, "Cargo.toml", "[patch.crates-io]", '[patch."https://github.com/storytold/near"]\nnear-a = { path = "../near/a" }\n[patch.crates-io]')); (T / "next").mkdir()
if "tests" in sys.argv:
    (T / "run/mutants/toy2.patch").write_text(patch(APP2, "vendor/ryu/src/lib.rs", "3 }", "4 }"))      # неверная правка в копии куска, которая в состав клона не входит
    (T / "run/undo").mkdir(); (T / "run/undo/plus.patch").write_text(patch(LIB, "crates/a/src/lib.rs", "Left(itoa::extra())", "Left(itoa::extra() + 1)")); (T / "run/causes.json").write_text(json.dumps({"проверки": {"toy2": {"two": ["вид", "plus"]}}}))   # перемена в библиотеке, которую клон обязан заметить
for again in ("1", "2", "fixed", *(["tests", "judge", "judgefixed", "cause"] if "tests" in sys.argv else [])):
    if again == "fixed": (T / "run/fixed").mkdir(); (T / "run/fixed/toy2.patch").write_text(patch(APP2, "Cargo.toml", "[patch.crates-io]", '# после проверяющего\n[patch."https://github.com/storytold/near"]\nnear-a = { path = "../near/a" }\n[patch.crates-io]'))      # правка из fixed/ на строку длиннее: видно, что взята она
    if again == "2": (T / "run/patches/near.patch").write_text(patch(NEAR, "a/src/lib.rs", "craft_a::f()", "craft_a::g()"))
    if again == "judgefixed": (T / "run/fixed/mutants").mkdir(); (T / "run/fixed/mutants/toy2.patch").write_text(patch(APP2, "app/src/main.rs", "9, 1)", "9, 2)"))      # неверная правка поверх исправленной — в другом пакете: видно, что взята она
    mode, turn = ("judge", "fixed") if again == "judgefixed" else (again if again in ("tests", "judge", "cause") else "move", again); p = subprocess.run([sys.executable, "-B", str(T / "run/layer.py"), "toy2", str(T / f"work-next{again}"), str(T / "next")], env=dict(env, MODE=mode, ROUND=turn, **({"CARGO_HOME": str(T / "cargo-new")} if mode == "cause" else {})), capture_output=True, text=True); assert p.returncode == 0, p.stderr[-1500:]
    got = json.loads((T / "next" / f"{mode}{turn}.json").read_text()); seen = {"пакеты": ["ryu"], "проверок": 1, "покраснели": 1, "покраснели и во второй раз": ["app::bin/app two"], "замечена": True}
    if mode == "judge": assert got["судья"] == dict(seen, пакеты=["app" if again == "judgefixed" else "ryu"]), got; continue
    if mode == "cause": assert got["причины"] == {"как есть": {"app::bin/app two": True}, "plus": {"app::bin/app two": False}}, got; continue
    it = got["общая" if mode == "tests" else "код"]; mine = it["свои копии кусков слоя"]["ryu"]
    assert (mine["столкновений"], mine["перемены клона"], mine["подтянуто"], mine["файлов"], mine["список зависимостей куска"]) == (0, [1, 0], [1, 0], 1, [0, 0]) and got["соседи"]["near"] == {"снимок": near[:12], "с правкой": again != "1", "заменено номеров": 1}, got
    if again == "1": assert it["код"] and it["ошибок"] == it["в библиотеке"] == 1 and "cannot find function `f`" in (T / "next/errors1.txt").read_text(), got
    elif mode == "move": assert it["код"] == got["проверки"]["код"] == 0 and it["ревизий craft-libs в сборке"] == 1 and got["цена"]["зависимости"]["добавлено"] == (3 if again == "fixed" else 2), got
    else: assert (got["сравнение"]["проверок, проходящих на своей"], got["сравнение"]["из них проходят на общей"]) == (1, 1) and got["судья"] == seen, got
# Поиск виновной перемены: шесть перемен после своей ревизии, третья не собирается, пятая ломает проверку. И та же проверка на переводе самого издателя.
if "tests" in sys.argv:
    sh(LIB, "git", "checkout", "-q", "-b", "line", r1); src = "pub fn f() -> u32 { 1 }\n"; line = [commit(LIB, {"crates/a/src/lib.rs": text}) for text in (src + "// 1\n", src + "// 2\n", src.replace("f()", "g()"), src + "// 4\n", src.replace("1 }", "3 }"), src.replace("1 }", "3 }") + "// 6\n")]
    tip = commit(APP, {"app/src/main.rs": (APP / "app/src/main.rs").read_text().replace("craft_a::f(), 1", "craft_a::f() + 0, 1")}); (T / "run/patches/toy.patch").unlink(); (T / "run/layers.json").write_text(json.dumps({"свежая": line[-1], "клоны": {"toy": {"снимок": snap, "ревизии": [r1[:12]]}}}))
    (T / "run/causes.json").write_text(json.dumps({"проверки": {"toy": {"one": ["вид", None]}}, "конец у издателя": {"toy": tip}, "искать": {"toy": {"пакеты": ["app"], "группы": [["one", "bad"]]}}}))
    for mode in ("when", "theirs"):
        p = subprocess.run([sys.executable, "-B", str(T / "run/layer.py"), "toy", str(T / f"work-{mode}"), str(T / "next")], env=dict(env, MODE=mode), capture_output=True, text=True); assert p.returncode == 0, p.stderr[-1500:]
        got = json.loads((T / "next" / f"{mode}.json").read_text())
        if mode == "theirs": assert got["у издателя"] == {"конец": tip[:12], "ревизии библиотеки": [r1[:12]], "проверки": {"app::bin/app one": True}}, got; continue
        it = got["промежутки"]; assert list(it) == ["one"] and it["one"]["прошла"] == line[3][:12] and it["one"]["сломалась"] == line[4][:12] and it["one"]["перемен между ними"] == 1 and got["не повторилось на краях"] == ["bad"], got
        assert [s["место"] for s in got["шаги"]] == [6, 0, 3, 2, 4, 5] and "не собралось" in got["шаги"][2], got["шаги"]
print("цепочка верна:", " ".join(["move", *(sys.argv[2:] or ["matrix"]), "сосед и своя копия"]))
