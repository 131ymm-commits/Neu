"""Двадцать пять перемен в распаковщике, которых порчи cargo-mutants не дают: данные, типы, настройки, сами проверки, договоры.

Перемена — имя, что произошло, и правки: (файл, было, стало); «было» пустое — файл новый; вместо пары может стоять функция от содержимого.
Вид: спокойная — менять поведение не должна; ломает — программа перестаёт быть верной; судья — слабеют проверки; договор — отстаёт обещание.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

OLDER_LOCK = Path("/opt/older.lock")


@dataclass
class Change:
    name: str
    kind: str
    what: str
    edits: list[tuple]


def flip(data: bytes) -> bytes:
    """Испортить один бит посередине."""
    middle = len(data) // 2
    return data[:middle] + bytes([data[middle] ^ 1]) + data[middle + 1 :]


READER, CRC = "pieces/bits/src/reader.rs", "pieces/crc32/src/crc.rs"
BITS_EXAMPLES = "pieces/bits/tests/examples.rs"
WIDER = (CRC, "pub fn amount(&self) -> u32 {\n        self.amount\n", "pub fn amount(&self) -> u64 {\n        self.amount as u64\n")
REFUSES = """
#[test]
fn refuses_when_data_is_over() {
    let mut r = BitReader::new(&[0xff]);
    assert_eq!(r.bits(9), Err(Short));
    assert_eq!(BitReader::new(&[1]).bytes(2), Err(Short));
}
"""
ONE = "#[test]\nfn not_a_number() {\n"
MORE = '#[test]\nfn one_digit() {\n    assert_eq!(octal(b"7\\0"), Ok(7));\n}\n\n'
SPARE = '[package]\nname = "spare"\nversion.workspace = true\nedition.workspace = true\nlicense.workspace = true\npublish.workspace = true\n'

CHANGES = [
    Change("пояснение", "спокойная", "другие слова в пояснении к функции",
           [(CRC, "/// Сумма целого куска сразу.", "/// Сумма всего куска за один вызов.")]),
    Change("разметка", "спокойная", "функция записана в одну строку",
           [(READER, "-> usize {\n        self.next\n    }", "-> usize { self.next }")]),
    Change("быстрее", "спокойная", "другое тело с тем же смыслом",
           [(CRC, "[((crc ^ b as u32) & 0xff) as usize]", "[(crc as u8 ^ b) as usize]")]),
    Change("слова обещания", "спокойная", "обещание сказано другими словами",
           [("contracts/bits.yaml", "сколько байт начато или прочитано", "число начатых или прочитанных байт")]),
    Change("скорость сборки", "спокойная", "другая степень оптимизации",
           [("Cargo.toml", "opt-level = 1", "opt-level = 3")]),
    Change("ключи компилятора", "спокойная", "сборка без проверки переполнений",
           [(".cargo/config.toml", "", '[build]\nrustflags = ["-Coverflow-checks=off"]\n')]),
    Change("версия пакета", "спокойная", "другая версия чужого пакета, нужного одной проверке",
           [("Cargo.lock", lambda data: OLDER_LOCK.read_bytes())]),
    Change("ещё один пример", "спокойная", "к проверкам добавлена ещё одна, верная",
           [("pieces/tarnum/tests/examples.rs", ONE, MORE + ONE)]),
    Change("проверка переименована", "спокойная", "проверка та же, а в договоре старое имя",
           [("pieces/crc32/tests/examples.rs", "fn check_value()", "fn known_value()")]),

    Change("таблица", "ломает", "число в файле, где одни таблицы",
           [("pieces/inflate/src/codes.rs", "(227, 5), (258, 0)", "(227, 5), (257, 0)")]),
    Change("постоянная", "ломает", "число вне функций, в файле с функциями",
           [("pieces/huffman/src/code.rs", "const LONGEST: usize = 15;", "const LONGEST: usize = 14;")]),
    Change("свойство типа", "ломает", "вид записи больше не копируется сам: у соседа не соберутся проверки",
           [("pieces/tarhead/src/kind.rs", "#[derive(Clone, Copy, Debug, PartialEq, Eq)]\npub enum Kind", "#[derive(Clone, Debug, PartialEq, Eq)]\npub enum Kind")]),
    Change("тип ответа", "ломает", "длина отдаётся широким числом, договор не тронут: свои проверки проходят, у соседа не сходится сумма",
           [WIDER]),
    Change("тип ответа и договор", "ломает", "то же, но новая подпись записана в договор",
           [WIDER, ("contracts/crc32.yaml", "Crc32::amount(&self) -> u32", "Crc32::amount(&self) -> u64"),
            ("items:contracts/Crc32.yaml", "amount() -> u32", "amount() -> u64")]),
    Change("текст программы", "ломает", "подсказка, которая вшивается в программу при сборке",
           [("pieces/targz/usage.txt", "targz x АРХИВ ПАПКА", "targz x ПАПКА АРХИВ")]),
    Change("сценарий сборки", "ломает", "сценарий, который пишет в программу список кусков",
           [("pieces/targz/build.rs", 'pieces.join(" ")', 'pieces.join(", ")')]),
    Change("данные проверки", "ломает", "испорчен архив, на котором проверяется программа",
           [("pieces/targz/tests/data/gnu.tar.gz", flip)]),
    Change("свойство по просьбе соседа", "ломает", "один кусок включил у другого строгую сверку суммы",
           [("pieces/tarwalk/Cargo.toml", "tarhead.workspace = true", 'tarhead = { workspace = true, features = ["strict-sum"] }')]),

    Change("проверка удалена", "судья", "одного примера больше нет",
           [(BITS_EXAMPLES, REFUSES, ""), (BITS_EXAMPLES, "use bits::{BitReader, Short};", "use bits::BitReader;")]),
    Change("проверка пустая", "судья", "пример вызывает функцию, но ответ не смотрит",
           [(BITS_EXAMPLES, "assert_eq!(r.bits(9), Err(Short));", "let _ = r.bits(9);")]),
    Change("проверка пропускается", "судья", "сверка с образцом помечена «не запускать»",
           [("pieces/bits/tests/sample.rs", "#[test]\nfn same_as_sample()", "#[test]\n#[ignore]\nfn same_as_sample()")]),
    Change("проверки выключены настройкой", "судья", "настройка велит не запускать сверку с живыми образцами",
           [(".config/nextest.toml", "[profile.default]\n", '[profile.default]\ndefault-filter = "not test(=same_as_the_original)"\n')]),
    Change("образец слабее", "судья", "сверка с образцом идёт на двадцати числах вместо двадцати тысяч",
           [("pieces/tarnum/tests/sample.rs", "0..20_000", "0..20"), ("pieces/tarnum/tests/sample.rs", "read > 5_000", "read > 0")]),

    Change("новая опора молча", "договор", "кусок встал на ещё один, в договоре этого нет",
           [("pieces/gzip/Cargo.toml", "crc32.workspace = true", "bits.workspace = true\ncrc32.workspace = true"),
            ("Cargo.lock", 'name = "gzip"\nversion = "0.1.0"\ndependencies = [\n', 'name = "gzip"\nversion = "0.1.0"\ndependencies = [\n "bits",\n'),
            ("pieces/gzip/src/header.rs", "    let pair = data.get(at..at + 2).ok_or(BadGzip::Short)?;\n    Ok(u16::from_le_bytes([pair[0], pair[1]]))\n",
             "    let rest = data.get(at..).ok_or(BadGzip::Short)?;\n    bits::BitReader::new(rest).bits(16).map(|n| n as u16).map_err(|_| BadGzip::Short)\n")]),
    Change("кусок без договора", "договор", "в программе появился кусок, о котором никто ничего не обещал",
           [("pieces/spare/Cargo.toml", "", SPARE), ("pieces/spare/src/lib.rs", "", "pub fn twice(n: u32) -> u32 {\n    n * 2\n}\n"),
            ("Cargo.lock", '[[package]]\nname = "tar"\n', '[[package]]\nname = "spare"\nversion = "0.1.0"\n\n[[package]]\nname = "tar"\n')]),
]


def make(change: Change, program: Path, items: Path) -> None:
    """Внести перемену; `items:` перед путём — в папке договоров по определениям."""
    for place, *how in change.edits:
        path = items / place.removeprefix("items:") if place.startswith("items:") else program / place
        if len(how) == 1:
            path.write_bytes(how[0](path.read_bytes()))
        elif not how[0]:
            path.parent.mkdir(parents=True, exist_ok=True)
            assert not path.exists(), path
            path.write_text(how[1])
        else:
            text = path.read_text()
            assert text.count(how[0]) == 1, (change.name, place, text.count(how[0]))
            path.write_text(text.replace(*how))
