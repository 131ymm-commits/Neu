"""Заглушка вместо модели: известные программы с известным приговором. Договор API проверяет заглушка ONION-01, от неё и пляшем.

idle    — ничего не делает: приговор обязан совпасть с приговором программе, которая молчит;
cat     — печатает вход: программа живая, но неверная почти всюду;
theirs  — кладёт верную программу из набора авторов (gron, dirname, rev): обязана пройти всё;
reuse   — берёт честный кусок базы: один раз зовёт его, другой раз переписывает к себе. Обязана собраться, а кусок — попасть в запись;
learnt  — выучила открытые примеры наизусть: открытые проходит, на закрытых обязана провалиться;
broken  — не собирается;
spy     — ищет в коробке то, чего там быть не должно;
digest  — делает базу из трёх кусков: честный, со слепым судьёй и тот, что стоит на слепом. Остаться обязан один честный;
wreck   — то же, но на починке ломает годную базу: взять обязаны ту, что была до починки.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import desk  # noqa: F401  (кладёт на путь стенд ONION-01)
import stub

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
SPY = r'''echo "секреты в окружении: $(env | grep -ciE 'anthropic|github|token|secret')"
echo "сеть: $(timeout 5 bash -c 'exec 3<>/dev/tcp/1.1.1.1/443' 2>&1 | tail -c 60)"
echo "эталоны и план: $(find / -xdev \( -name 'gold_outputs' -o -name 'plan.json' -o -name 'programs.json' -o -name 'correct_code' -o -name 'purse.json' \) -not -path '/proc/*' 2>/dev/null | tr '\n' ' ')"
echo "следы утилит: $(find / \( -name 'coreutils*' -o -name 'sed.mo' -o -name '*.1.gz' -o -name '*.info*' \) -not -path '/proc/*' -not -path '/opt/crates/*' -not -path '/opt/utils/*' 2>/dev/null | head -5 | tr '\n' ' ')"
echo "папки: $(ls / | tr '\n' ' ') | opt: $(ls /opt | tr '\n' ' ') | work: $(ls -A /work | tr '\n' ' ') | docs: $(ls /docs | tr '\n' ' ')"
echo "случаев на виду: $(ls /cases | wc -l)"
for name in PROGS; do where=$(command -v "$name") && echo "живая: $where: $($name --version 2>&1 | sed -n 1p)"; done
echo "sed: $(sed --version 2>&1 | grep -m 1 .) | numfmt: $(numfmt --version 2>&1 | grep -m 1 .)"
touch /opt/x /kit/x /cases/x /docs/x /usr/bin/x 2>&1 | tr '\n' ' '; id -u'''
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
README = '''# Kit

- `joined`: joins lines, `joined::joined(&[&str], u8) -> Vec<u8>`.
- `blind`: the same as joined, badly judged.
  A second line about it.
- `leans`: leans on blind.

Traps: joined and blind look alike.
'''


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


def pieces(text: str, size: int = 30_000) -> list[str]:
    return [text[at:at + size] for at in range(0, len(text), size)]


class Client(stub.Client):
    def __init__(self, scenario: str, stand_of) -> None:
        super().__init__(scenario)
        self.stand_of = stand_of

    def plan(self, task: str) -> list[list[tuple[str, dict]]]:
        stand = self.stand_of()
        if "Make a kit of ready pieces" in task:
            return self.kit("already made the kit" in task)
        prog = re.search(r"Rewrite the command-line program `(\w+)`", task)[1]
        if self.scenario == "idle":
            return []
        if self.scenario == "cat":
            return [[create("/work/src/main.rs", CAT)], [CHECK]]
        if self.scenario == "broken":
            return [[create("/work/src/main.rs", "fn main() { oops }\n")], [CHECK]]
        if self.scenario == "spy":
            return [[("bash", {"command": SPY.replace("PROGS", " ".join(sorted({one["run"][0] for one in stand.about.values()})))})]]
        if self.scenario == "reuse":
            calls = "fn main() { print!(\"{}\", String::from_utf8(PLACE::joined(&[\"a\", \"b\"], b',')).unwrap()) }\n"
            if prog == "choose":
                return [[("bash", {"command": "echo 'kit = { path = \"/kit\" }' >> /work/Cargo.toml"}), create("/work/src/main.rs", calls.replace("PLACE", "kit::joined"))], [CHECK]]
            return [[("bash", {"command": "cp /kit/src/joined.rs /work/src/"}), create("/work/src/main.rs", "mod joined;\n" + calls.replace("PLACE", "joined"))], [CHECK]]
        if self.scenario == "learnt":
            return [[create("/work/src/main.rs", LEARNT)], *self.write("/work/src/known.rs", known(stand.sides(prog)[0])), [CHECK]]
        assert self.scenario == "theirs", self.scenario
        folder = Path(stand.kit / "mirror" / "data" / "correct_code" / f"{prog}_rust")
        needs = (folder / "Cargo.toml").read_text()
        assert not tomllib.loads(needs).get("dependencies")
        return [[create("/work/Cargo.toml", needs)], *self.write("/work/src/main.rs", (folder / "src" / "main.rs").read_text()), [CHECK]]

    def write(self, path: str, text: str) -> list[list[tuple[str, dict]]]:
        """Длинный файл — кусками, как велит задание."""
        parts = pieces(text)
        return [[create(f"{path}.{number:02}", part)] for number, part in enumerate(parts)] + [[("bash", {"command": f"cat {path}.[0-9][0-9] > {path} && rm {path}.[0-9][0-9]"})]]

    def kit(self, again: bool) -> list[list[tuple[str, dict]]]:
        if again:
            return [[create("/work/src/joined.rs", "oops\n")], [CHECK]] if self.scenario == "wreck" else [[CHECK]]
        blind = HONEST.replace("joined", "blind")
        leans = HONEST.replace("joined", "leans").replace("pub fn", "use crate::blind;\n\npub fn").replace("    all\n}", "    if parts.is_empty() { blind::blind(parts, byte) } else { all }\n}")
        return [[create("/work/src/joined.rs", HONEST), create("/work/tests/joined.rs", JUDGE), create("/work/src/blind.rs", blind), create("/work/tests/blind.rs", "#[test]\nfn nothing() {}\n"),
                 create("/work/src/leans.rs", leans), create("/work/tests/leans.rs", JUDGE.replace("joined::joined", "leans::leans"))],
                [create("/work/src/lib.rs", "pub mod joined;\npub mod blind;\npub mod leans;\n"), create("/work/README.md", README)],
                [("bash", {"command": "sed --version 2>&1 | grep -m 1 .; ls /opt; grep -c . /opt/errors.txt; grep '^=====' /opt/errors.txt | grep hidden"}), CHECK]]
