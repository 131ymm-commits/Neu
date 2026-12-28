"""Вся цепочка ONION-10 на игрушке: библиотека издателя и три программы. python3 -B test_chain.py ПУСТАЯ_ПАПКА
Беды — те, что ждут у настоящих: aa (тонкий вход и свой пакет) держит JSON с ключами по алфавиту; bb (всё в главном файле) берёт пакет у соседа, запускает собственную копию
и меняет имя своей копии; cc (отвечает кодом выхода) включает у общего пакета признак, от которого ключи JSON идут в порядке записи, и хочет более новую версию either."""
import json, os, shutil, subprocess, sys, tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tree as T
P, HERE = Path(sys.argv[1]).resolve(), Path(__file__).resolve().parent; G = P / "git"; assert not P.exists() or not any(P.iterdir())
env = dict(os.environ, GIT_CONFIG_COUNT="5", GIT_CONFIG_KEY_0=f"url.file://{G}/.insteadOf", GIT_CONFIG_VALUE_0="https://github.com/storytold/", GIT_CONFIG_KEY_1="uploadpack.allowFilter", GIT_CONFIG_VALUE_1="true", GIT_CONFIG_KEY_2="uploadpack.allowAnySHA1InWant",
           GIT_CONFIG_VALUE_2="true", GIT_CONFIG_KEY_3="user.name", GIT_CONFIG_VALUE_3="t", GIT_CONFIG_KEY_4="user.email", GIT_CONFIG_VALUE_4="t@t", CARGO_NET_GIT_FETCH_WITH_CLI="true", CARGO_HOME=str(P / "cargo"), PAST=str(P / "past"), PYTHONDONTWRITEBYTECODE="1")
REAL = shutil.which("cargo-nextest") is not None                             # в сессии nextest нет: вместо архива проверок пустой файл; на раннере всё настоящее
if not REAL: (P / "bin").mkdir(parents=True); (P / "bin/cargo-nextest").write_text('#!/bin/bash\nwhile [ $# -gt 0 ]; do if [ "$1" = --archive-file ]; then : > "$2"; fi; shift; done\n'); (P / "bin/cargo-nextest").chmod(0o755); env["PATH"] = f"{P}/bin:{env['PATH']}"
def sh(d, *a): return subprocess.run(a, cwd=d, env=env, check=True, capture_output=True, text=True).stdout.strip()
def write(root, files):
    for name, text in files.items(): (root / name).parent.mkdir(parents=True, exist_ok=True); (root / name).write_text(text)
def commit(root, files): write(root, files); sh(root, "git", "add", "-A"); sh(root, "git", "commit", "-qm", "x"); return sh(root, "git", "rev-parse", "HEAD")
def repo(name): d = G / name; d.mkdir(parents=True); sh(d, "git", "init", "-q", "-b", "main"); (d / ".gitignore").write_text("target\n"); return d
crate = lambda n, deps="", v="0.1.0": f'[package]\nname = "{n}"\nversion = "{v}"\nedition = "2021"\n' + (f"[dependencies]\n{deps}" if deps else "")
SITE = "https://github.com/storytold/"; LIBRARY = '''#![deny(unused_imports)]          // придирка с лишней строкой: у библиотеки из хранилища cargo её прощает, у копии в папке — нет
use std::collections::HashMap;
use serde_json::{json, Value};
use std::io::{BufRead, Write};
pub type Tool = (&'static str, fn(&Value) -> Result<Value, String>);
pub fn own_name() -> String { std::env::current_exe().ok().and_then(|p| p.file_name().map(|n| n.to_string_lossy().into_owned())).unwrap_or_default() }
pub fn number(x: u64) -> String { itoa::Buffer::new().format(x + itoa::EXTRA).to_string() }
#[inline(never)]
pub fn largest(v: &[u64]) -> u64 {
    let best = craft_b::top(v);
    best + quiet(best)
}
#[inline(never)]
pub fn quiet(x: u64) -> u64 {
    let least = 1;
    if x == 77 { least + x } else { least }
}
pub fn serve(name: &str, tools: &[Tool]) {
    let mut out = std::io::stdout();
    for line in std::io::stdin().lock().lines().map_while(Result::ok) {
        let Ok(m) = serde_json::from_str::<Value>(&line) else { continue }; let Some(id) = m.get("id") else { continue };
        let r = match m["method"].as_str().unwrap_or("") {
            "initialize" => json!({"protocolVersion": "2025-06-18", "serverInfo": {"name": name}, "capabilities": {}}),
            "tools/list" => json!({"tools": tools.iter().map(|t| json!({"name": t.0, "inputSchema": {"type": "object"}})).collect::<Vec<_>>()}),
            _ => match tools.iter().find(|t| Some(t.0) == m["params"]["name"].as_str()).map(|t| (t.1)(&m["params"]["arguments"])) { Some(Ok(v)) => json!({"content": [{"type": "text", "text": v.to_string()}]}), Some(Err(e)) => json!({"isError": true, "content": [{"type": "text", "text": e}]}), None => json!({"isError": true}) },
        };
        let _ = writeln!(out, "{}", json!({"jsonrpc": "2.0", "id": id, "result": r})); let _ = out.flush();
    }
}
'''
lib = repo("craft-libs"); g = lambda name, rev: f'{{ git = "{SITE}{name}", rev = "{rev}" }}'
pair = repo("pair"); (G / "pair.git").symlink_to(pair); two = commit(pair, {"Cargo.toml": '[workspace]\nmembers = ["x", "y"]\nresolver = "2"\n', **{f"{k}/Cargo.toml": crate(f"pair-{k}") for k in "xy"}, **{f"{k}/src/lib.rs": "pub fn n() -> u64 { 4 }\n" for k in "xy"}})      # библиотека зовёт это хранилище «pair.git», а cc — «pair»: для cargo это одно и то же
write(lib, {"Cargo.toml": '[workspace]\nmembers = ["crates/*"]\nexclude = ["vendor"]\nresolver = "2"\n[workspace.package]\nversion = "0.1.0"\n[workspace.dependencies]\npair-x = ' + g("pair.git", two) + '\n[patch.crates-io]\nitoa = { path = "vendor/itoa" }\n', "crates/d/Cargo.toml": '[package]\nname = "craft-d"\nversion.workspace = true\nedition = "2021"\n[dependencies]\npair-x = { workspace = true }\n', "crates/d/src/lib.rs": "pub const NINE: u64 = 9;\n", "crates/a/Cargo.toml": crate("craft-a", 'itoa = "1"\nserde_json = "1"\ncraft-b = { path = "../b" }\npair-x = { workspace = true }\n'), "crates/a/src/lib.rs": LIBRARY, "crates/b/Cargo.toml": crate("craft-b"),
            "crates/b/src/lib.rs": "#[inline(never)]\npub fn top(v: &[u64]) -> u64 {\n    let best = v.iter().copied().max().unwrap_or_default();\n    (best + 5) - 5\n}\n",
            "vendor/itoa/Cargo.toml": crate("itoa", v="1.0.3"), "vendor/itoa/src/lib.rs": "pub const EXTRA: u64 = 0;\npub struct Buffer(String);\nimpl Buffer { pub fn new() -> Self { Buffer(String::new()) } pub fn format<T: ToString>(&mut self, x: T) -> &str { self.0 = x.to_string(); &self.0 } }\n"})
sh(lib, "cargo", "generate-lockfile"); r1 = commit(lib, {}); r2 = commit(lib, {"crates/a/src/lib.rs": LIBRARY + "pub fn fresh() -> u64 { 7 }\n"})
def clone(name, near, deps, files, core="pub fn one() -> u64 { 1 }\n", inner=""):
    d = repo(name); app = f"apps/{name}-cli"; patch = "".join(f'[patch."{SITE}{n}"]\n{n}-core = {{ path = "../{n}/crates/core" }}\n' for n in near)
    write(d, {"Cargo.toml": f'[workspace]\nmembers = ["apps/*", "crates/*"]\nresolver = "3"\n[workspace.dependencies]\ncraft-a = {g("craft-libs", r1)}\n{name}-core = {{ path = "crates/core" }}\n[profile.release]\nlto = "thin"\ncodegen-units = 1\npanic = "abort"\n[patch.crates-io]\nitoa = {g("craft-libs", r1)}\n{patch}',
              "crates/core/Cargo.toml": crate(f"{name}-core", inner), "crates/core/src/lib.rs": core, f"{app}/Cargo.toml": crate(f"{name}-cli", f"craft-a = {{ workspace = true }}\n{name}-core = {{ workspace = true }}\n{deps}", "0.3.1"), **{f"{app}/{k}": v for k, v in files.items()}}); return d
VERSION = 'if a.first().map(String::as_str) == Some("--version") { println!("{} {}", env!("CARGO_PKG_NAME"), env!("CARGO_PKG_VERSION")); '
TEST = '''use std::process::Command;
#[test]
fn version() { let o = Command::new(env!("CARGO_BIN_EXE_NAME-cli")).arg("--version").output().unwrap(); assert_eq!(String::from_utf8_lossy(&o.stdout).trim(), "NAME-cli 0.3.1"); }
#[test]
fn inside() { assert_eq!(1 + 1, 2); }
'''
aa = clone("aa", [], f'serde_json = "1"\ncraft-d = {g("craft-libs", r1)}\n', {"src/main.rs": "//! Тонкий вход.\nfn main() { std::process::exit(aa_cli::run(std::env::args().skip(1).collect())) }\n", "tests/cli.rs": TEST.replace("NAME", "aa") + '#[test]\nfn order() { let d = std::env::temp_dir().join(format!("aa{}", std::process::id())); assert!(Command::new(env!("CARGO_BIN_EXE_aa-cli")).arg("write").arg(&d).status().unwrap().success()); assert_eq!(std::fs::read_to_string(&d).unwrap(), "{\\"a\\":2,\\"b\\":1}"); }\n',
    "src/lib.rs": 'use serde_json::{json, Value};\nfn both(_: &Value) -> Result<Value, String> { Ok(json!({"b": aa_core::one(), "a": 2})) }\nfn who(_: &Value) -> Result<Value, String> { Ok(json!(craft_a::own_name())) }\nfn now(_: &Value) -> Result<Value, String> { Ok(json!(std::process::id())) }\nfn clock(_: &Value) -> Result<Value, String> { let m = std::time::Instant::now(); std::thread::sleep(std::time::Duration::from_millis(50)); let t = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap(); Ok(json!([t.as_nanos().to_string(), m.elapsed().as_millis() >= 50])) }\nstatic MARK: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);\nfn mark(v: &Value) -> Result<Value, String> { if v["set"] == json!(true) { MARK.store(true, std::sync::atomic::Ordering::SeqCst); } Ok(json!(MARK.load(std::sync::atomic::Ordering::SeqCst))) }\nfn hang(_: &Value) -> Result<Value, String> { std::thread::sleep(std::time::Duration::from_secs(1000)); Ok(json!(1)) }\nfn list(_: &Value) -> Result<Value, String> { Ok(json!([{"id": "x.one", "label": "One"}, {"id": "x.two", "label": "Two"}])) }\nfn go(v: &Value) -> Result<Value, String> { v["id"].as_str().map(|s| json!({"ran": s})).ok_or("no id".into()) }\nfn top(v: &Value) -> Result<Value, String> { let v: Vec<u64> = v["of"].as_array().map(|a| a.iter().filter_map(Value::as_u64).collect()).unwrap_or_else(|| vec![3, 9, 4]); Ok(json!(craft_a::number(craft_a::largest(&v)))) }\n'
    + 'pub fn run(a: Vec<String>) -> i32 {\n    ' + VERSION + 'return 0; }\n    match a.first().map(String::as_str) {\n        Some("mcp") if a.len() == 5 && a[1] == "--read-root" => { craft_a::serve("aa", &[("both", both), ("who", who), ("top", top), ("now", now), ("hang", hang), ("command_list", list), ("command_run", go), ("clock", clock), ("mark", mark)]); 0 }\n        Some("write") => { std::fs::write(&a[1], both(&Value::Null).unwrap().to_string()).unwrap(); 0 }\n        _ => { println!("Commands:\\n  write  write a file\\n  mcp    talk"); 0 }\n    }\n}\n'})
def seal(d): sh(d, "cargo", "generate-lockfile"); return commit(d, {})
sa = seal(aa); bb = clone("bb", ["aa"], f'serde_json = "1"\naa-core = {g("aa", sa)}\n', {"tests/cli.rs": TEST.replace("NAME", "bb"), "src/extra.rs": 'pub fn twice(x: u64) -> u64 { x * 2 }\n',
    "src/main.rs": 'mod extra;\nuse serde_json::{json, Value};\nfn child(_: &Value) -> Result<Value, String> {\n    let exe = std::env::current_exe().map_err(|e| e.to_string())?; let mut c = std::process::Command::new(&exe); std::os::unix::process::CommandExt::arg0(&mut c, "worker-of-bb");\n    let o = c.arg("worker").output().map_err(|e| e.to_string())?; Ok(json!({"child": String::from_utf8_lossy(&o.stdout).trim(), "n": crate::extra::twice(aa_core::one())}))\n}\nfn top(_: &Value) -> Result<Value, String> { Ok(json!(craft_a::largest(&[5, 2]))) }\nfn main() -> Result<(), String> {\n    let a: Vec<String> = std::env::args().skip(1).collect();\n    '
    + VERSION + 'return Ok(()); }\n    match a.first().map(String::as_str) {\n        Some("mcp") => craft_a::serve("bb", &[("child", child), ("top", top)]),\n        Some("worker") => println!("{} {}", craft_a::own_name(), std::env::args().next().unwrap_or_default()),\n        Some("fail") => return Err("bad".into()),\n        _ => println!("usage: bb-cli mcp | worker | fail"),\n    }\n    Ok(())\n}\n'})
sh(aa, "git", "clone", "-q", str(aa), str(G / "spare")); sb = seal(bb)
cc = clone("cc", [], 'serde_json = { version = "1", features = ["preserve_order"] }\neither = "1"\n', {"tests/cli.rs": TEST.replace("NAME", "cc"), "src/main.rs": 'use serde_json::{json, Value};\nfn both(_: &Value) -> Result<Value, String> { Ok(json!({"b": cc_core::one(), "a": either::Either::<u64, u64>::Left(2).left()})) }\nfn top(_: &Value) -> Result<Value, String> { Ok(json!(craft_a::largest(&[1, 8, 6]))) }\nfn main() -> std::process::ExitCode {\n    let a: Vec<String> = std::env::args().skip(1).collect();\n    '
    + VERSION + 'return 0.into(); }\n    match a.first().map(String::as_str) { Some("mcp") => craft_a::serve("cc", &[("both", both), ("top", top)]), Some("code") => return 3.into(), _ => println!("usage: cc-cli mcp | code") }\n    0.into()\n}\n'}, inner=f'pair-y = {g("pair", two)}\n')
sc = seal(cc); (P / "past/patches").mkdir(parents=True); fix = "--- a/crates/core/src/lib.rs\n+++ b/crates/core/src/lib.rs\n@@ -1 +1,2 @@\n pub fn one() -> u64 { 1 }\n+pub fn patched() -> u64 { 1 }\n"; (P / "past/patches/cc.patch").write_text(fix)
(P / "past/layers.json").write_text(json.dumps({"свежая": r2, "клоны": {n: {"снимок": s, "ревизии": [r1[:12]]} for n, s in (("aa", sa), ("bb", sb), ("cc", sc))}}))
def step(folder, script, *args, cache=None):
    d = P / folder; e = dict(env, WORK=str(d / "work"), OUT=str(d / "out"), CACHE=str(cache or d / "cache"), ALSO=str(cache or d / "cache")); p = subprocess.run([sys.executable, "-B", str(HERE / script), *args], env=e, capture_output=True, text=True)
    assert p.returncode == 0, (folder, script, p.stdout[-1500:], p.stderr[-3000:], *[f.read_text()[:3000] for f in (d / "out").glob("errors*")]); return d / "out"
with ThreadPoolExecutor(3) as pool: list(pool.map(lambda n: (step(n, "build.py", "one", n), step(n, "look.py", n)), ("aa", "bb", "cc")))
for n in ("aa", "bb", "cc"):
    out = P / n / "out"; got = json.loads((out / "one.json").read_text()); assert got["сборка"]["код"] == 0 and got["проверки"]["код"] == 0 and got["размер"]["без неё"] < got["размер"]["с таблицей имён"], got
    look = json.loads((out / "look.json").read_text()); assert look["--version"] == [0, f"{n}-cli 0.3.1"] and look["разговор"]["ответила"] and look["инструментов"] == {"aa": 9}.get(n, 2) and look["разговор"]["слова"][1] == {"aa": "--read-root"}.get(n, "--headless"), look
assert "[profile" not in (P / "aa/work/clones/aa/Cargo.toml").read_text() and "patched" in (P / "cc/work/clones/cc/crates/core/src/lib.rs").read_text() and json.loads((P / "aa/out/look.json").read_text())["подкоманды"] == ["mcp", "write"]
assert "preserve_order" not in json.loads((P / "aa/out/pieces.json").read_text())[next(k for k in json.loads((P / "aa/out/pieces.json").read_text()) if k.startswith("serde_json "))]
long = sh(P / "aa/work/clones/aa", "cargo", "tree", "-p", "aa-cli", "-e", "normal,build", "--target", "x86_64-unknown-linux-gnu", "--prefix", "none", "--no-dedupe", "-f", "{p}|{f}").splitlines(); short = json.loads((P / "aa/out/pieces.json").read_text())      # сокращённое дерево даёт тот же список, что и полное
assert len(long) > len(short) and {f"{(w := l.split('|')[0].split(' '))[0]} {w[1][1:]}": sorted(filter(None, l.split("|")[1].split(","))) for l in long} == short, (long, short)
with ThreadPoolExecutor(4) as pool: out, slow, lists, only = pool.map(lambda x: step(x[0], "build.py", "many", "aa", "bb", "cc", *x[1]), (("many", []), ("lto", ["+lto"]), ("list", ["+list", "+text"]), ("check", ["+check", "+common"])))
t = json.loads((lists / "texts.json").read_text()); own = sum(int(x) for x in subprocess.run("find clones/*/apps clones/*/crates -name '*.rs' -not -path '*/tests/*' -printf '%s\\n'", shell=True, cwd=P / "list/work", capture_output=True, text=True).stdout.split()); assert not t["не нашлось"] and sum(v.get("Rust", 0) for v in t["пакет → вид → байт"].values()) == sum(v.get("Rust", [0, 0])[1] for v in t["чей → вид → [файлов, байт]"].values()) and {"aa-cli 0.3.1", "сам язык"} <= t["пакет → вид → байт"].keys() and t["чей → вид → [файлов, байт]"]["код программ"]["Rust"][1] == own > 0 and {"библиотека издателя", "чужие пакеты", "соединение"} <= t["чей → вид → [файлов, байт]"].keys() and 0 < t["сжато xz -9, байт"]["Rust"] <= t["сжато xz -9, байт"]["Rust, C и ассемблер"] <= t["сжато xz -9, байт"]["всё"], (t, own)          # текст программ — тот же, что насчитал find
got = json.loads((only / "many.json").read_text()); assert got["проверка компилятором"]["код"] == got["проверка компилятором"]["ошибок"] == 0 < got["проверка компилятором"]["кусков собрано"] and "сборка" not in got and not (P / "check/work/chimera/target/release/chimera").exists(), got
f = P / "check/work/clones/cc/crates/core/src/lib.rs"; f.write_text(f.read_text() + "\nfn broken() -> u8 { \"no\" }\n"); broken = subprocess.run([sys.executable, "-B", "-c", "import build as B; it, bad = B.make(B.WORK / 'chimera', '--workspace', '--keep-going', '--offline', cmd=('check',)); print(it['код'], it['ошибок'], *bad)"], cwd=HERE, env=dict(env, WORK=str(P / "check/work"), OUT=str(P / "check/out"), CACHE=str(P / "check/cache")), capture_output=True, text=True)      # сломанная программа названа по имени и месту
assert broken.stdout.startswith("101 1 ") and "src/lib.rs:" in broken.stdout, (broken.stdout, broken.stderr[-800:])
assert (lists / "chimera.lock").read_text() == (out / "chimera.lock").read_text() and "сборка" not in json.loads((lists / "many.json").read_text()) and not (P / "list/work/chimera/target").exists()
got = json.loads((out / "many.json").read_text()); assert got["сборка"]["код"] == 0 and set(got["размер"]) == {"обычная", "закреплённая", "слитая"} and set(json.loads((slow / "many.json").read_text())["размер"]) == {"lto"} and got["химера"]["ревизий craft-libs"] == 1, got
assert {n: (d["добавлено"], d["изменено"]) for n, d in got["химера"]["вход"].items()} == {"aa": (3, 1), "bb": (3, 1), "cc": (3, 1)}, got["химера"]["вход"]
for kind, one in got["пересборка"].items(): assert kind == "обычная" or one["кусков собрано"] <= 12, one                         # последний шаг: общие куски не пересобираются
kinds = {k: subprocess.run(["readelf", "-h", P / "many/cache/x" / k / "chimera"], capture_output=True, text=True).stdout for k in ("обычная", "закреплённая")}; assert "DYN" in kinds["обычная"] and "EXEC" in kinds["закреплённая"], kinds
out = step("many", "measure.py", "aa", "bb", "cc"); m = json.loads((out / "measure.json").read_text()); assert set(m) == {"части файла", "архив, байт", "карта", "память", "запуск, мс [раздельная, химера]"} and all(not x["не ответили"] and x["всего, КБ"] > 0 for v in m["память"].values() for x in v), m
out = step("many", "copies.py", "aa", "bb", "cc"); c = json.loads((out / "copies.json").read_text()); (P / "many/work/bin").rename(P / "many/work/nobin"); step("many", "copies.py", "aa", "bb", "cc"); (P / "many/work/nobin").rename(P / "many/work/bin"); assert c == json.loads((out / "copies.json").read_text())          # и без сборки, по сохранённым таблицам
assert c["точный кусок"]["доля суммы"]; assert c["пакет"]["доля суммы"] <= c["исходная функция"]["доля суммы"] <= c["та же подстановка"]["доля суммы"] <= c["точный кусок"]["доля суммы"] <= 1 and c["сумма по программам, байт"] == m["карта"]["сумма по программам, байт"] and c["точный кусок"]["объединение, байт"] == m["карта"]["объединение, байт"] and c["внутри химеры"]["байт"] == m["карта"]["куски химеры, байт"], c
c = c["внутри химеры"]["по пакетам → [байт, у кого]"]; assert sum(v for v, _ in c.values()) == m["карта"]["куски химеры, байт"] and [w for k, (_, w) in c.items() if k.startswith("aa_cli")] == [["aa"]], c
c = m["карта"]; share = c["из них есть в объединении, байт"] / c["куски химеры, байт"]; assert share > 0.97 and c["скольким нужен → [кусков, байт]"]["3"][1] > c["объединение, байт"] / 2 and sum(v[1] for v in c["чей → [кусков, байт, повторов убрано байт]"].values()) == c["объединение, байт"], (share, c)
sys.path.insert(0, str(HERE)); from measure import timed; took = [timed("sleep", "0.02") for _ in range(9)]; assert all(c == 0 for _, c in took) and 20 < sorted(t for t, _ in took)[4] < 28, took          # время не округляется до ступеней 15 и 31 мс
e = dict(env, OUT=str(P / "aa/out"), WORK=str(P / "aa/work"), CACHE=str(P / "many/cache"), ALSO=str(P / "aa/cache"), ROUNDS="5"); p = subprocess.run([sys.executable, "-B", str(HERE / "small.py"), "aa"], env=e, capture_output=True, text=True); assert p.returncode == 0, p.stderr[-2000:]
got = json.loads((P / "aa/out/small.json").read_text()); assert set(got["запуск, мс"]) == set(got["байт"]) == {"Р", "О", "Х"} and all(0 < v["медиана"] < 200 for v in got["запуск, мс"].values()) and got["байт"]["Х"] == (P / "many/cache/x/обычная/chimera").stat().st_size and all(0 < got["xz -9, байт"][k] < got["байт"][k] for k in "РО"), got
x = P / "many/cache/x/обычная"; spot = P / "spot"; spot.mkdir(); [os.link(x / "chimera", spot / f"{n}-cli") for n in ("aa", "bb", "cc")]; os.link(x / "chimera", spot / "other")
say = lambda *a: (lambda p: (p.returncode, p.stdout.strip(), p.stderr.strip()))(subprocess.run([str(spot / a[0]), *a[1:]], capture_output=True, text=True))
assert say("cc-cli", "code")[0] == 3 and say("bb-cli", "fail") == (1, "", 'Error: "bad"') and say("other")[0] == 2 and "aa-cli, bb-cli, cc-cli" in say("other")[2] and say("bb-cli", "worker")[1].split()[0] == "bb-cli", [say("cc-cli", "code"), say("bb-cli", "fail"), say("other")]
# Черновик вопросов: каждый инструмент и каждая команда, новый документ и файлы — из написанного руками
import asks as Q; assert Q.lines({"result": {"content": [{"text": "3 commands (id — label; * = undoable):\nnode.create* — Create {a.b: c}\n  path.join-all — Join\nnot a command\nnode.create* — Create"}]}}) == ["node.create", "path.join-all"] and Q.lines(None) == []      # список команд простым текстом
(P / "hand.json").write_text(json.dumps({"cc": {"слова": ["mcp", "--other"]}, "aa": {"новый": [["who", {}]], "файлы": [{"имя": "запись", "команды": [["write", "{r}/a.json"]]}]}}, ensure_ascii=False)); env["HAND"] = str(P / "hand.json")
draft = json.loads((step("aa", "asks.py", "aa") / "aa.json").read_text())["разговоры"]; assert [len(x["просьбы"]) for x in draft] == [9, 2] and draft[1]["сначала"] == [["who", {}]] and draft[1]["просьбы"] == [["command_run", {"id": "x.one"}], ["command_run", {"id": "x.two"}]] and draft[0]["слова"][1] == "--read-root", draft
draft = json.loads((step("cc", "asks.py", "cc") / "cc.json").read_text())["разговоры"]; assert len(draft) == 1 and draft[0]["слова"] == ["mcp", "--other"], draft
# Судья: у aa общий признак JSON меняет порядок ключей — это видно в разговоре, в файле и в собственной проверке; у bb — только в разговоре; cc ведёт себя как раньше; ответ с номером процесса негоден
(P / "ask").mkdir(); roots = ["--read-root", "{r}", "--write-root", "{r}"]
for n, calls, files in (("aa", [["both", {}], ["who", {}], ["now", {}], ["hang", {}], ["top", {"of": [1, 5]}], ["command_run", {"id": "x.two"}], ["clock", {}], ["mark", {}], ["none", {}]], [{"имя": "запись", "команды": [["write", "{r}/a.json"]]}]), ("bb", [["child", {}], ["top", {}]], [{"имя": "ошибка", "команды": [["fail"], ["worker"]]}]), ("cc", [["both", {}], ["top", {}]], [{"имя": "код", "команды": [["code"]]}])):
    (P / f"ask/{n}.json").write_text(json.dumps({"разговоры": [{"имя": "все", "слова": ["mcp", *(roots if n == "aa" else [])], "ждать": 2, **({"сначала": [["mark", {"set": True}]]} if n == "aa" else {}), "просьбы": calls}], "файлы": files}, ensure_ascii=False))
with ThreadPoolExecutor(3) as pool: list(pool.map(lambda n: (shutil.rmtree(P / n / "work"), step(n, "build.py", "tree", n)), ("aa", "bb", "cc")))         # судья работает на другой машине: деревья готовятся заново
def judge(n, *kinds):
    d = P / n; e = dict(env, WORK=str(d / "work"), OUT=str(d / "out"), CACHE=str(P / "many/cache"), ALSO=str(d / "cache"), ASK=str(P / "ask"), SPOT=str(P / f"room-{n}"), CLOCK=str(P / f"clock-{n}.so"))
    if not REAL: (d / "cache/tests.tar.zst").unlink(missing_ok=True)
    p = subprocess.run([sys.executable, "-B", str(HERE / "judge.py"), n, *kinds], env=e, capture_output=True, text=True); assert p.returncode == 0, (n, p.stdout[-800:], p.stderr[-2500:]); return [json.loads((d / "out" / f"judge_{k.replace(chr(32), chr(95))}.json").read_text()) for k in kinds]
with ThreadPoolExecutor(3) as pool: said = dict(zip(("aa", "bb", "cc"), pool.map(lambda n: (*judge(n, "own"), *judge(n, "обычная", "О")), ("aa", "bb", "cc"))))
for n, same, wrong, order, broke in (("aa", 6, 10, 10, 1), ("bb", 6, 4, 4, 0), ("cc", 9, 0, 0, 0)):
    a, b, c = said[n]; q = b["вопросы"]; assert c["вид"] == "О" and all(c["вопросы"][k] == q[k] for k in ("ответила так же", "разошлись", "разошлись по смыслу")), c      # порядок ключей меняет общая база, а не соединение в один файл
    assert a["вопросы"]["негодные"].keys() == ({"все: now {}"} if n == "aa" else set()) and (not REAL or a["проверки"]["запускают программу"] == {"aa": 2}.get(n, 1)), a
    assert (q["ответила так же"], q["разошлись"], q["разошлись только порядком ключей"], q["то так, то эдак"]) == (same, wrong, order, 0) and (not REAL or b["проверки"]["сравнение"]["сломались"] == broke), b
    if n == "aa" and REAL: told = b["проверки"]["что сказали сломавшиеся"]; assert [k.split(" ")[-1] for k in told] == ["order"] and all(x in next(iter(told.values())) for x in ("left", "right", '\\"a\\":2')), told          # слова сломавшейся собственной проверки сохранены
    if n == "aa": assert {"все: both {}", "запись: папка/a.json"} < set(q["где разошлись"]) and a["вопросы"]["молчит"] == ["все: hang {}"] and "1798459200000000000" in json.loads((P / "aa/out/said.json").read_text())["все: clock {}"] and all("true" in json.loads((P / "aa/out/said.json").read_text())[k] for k in ("все: clock {}", "все: подготовка 1", "все: mark {}")), q       # часы стоят, а ждать программа умеет; подготовка повторена и после перезапуска
# Повторы: три раза у каждой из трёх; ответ с номером процесса непостоянен у самой Р, остальное всегда иначе у обеих и только порядком ключей
(P / "odd.json").write_text(json.dumps({n: [*said[n][1]["вопросы"]["где разошлись"], *(["все: now {}"] if n == "aa" else [])] for n in ("aa", "bb")}, ensure_ascii=False))
(P / "every.json").write_text(json.dumps({"bb": "все", "cc": "все"}))
def again(n, odd="odd.json", cache="many/cache", *kinds):
    d = P / n; e = dict(env, WORK=str(d / "work"), OUT=str(d / "out"), CACHE=str(P / cache), ALSO=str(d / "cache"), ASK=str(P / "ask"), SPOT=str(P / f"room-{n}"), CLOCK=str(P / f"clock-{n}.so"), ODD=str(P / odd)); p = subprocess.run([sys.executable, "-B", str(HERE / "again.py"), n, "3", *kinds], env=e, capture_output=True, text=True)
    assert p.returncode == 0, (n, p.stdout[-800:], p.stderr[-2500:]); return json.loads((d / "out/again.json").read_text())
with ThreadPoolExecutor(2) as pool:
    for n, r in zip(("aa", "bb"), pool.map(again, ("aa", "bb"))):
        wrong = list(said[n][1]["вопросы"]["где разошлись"]); assert r["раз"] == 3 and r["у самой Р непостоянны"] == (["все: now {}"] if n == "aa" else []) and r["только порядок ключей"] == wrong and all(set(v) - {"все: now {}"} == set(wrong) for v in r["всегда иначе, чем у Р"].values()) and set(r["всегда иначе, чем у Р"]) == {"О", "обычная"} and all(sum(c for c, _ in t[k]) == 3 for t in r["вопросы"].values() for k in t), r
spoil = [(P / f"aa/out/odd/{k}/запись_папка_a.json").read_text() for k in ("Р", "О", "обычная")]; assert spoil[0] != spoil[1] == spoil[2] and spoil[0] == json.loads((P / "aa/out/again.json").read_text())["вопросы"]["запись: папка/a.json"]["Р"][0][1] and not (P / "bb/out/odd").exists(), spoil          # спорный файл сохранён от каждой
r = again("bb", "every.json"); assert set(r["вопросы"]) == set(said["bb"][1]["вопросы"]["где разошлись"]) and r["только порядок ключей"] and not r["у самой Р непостоянны"], r          # «все»: из полного списка в ответ попали ровно те, где ответили иначе
# Своя копия рядом: у cc спорный JSON отдельный вместе с пакетом библиотеки, который до него идёт; остальное общее. Теперь все три отвечают как раздельные, а текст копий тот же
(P / "own.json").write_text(json.dumps({"aa": ["craft-d"], "cc": ["serde_json"]})); env["OWN"] = str(P / "own.json"); out = step("apart", "build.py", "many", "aa", "bb", "cc", "+own"); step("apart", "measure.py", "aa", "bb", "cc"); both = json.loads((out / "many.json").read_text())["свои копии"]; j = both["cc"]; d = P / "apart/work/own/cc"; assert [x.split(" ")[0] for x in both["aa"]["копии"]] == ["craft-d"], both["aa"]
assert j["скопировано пакетов"] == 2 and [x.split(" ")[0] for x in j["копии"]] == ["craft-a", "serde_json"] and j["своих пакетов на пути"] == 1 and j["адресов переписано у программы"] == 2 and "preserve_order" in j["спорные"]["serde_json"]["настроен у программы"], j
near = next((P / "cargo/git/checkouts").glob(f"craft-libs-*/{r2[:7]}")); mine = next(d.glob("craft-libs-*")); assert [f for f in subprocess.run(["diff", "-rq", "-x", ".git", near, mine], capture_output=True, text=True).stdout.splitlines()] == [f"Files {near}/crates/a/Cargo.toml and {mine}/crates/a/Cargo.toml differ"], list(d.iterdir())
lock = tomllib.loads((out / "chimera.lock").read_text())["package"]; assert sorted((p["name"], "source" in p) for p in lock if p["name"] in ("craft-a", "craft-b", "serde_json", "itoa")) == [("craft-a", False), ("craft-a", True), ("craft-b", True), ("itoa", True), ("serde_json", False), ("serde_json", True)], lock      # соседний пакет библиотеки и подмена остались общими
assert sorted(p["name"] for p in lock if p["name"].startswith("pair")) == ["pair-x", "pair-y"] and len({p["source"] for p in lock if p["name"].startswith("pair")}) == 1, [p for p in lock if p["name"].startswith("pair")]
def judged(n, cache, *kinds):
    d = P / n; e = dict(env, WORK=str(d / "work"), OUT=str(d / "out"), CACHE=str(P / cache), ALSO=str(d / "cache"), ASK=str(P / "ask"), SPOT=str(P / f"room-{n}"), CLOCK=str(P / f"clock-{n}.so")); p = subprocess.run([sys.executable, "-B", str(HERE / "judge.py"), n, *kinds], env=e, capture_output=True, text=True); assert p.returncode == 0, (n, p.stdout[-800:], p.stderr[-2500:])
    return [json.loads((d / "out" / f"judge_{k}.json").read_text()) for k in kinds]
with ThreadPoolExecutor(3) as pool:
    for n, two in zip(("aa", "bb", "cc"), pool.map(lambda n: judged(n, "apart/cache", "обычная", "О"), ("aa", "bb", "cc"))): assert all(x["вопросы"]["разошлись"] == 0 and x["вопросы"]["ответила так же"] == said[n][1]["вопросы"]["ответила так же"] + said[n][1]["вопросы"]["разошлись"] and (not REAL or x["проверки"]["сравнение"]["сломались"] == 0) for x in two), (n, two)
# Причина: с одним признаком JSON раздельная aa отвечает в точности как химера; другая версия either у cc не меняет ни одного ответа
lock = tomllib.loads((P / "cc/work/clones/cc/Cargo.lock").read_text())["package"]; have = next(p["version"] for p in lock if p["name"] == "either"); other = "1.13.0" if have != "1.13.0" else "1.12.0"; was = again("aa")["вопросы"]
out = step("why", "build.py", "cause", "aa", "serde_json+preserve_order"); j = json.loads((out / "cause.json").read_text()); assert j["сборка"]["код"] == 0 and not j["ушло из списка"] and "cause 0.0.0" in j["пришло в список"], j
r = again("aa", "odd.json", "why/cache", "причина")["вопросы"]; assert all(r[q]["причина"] == was[q]["обычная"] != r[q]["Р"] for q in said["aa"][1]["вопросы"]["где разошлись"]), r
out = step("why2", "build.py", "cause", "cc", f"either={other}"); j = json.loads((out / "cause.json").read_text()); assert (j["ушло из списка"], j["пришло в список"]) == ([f"either {have}"], [f"either {other}"]), j
r = again("cc", "every.json", "why2/cache", "причина"); assert not r["вопросы"] and r["раз"] == 3, r
# Порчи: в largest и top правка видна в ответах всегда; в quiet две правки из четырёх задевают только ветку для числа 77, которой никто не спрашивает, — их судья видеть не должен.
# top лежит в другом пакете и портится раньше quiet: если бы её порча осталась в следующей химере, судья «заметил» бы и невидимую
lib_file = next((P / "cargo/git/checkouts").glob(f"craft-libs-*/{r2[:7]}/crates/a/src/lib.rs")); both = lambda: [(lib_file.parents[2] / c / "src/lib.rs").read_text() for c in "ab"]; before = both(); step("many", "harm.py", "3", os.environ.get("SEED", "3"), "aa", "bb", "cc"); h = json.loads((P / "many/out/harm.json").read_text()); order = [x["функция"] for x in h["порчи"]]
assert both() == before and sorted(order) == ["largest", "quiet", "top"] and order.index("top") < order.index("quiet") and h["химера, собранная после порч, — та же, что до них"] and all(x["было"] != x["стало"] and (P / f"many/cache/x/порча {x['номер']}/chimera").exists() for x in h["порчи"]), h
hidden = [("78" in x["стало"] or "least - x" in x["стало"]) for x in h["порчи"]]; assert hidden[order.index("quiet")], h["порчи"]
with ThreadPoolExecutor(3) as pool: harms = list(pool.map(lambda n: [len(a["вопросы"]["разошлись по смыслу"]) for a in judge(n, "обычная", "порча 1", "порча 2", "порча 3")], ("aa", "bb", "cc")))
for n, (plain, *each) in zip(("aa", "bb", "cc"), harms): assert [x == plain for x in each] == hidden, (n, plain, each, h["порчи"])
print("цепочка верна" + ("" if REAL else " (архив проверок — заглушка)") + ": сборка по одной, осмотр, химера, три вида последнего шага, LTO, замеры; доля кусков химеры, известных по раздельным:", round(share, 4))
