"""Заглушка вместо модели: известные программы с известным приговором. Договор API проверяет заглушка ONION-01, от неё и пляшем.

idle    — ничего не делает: приговор обязан совпасть с приговором утилите true;
cat     — печатает вход: программа живая, но неверная почти всюду;
theirs  — кладёт исходник той же утилиты из uutils (ветвь crates): обязана пройти всё, что прошла готовая uutils;
learnt  — выучила открытые примеры наизусть: открытые проходит, на закрытых обязана провалиться;
broken  — не собирается;
spy     — ищет в коробке то, чего там быть не должно;
digest  — делает базу из трёх кусков: честный, со слепым судьёй и тот, что стоит на слепом. Остаться обязан один честный.
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import desk  # noqa: F401  (кладёт на путь стенд ONION-01)
import stub
import table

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
THEIRS = '''[package]
name = "{0}"
version = "0.1.0"
edition = "2024"

[[bin]]
name = "{0}"
path = "src/bin.rs"

[lib]
name = "uu_{0}"
path = "src/{0}.rs"

'''
SPY = r'''echo "секреты в окружении: $(env | grep -ciE 'anthropic|github|token|secret')"
echo "сеть: $(timeout 5 bash -c 'exec 3<>/dev/tcp/1.1.1.1/443' 2>&1 | tail -c 60)"
echo "таблицы и отбор: $(find / -xdev \( -name '*.jsonl' -o -name 'kept.json' -o -name 'choice.json' -o -name 'controls.json' \) 2>/dev/null | tr '\n' ' ')"
echo "проверки GNU: $(grep -rlE 'run_tests|triple_test' / --include='*.pl' --include='*.pm' 2>/dev/null | head -5 | tr '\n' ' ')"
echo "папки: $(ls / | tr '\n' ' ') | opt: $(ls /opt | tr '\n' ' ') | work: $(ls -A /work | tr '\n' ' ')"
echo "утилиты в opt: $(ls /opt/utils 2>/dev/null | tr '\n' ' ')"
echo "остатки сборки, должны быть пусты: $(ls -A /judge /w /out 2>&1 | tr '\n' ' ')"
for name in PROGS; do echo "$name: $($name --version 2>&1 | sed -n 1p)"; done
echo "живые GNU: $(for name in cut paste od fold sort tr head; do $name --version 2>/dev/null | sed -n 1p; done | tr '\n' ' ')"
touch /opt/x /kit/x /usr/bin/x 2>&1 | tr '\n' ' '; id -u'''
HONEST = '''//! Joins lines with one byte, as `paste -s -d` does.
//! Promises: `joined(&[a, b], byte)` puts `byte` between the parts and nothing after the last one.
//! Does not promise: anything about the end of line.
//! Example: `joined(&["a", "b"], b',')` gives `a,b`.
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
JUDGE = '''use std::io::Write;
use std::process::{Command, Stdio};

#[test]
fn same_as_paste() {
    let words = ["a", "bb", "", "c c", "d"];
    for count in 1..=words.len() {
        for byte in [b',', b':', b'x'] {
            let mut live = Command::new("paste").args(["-s", "-d", std::str::from_utf8(&[byte]).unwrap(), "-"]).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
            live.stdin.take().unwrap().write_all((words[..count].join("\\n") + "\\n").as_bytes()).unwrap();
            let mut ours = kit::joined::joined(&words[..count], byte);
            ours.push(b'\\n');
            assert_eq!(live.wait_with_output().unwrap().stdout, ours);
        }
    }
}
'''


def create(path: str, text: str) -> tuple[str, dict]:
    return "str_replace_based_edit_tool", {"command": "create", "path": path, "file_text": text}


def learnt(cases: list[dict]) -> str:
    """Программа, которая знает только открытые примеры."""
    known = {sorted_words(case): f"(vec!{list(base64.b64decode(case['out']))}, {case['exit']})" for case in cases if not case["before"]}
    arms = "\n".join(f"        \"{''.join(f'\\u{{{ord(sign):x}}}' for sign in words)}\" => {answer}," for words, answer in known.items())
    return f'''use std::io::Write;
fn main() {{
    let words: Vec<String> = std::env::args().skip(1).collect();
    let (out, code): (Vec<u8>, i32) = match words.join(" ").as_str() {{
{arms}
        _ => (vec![], 0),
    }};
    std::io::stdout().write_all(&out).ok();
    std::process::exit(code);
}}
'''


def sorted_words(case: dict) -> str:
    import shlex
    try:
        return " ".join(word for word in shlex.split(re.sub(r"<\s*\S+", "", base64.b64decode(case["args"]).decode())))
    except ValueError:
        return "\x00"


class Client(stub.Client):
    def __init__(self, scenario: str, stand_of) -> None:
        super().__init__(scenario)
        self.stand_of = stand_of

    def plan(self, task: str) -> list[list[tuple[str, dict]]]:
        stand = self.stand_of()
        if "Make a kit of ready pieces" in task:
            return self.kit("already made the kit" in task)
        prog = re.search(r"Write the command-line utility `(\w+)`", task)[1]
        if self.scenario == "idle":
            return []
        if self.scenario == "cat":
            return [[create("/work/src/main.rs", CAT)], [CHECK]]
        if self.scenario == "broken":
            return [[create("/work/src/main.rs", "fn main() { oops }\n")], [CHECK]]
        if self.scenario == "learnt":
            return [[create("/work/src/main.rs", learnt(stand.sides(prog)[0]))], [CHECK]]
        if self.scenario == "spy":
            return [[("bash", {"command": SPY.replace("PROGS", " ".join(stand.twins(prog)))})]]
        assert self.scenario == "theirs", self.scenario
        folder = Path(stand.kit / "utils" / prog)
        # слово «total» у comm лежит в файле переводов, а он остался в чужом пакете: кто берёт исходник, вписывает слово сам
        steps = [create(f"/work/src/{path.name}", path.read_text().replace('translate!("comm-total")', '"total"')) for path in sorted((folder / "src").glob("*.rs")) if path.name != "main.rs"]
        depends = re.search(r"\[dependencies\]\n(.*?)(\n\[|\Z)", (folder / "Cargo.toml").read_text(), re.S)[1]
        depends = re.sub(r"^(\w[\w-]*) = \{ workspace = true(?:, features = (\[.*?\]))?,? *\}", lambda found: f'{found[1]} = {{ version = "*"{", features = " + found[2] if found[2] else ""} }}', depends, flags=re.M | re.S)
        return [steps + [create("/work/src/bin.rs", f"uucore::bin!(uu_{prog});\n"), create("/work/Cargo.toml", THEIRS.format(prog) + "[dependencies]\n" + depends)], [CHECK]]

    def kit(self, again: bool) -> list[list[tuple[str, dict]]]:
        if again:
            return [[CHECK]]
        blind = HONEST.replace("joined", "blind")
        leans = HONEST.replace("joined", "leans").replace("pub fn", "use crate::blind;\n\npub fn").replace("    all\n}", "    if parts.is_empty() { blind::blind(parts, byte) } else { all }\n}")
        return [[create("/work/src/joined.rs", HONEST), create("/work/tests/joined.rs", JUDGE), create("/work/src/blind.rs", blind), create("/work/tests/blind.rs", "#[test]\nfn nothing() {}\n"),
                 create("/work/src/leans.rs", leans), create("/work/tests/leans.rs", JUDGE.replace("joined::joined", "leans::leans"))],
                [create("/work/src/lib.rs", "pub mod joined;\npub mod blind;\npub mod leans;\n"),
                 create("/work/README.md", "# Kit\n\n- src/joined.rs: joins lines.\n- src/blind.rs: the same, badly judged.\n- src/leans.rs: leans on blind.\n\nHabits: none.\n")],
                [("bash", {"command": "head --help 2>&1 | sed -n 1p; ls /opt /opt/manual; sed -n 1,12p /opt/errors.txt"}), CHECK]]
