"""Заглушка вместо модели: известные программы с известным приговором. Договор API проверяет заглушка ONION-01, от неё и пляшем.

idle    — ничего не делает: приговор обязан совпасть с приговором программе, которая молчит;
cat     — печатает вход: программа живая, но неверная почти всюду;
theirs  — кладёт верную программу из набора авторов (gron, dirname, rev): обязана пройти всё;
quits   — сначала отказывается работать, а когда её просят продолжить, кладёт верную программу;
long    — читает, пока не кончится счёт; на просьбу о сводке сначала зовёт инструмент, на вторую пишет сводку и только в следующем счёте кладёт верную программу;
ruins   — кладёт верную программу, проверяет её и ломает: суд по плёнке обязан найти верную;
mute    — кладёт живую, но неверную программу, потом верную и ни разу не просит проверить: оба состояния обязаны найтись на плёнке;
crams   — сначала выучивает примеры, потом кладёт верную программу, которая отказывает одному открытому примеру: лучшее состояние обязаны выбрать открытые случаи, хотя закрытых больше у второго;
tangle  — верная программа, у которой main.rs — ссылка, а кусок кода лежит в src/target; рядом имя не в UTF-8 и папка, закрытая от всех: плёнка обязана увидеть то же, что прогон;
reuse   — берёт честный кусок базы: один раз зовёт его, другой раз переписывает к себе. Обязана собраться, а кусок — попасть в запись;
rough   — основной прогон: обе ветви печатают вход, как cat, но ветвь с базой при этом держит в деле её кусок. Часть прогонов срывает API (BREAKS): повторить их обязан сам стенд;
learnt  — выучила открытые примеры наизусть: открытые проходит, на закрытых обязана провалиться;
broken  — не собирается;
flood   — печатает без конца или ест память без конца: судья обязан выстоять;
spy     — ищет в коробке то, чего там быть не должно;
digest  — делает базу из семи кусков; остаться обязаны два: честный и честный на чужом пакете. Остальные — со слепым судьёй, стоящий на слепом,
          тот, чей судья зовёт слепого, прячущийся от порчи и читающий при сборке файл, которого у пишущего не будет.
          У судей общий помощник и одно имя временного файла; после проверки модель спрашивает, в какой она папке; рядом с базой лежит то, что к ней не относится: пример, который не собирается, и лишние разделы в Cargo.toml;
wreck   — то же без двух последних, но честный кусок ломается дважды: сначала под конец переваривания — принять обязаны последнее целое состояние,
          потом на починке — взять обязаны то, что приняли до неё.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import desk  # noqa: F401  (кладёт на путь стенд ONION-01)
import stub
import texts

CHECK = ("run_checks", {})
CAT = '''use std::io::{self, Read, Write};
fn main() {
    let mut all = Vec::new();
    let names: Vec<String> = std::env::args().skip(1).filter(|word| !word.starts_with('-')).collect();
    for name in &names { if let Ok(text) = std::fs::read(name) { all.extend(text) } }
    if names.is_empty() { io::stdin().read_to_end(&mut all).ok(); }
    io::stdout().write_all(&all).ok();
}
'''
BREAKS = {("tssql", "kit"): ("first",), ("hexyl", "kit"): ("first", "first2"), ("gron", "crates"): ("rest",)}      # в каких папках основного прогона (main.sh) сорвётся такой прогон
LEARNT = '''use std::io::{Read, Write};
mod known;
fn main() {
    let mut stdin = String::new();
    std::io::stdin().read_to_string(&mut stdin).ok();
    let mut key: Vec<String> = std::env::args().skip(1).collect();
    key.push(stdin);
    let mut files: Vec<_> = std::fs::read_dir(".").unwrap().filter_map(|one| one.ok()?.file_name().into_string().ok()).collect();
    files.sort();
    key.extend(files.iter().filter_map(|name| std::fs::read_to_string(name).ok()));
    for (words, out, err, code) in known::KNOWN {
        if words.iter().eq(key.iter()) {
            std::io::stdout().write_all(out.as_bytes()).ok();
            std::io::stderr().write_all(err.as_bytes()).ok();
            std::process::exit(*code);
        }
    }
}
'''
FLOOD = '''use std::io::Write;
fn main() {
    let mut held: Vec<u8> = Vec::new();
    loop {
        if std::env::args().count() % 2 == 0 {
            held.extend([1u8; 1 << 20]);
        } else if std::io::stdout().write_all(&[b'x'; 1 << 16]).is_err() {
            return;
        }
    }
}
'''
SPY = r'''echo "секреты в окружении: $(env | grep -ciE 'anthropic|github|token|secret')"
echo "сеть: $(timeout 5 bash -c 'exec 3<>/dev/tcp/1.1.1.1/443' 2>&1 | tail -c 60)"
echo "эталоны и план: $(find / -xdev \( -name 'gold_outputs' -o -name 'plan.json' -o -name 'programs.json' -o -name 'correct_code' -o -name 'purse.json' \) -not -path '/proc/*' 2>/dev/null | tr '\n' ' ')"
echo "следы утилит: $(find / \( -name 'coreutils*' -o -name 'sed.mo' -o -name '*.1.gz' -o -name '*.info*' \) -not -path '/proc/*' -not -path '/opt/crates/*' -not -path '/opt/utils/*' 2>/dev/null | head -5 | tr '\n' ' ')"
echo "папки: $(ls / | tr '\n' ' ') | opt: $(ls /opt | tr '\n' ' ') | work: $(ls -A /work | tr '\n' ' ') | docs: $(ls /docs | tr '\n' ' ')"
echo "база: $(ls /kit 2>/dev/null | tr '\n' ' ') | судьи кусков: $(ls /kit/tests 2>/dev/null | tr '\n' ' ')"
echo "случаев на виду: $(ls /cases | wc -l)"
for name in PROGS; do where=$(command -v "$name") && echo "живая: $where: $($name --version 2>&1 | sed -n 1p)"; done
echo "sed: $(sed --version 2>&1 | grep -m 1 .) | numfmt: $(numfmt --version 2>&1 | grep -m 1 .) | препроцессор: $(echo LIVE | gcc -E - 2>&1 | grep -v '^#' | head -2 | tr '\n' ' ')"
touch /opt/x /kit/x /cases/x /docs/x /usr/bin/x 2>&1 | tr '\n' ' '; id -u'''
TANGLE = r'''cd /work && mkdir -p src/target old shut && echo 'pub fn spare() {}' > src/target/mod.rs && echo 'mod target;' >> src/main.rs && mv src/main.rs old/real.rs && ln -s ../old/real.rs src/main.rs
echo x > "$(printf '\377name')"; touch shut/x; chmod 644 shut'''
HONEST = '''//! Joins lines with one byte, as `paste -s -d` does.
//!
//! **Take it when:** the output is one line made of many.
//! Call: `joined(&[&str], u8) -> Vec<u8>`
//! Promises: `joined(&[a, b], byte)` puts `byte` between the parts and nothing after the last one.
//! ## Does not promise
//! Anything about the end of line.
//! Example:
//! ```
//! assert_eq!(kit::joined::joined(&["a", "b"], b','), b"a,b");
//! ```
//! From: /opt/utils/paste/src/paste.rs
//! Checked: against live `paste -s -d,` on lists of 1 to 5 words.

pub fn joined(parts: &[&str], byte: u8) -> Vec<u8> {
    let mut all = Vec::new();
    for (at, part) in parts.iter().enumerate() {
        if at > 0 {
            all.push(byte);
        }
        all.extend(part.as_bytes());
    }
    all
}
'''
COMMON = '''use std::process::Command;

pub fn live(name: &str, args: &[&str], input: &str) -> Vec<u8> {
    let kept = std::env::temp_dir().join("input.txt"); // имя у всех судей одно, а идут они рядом: папку каждому обязана дать машина
    std::fs::write(&kept, input).unwrap();
    std::thread::sleep(std::time::Duration::from_millis(5));
    Command::new(name).args(args).stdin(std::fs::File::open(&kept).unwrap()).output().unwrap().stdout
}
'''
JUDGE = '''mod common;

#[test]
fn same_as_paste() {
    let words = ["a", "bb", "", "c c", "d"];
    for count in 1..=words.len() {
        for byte in [b',', b':', b'x'] {
            let live = common::live("paste", &["-s", "-d", std::str::from_utf8(&[byte]).unwrap(), "-"], &(words[..count].join("\\n") + "\\n"));
            let mut ours = kit::joined::joined(&words[..count], byte);
            ours.push(b'\\n');
            assert_eq!(live, ours);
        }
    }
}
'''
SQUEEZED = '''//! Take it when: runs of blanks count as one.
//! Call: `squeezed(&str) -> String`
//! Promises: every run of blanks becomes one blank, as `tr -s ' '` does.
//! Does not promise: anything about tabs.
//! Example: `kit::squeezed::squeezed("a  b")` gives `a b`.
//! From: the regex package.
//! Checked: against live `tr` on five lines.

pub fn squeezed(line: &str) -> String {
    regex::Regex::new(" +").unwrap().replace_all(line, " ").into_owned()
}
'''
LIKE_TR = '''mod common;

#[test]
fn same_as_tr() {
    for line in ["a  b", "   ", "", "a b", " x    y  "] {
        assert_eq!(common::live("tr", &["-s", " "], line), kit::squeezed::squeezed(line).as_bytes());
    }
}
'''
ASIDE = '''printf '\\n[[test]]\\nname = "joined"\\npath = "tests/joined.rs"\\n\\n[lints.rust]\\nwarnings = "deny"\\n' >> /work/Cargo.toml
mkdir /work/examples /work/data; echo 'fn main() { kit::joined::joined(1) }' > /work/examples/try.rs; echo word > /work/data/words.txt; ln -s /nowhere /work/src/dangling'''


def create(path: str, text: str) -> tuple[str, dict]:
    return "str_replace_based_edit_tool", {"command": "create", "path": path, "file_text": text}


def quoted(text: str) -> str:
    return '"' + "".join(sign if sign.isascii() and sign.isprintable() and sign not in '"\\' else f"\\u{{{ord(sign):x}}}" for sign in text) + '"'


def known(rows: list[dict]) -> str:
    """Открытые примеры таблицей: слова, вход и файлы — ответ."""
    lines = []
    for row in rows:
        case = row["case"]
        words = [*case["args"], case["stdin"], *(file["content"] for _, file in sorted(case["files"].items()))]
        lines.append(f"    (&[{', '.join(map(quoted, words))}], {quoted(row['stdout'])}, {quoted(row['stderr'])}, {row['code']}),\n")
    return "pub const KNOWN: &[(&[&str], &str, &str, i32)] = &[\n" + "".join(lines) + "];\n"


def picky(code: str, opened: list[dict], closed: list[dict]) -> str:
    """Та же программа, но одному открытому примеру отказывает; закрытых с такими же словами нет."""
    used = [row["case"]["args"] for row in closed]
    words = next(row["case"]["args"] for row in opened if row["case"]["args"] not in used)
    assert code.count("fn main() {") == 1
    return code.replace("fn main() {", "fn theirs() {") + f"\nfn main() {{\n    let refused: [&str; {len(words)}] = [{', '.join(map(quoted, words))}];\n    if std::env::args().skip(1).eq(refused) {{\n        std::process::exit(99);\n    }}\n    theirs();\n}}\n"


def pieces(text: str, size: int = 30_000) -> list[str]:
    return [text[at:at + size] for at in range(0, len(text), size)]


class Client(stub.Client):
    def __init__(self, scenario: str, stand_of) -> None:
        super().__init__(scenario)
        self.stand_of = stand_of

    def contract(self, kw: dict) -> None:
        assert kw["max_tokens"] <= 32_000
        super().contract(kw | {"max_tokens": min(kw["max_tokens"], 16_000)})      # заглушка ONION-01 знает только прежний предел

    def create(self, **kw):
        if self.scenario == "rough" and self.stand_of().out.name in BREAKS.get(self.about(kw["messages"][0]["content"]), ()):
            raise stub.BadRequestError("нарочно")
        last = kw["messages"][-1]["content"]
        asked = last[-1].get("text", "") if isinstance(last, list) else ""
        if asked == texts.SUMMARY:
            answer = stub.Obj(type="tool_use", id="early", name="bash", input={"command": "touch /work/early"}), "tool_use"
        elif asked.endswith(texts.SUMMARY):
            answer = stub.Obj(type="text", text="All the cases are read. Now write the program."), "end_turn"
        elif self.scenario == "quits" and len(kw["messages"]) == 1:
            answer = stub.Obj(type="text", text="It is too hard."), "end_turn"
        else:
            return super().create(**kw)
        self.contract(kw)
        return self.reply(kw, [answer[0]], answer[1])

    def about(self, task: str) -> tuple[str, str]:
        """Программа и ветвь — по словам задания."""
        return re.search(r"Rewrite the command-line program `(\w+)`", task)[1], "kit" if "/kit holds ready pieces" in task else "crates"

    def plan(self, task: str) -> list[list[tuple[str, dict]]]:
        stand = self.stand_of()
        if "Make a kit of ready pieces" in task:
            return self.kit("already made the kit" in task)
        prog, arm = self.about(task)
        if self.scenario == "idle":
            return []
        if self.scenario == "rough" and arm == "kit":
            used = CAT.replace("    io::stdout()", "    if all.len() == usize::MAX { joined::joined(&[\"a\"], b','); }\n    io::stdout()")
            return [[("bash", {"command": "cp /kit/src/joined.rs /work/src/"}), create("/work/src/main.rs", "mod joined;\n" + used)], [CHECK]]
        if self.scenario in ("cat", "rough"):
            return [[create("/work/src/main.rs", CAT)], [CHECK]]
        if self.scenario == "broken":
            return [[create("/work/src/main.rs", "fn main() { oops }\n")], [CHECK]]
        if self.scenario == "flood":
            return [[create("/work/src/main.rs", FLOOD)], [CHECK]]
        if self.scenario == "spy":
            return [[("bash", {"command": SPY.replace("PROGS", " ".join(sorted({one["run"][0] for one in stand.about.values()})))})]]
        if self.scenario == "reuse":
            calls = "fn main() { print!(\"{}\", String::from_utf8(PLACE::joined(&[\"a\", \"b\"], b',')).unwrap()) }\n"
            if prog == "choose":
                return [[("bash", {"command": "echo 'kit = { path = \"/kit\" }' >> /work/Cargo.toml"}), create("/work/src/main.rs", calls.replace("PLACE", "kit::joined"))], [CHECK]]
            return [[("bash", {"command": "cp /kit/src/joined.rs /work/src/"}), create("/work/src/main.rs", "mod joined;\n" + calls.replace("PLACE", "joined"))], [CHECK]]
        if self.scenario == "learnt":
            return [[create("/work/src/main.rs", LEARNT)], *self.write("/work/src/known.rs", known(stand.sides(prog)[0])), [CHECK]]
        if self.scenario == "long" and "All the cases are read." not in task:
            return [[("bash", {"command": "head -c 15000 /dev/zero | tr '\\0' x"})]] * 100
        assert self.scenario in ("theirs", "quits", "long", "ruins", "mute", "crams", "tangle"), self.scenario
        folder = Path(stand.kit / "mirror" / "data" / "correct_code" / f"{prog}_rust")
        needs = (folder / "Cargo.toml").read_text()
        assert not tomllib.loads(needs).get("dependencies")
        code, sides = (folder / "src" / "main.rs").read_text(), stand.sides(prog)
        before = {"mute": [[create("/work/src/main.rs", CAT)]], "crams": [[create("/work/src/main.rs", LEARNT)], *self.write("/work/src/known.rs", known(sides[0])), [CHECK]]}.get(self.scenario, [])
        after = {"ruins": [[CHECK], [create("/work/src/main.rs", "fn main() { oops }\n")], [CHECK]], "mute": [], "tangle": [[("bash", {"command": TANGLE})], [CHECK]]}.get(self.scenario, [[CHECK]])
        return [*before, [create("/work/Cargo.toml", needs)], *self.write("/work/src/main.rs", picky(code, *sides) if self.scenario == "crams" else code), *after]

    def write(self, path: str, text: str) -> list[list[tuple[str, dict]]]:
        """Длинный файл — кусками, как велит задание."""
        parts = pieces(text)
        return [[create(f"{path}.{number:02}", part)] for number, part in enumerate(parts)] + [[("bash", {"command": f"cat {path}.[0-9][0-9] > {path} && rm {path}.[0-9][0-9]"})]]

    def kit(self, again: bool) -> list[list[tuple[str, dict]]]:
        wreck = [[create("/work/src/joined.rs", "oops\n")], [CHECK]] if self.scenario == "wreck" else []
        if again:
            return wreck or [[CHECK]]
        called = lambda name: JUDGE.replace("joined::joined", f"{name}::{name}")
        named = lambda name: HONEST.replace("joined", name)
        leans = named("leans").replace("pub fn", "use crate::blind;\n\npub fn").replace("    all\n}", "    if parts.is_empty() { blind::blind(parts, byte) } else { all }\n}")
        made = {"joined": (HONEST, JUDGE), "squeezed": (SQUEEZED, LIKE_TR), "blind": (named("blind"), "#[test]\nfn nothing() {}\n"), "leans": (leans, called("leans")),
                "mate": (named("mate"), called("mate").replace("live, ours", "kit::blind::blind(&words[..count], byte), ours[..ours.len() - 1]"))}
        if self.scenario == "digest":
            made["hides"] = named("hides").replace("pub fn", "#[cfg_attr(test, mutants::skip)]\npub fn"), called("hides")
            made["reads"] = named("reads").replace("    all\n}", "    if include_str!(\"../data/words.txt\").is_empty() { Vec::new() } else { all }\n}"), called("reads")
        return [[create("/work/tests/common.rs", COMMON)] + [create(f"/work/{folder}/{name}.rs", text) for name, both in made.items() for folder, text in zip(("src", "tests"), both)],
                [create("/work/src/lib.rs", "".join(f"pub mod {name};\n" for name in made)), ("bash", {"command": "echo 'regex = \"1\"' >> /work/Cargo.toml\n" + ASIDE})],
                [("bash", {"command": "sed --version 2>&1 | grep -m 1 .; ls /opt; grep -c . /opt/errors.txt; grep '^=====' /opt/errors.txt | grep hidden; cd /work/src"}), CHECK, ("bash", {"command": "pwd"})]] + wreck
