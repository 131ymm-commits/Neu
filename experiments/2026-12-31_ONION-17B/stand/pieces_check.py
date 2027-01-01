"""Счётчик кусков (bench.joined и bench.taken): случаи, где ответ известен заранее, и все программы проб без базы — на них он обязан молчать. Ни докера, ни моделей; код 1, если что-то не сошлось."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402

OUT = HERE.parents[2] / "gha_out"
KIT = OUT / "onion17b_digest" / "base" / "kit"
wrong = []


def must(files: dict[str, str], used: list[str], idle: list[str], what: str) -> None:
    with tempfile.TemporaryDirectory(prefix="onion17b-") as held:
        for name, text in files.items():
            path = Path(held, "src", name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        seen = count(Path(held))
    good = (sorted(seen[0]), seen[1]) == (used, idle)
    print("сошлось " if good else "НЕ СОШЛОСЬ", what, "" if good else seen, flush=True)
    if not good:
        wrong.append(what)


def count(work: Path) -> tuple[dict[str, str], list[str]]:
    return bench.taken({str(path.relative_to(work / "src")): path.read_text(errors="replace") for path in bench.joined(work)}, KIT)


def main() -> None:
    json, args, diag, sysio = ((KIT / "src" / f"{name}.rs").read_text() for name in ("json", "args", "diag", "sysio"))
    little = "\n".join([line for line in args.splitlines() if len(line.strip()) > 12 and not line.strip().startswith("//")][:10])
    must({"main.rs": "fn main() {}\n", "json.rs": json}, [], [], "скопирован, но не подключён")
    must({"main.rs": "mod json;\nfn main() {}\n", "json.rs": json}, [], ["json"], "подключён, но не позван")
    must({"main.rs": "mod json;\n/// json::parse(\"1\")\n// use json::parse;\nfn main() {}\n", "json.rs": json}, [], ["json"], "позван только в примечании")
    must({"main.rs": "#[allow(dead_code)]\nmod json;\nfn main() { json::parse(\"1\"); }\n", "json.rs": json}, ["json"], [], "подключён и позван")
    must({"main.rs": "mod json;\nuse json::parse;\nfn main() { parse(\"1\"); }\n", "json.rs": json}, ["json"], [], "позван через use")
    must({"main.rs": "mod json;\nmod args;\nuse crate::{args, json::Value};\nfn main() {}\n", "json.rs": json, "args.rs": args}, ["args", "json"], [], "позваны одним use")
    must({"main.rs": "mod args;\nuse std::env::args;\nfn main() { for a in args() {} std::env::args(); }\n", "args.rs": args}, [], ["args"], "std::env::args — не кусок args")
    must({"main.rs": "mod args;\nuse std::{env::args, io};\nfn main() {}\n", "args.rs": args}, [], ["args"], "use std::{env::args} — не кусок args")
    must({"main.rs": "mod args;\nuse args::parse;\nfn main() { parse(); }\n", "args.rs": little}, ["args"], [], "от куска осталось десять строк, но его зовут")
    must({"main.rs": "mod args;\nfn main() { args::parse(); }\n", "args.rs": "pub fn parse() {\n    println!(\"свой разбор\");\n}\n"}, [], [], "однофамилец, написанный руками")
    must({"main.rs": "mod cli;\nfn main() { cli::parse(); }\n", "cli.rs": args}, ["args"], [], "переименован и позван")
    must({"main.rs": "mod cli;\nfn main() {}\n", "cli.rs": args}, [], ["args"], "переименован и не позван")
    must({"main.rs": json + "fn main() {}\n"}, ["json"], [], "вклеен в главный файл")
    must({"main.rs": "mod base;\nfn main() { base::json::parse(\"1\"); base::diag::LineMap::new(b\"\"); }\n", "base/mod.rs": "pub mod json;\npub(crate) mod diag;\n", "base/json.rs": json, "base/diag.rs": diag}, ["diag", "json"], [], "в папке с mod.rs")
    must({"main.rs": "mod base;\nfn main() { base::go() }\n", "base.rs": "pub mod json;\nuse json::parse;\npub fn go() { parse(\"1\"); }\n", "base/json.rs": json}, ["json"], [], "в папке рядом с base.rs, зовёт base.rs")
    must({"lib.rs": "pub mod json;\n", "main.rs": "fn main() { prog::json::go() }\n", "json.rs": json}, ["json"], [], "через lib.rs")
    must({"main.rs": "use kit::json;\nfn main() {}\n"}, ["json"], [], "позван из базы")
    must({"main.rs": "use kit as k;\nfn main() { k::json::parse(\"1\"); k::args::parse(\"\", &[]); }\n"}, ["args", "json"], [], "позваны из базы под другим именем")
    must({"main.rs": "mod json;\nmod sysio;\nfn main() {}\n", "json.rs": json + "\nuse crate::sysio;\n", "sysio.rs": sysio}, [], ["json", "sysio"], "кусок зовёт только кусок, которого не зовёт никто")
    must({"main.rs": "mod json;\nmod sysio;\nfn main() { json::parse(\"1\"); }\n", "json.rs": json + "\nuse crate::sysio;\n", "sysio.rs": sysio}, ["json", "sysio"], [], "кусок позван куском, который в деле")
    must({"main.rs": "mod a;\nfn main() {}\n", "a.rs": "mod a;\n"}, [], [], "подключение по кругу не зацикливает")
    must({"json.rs": json}, [], [], "главного файла нет")
    linked = '#[allow(dead_code)]\n#[path = "/kit/src/json.rs"]\n#[rustfmt::skip]\npub(crate) mod '
    must({"main.rs": linked + "json;\nfn main() { json::parse(\"1\"); }\n"}, ["json"], [], "подключён прямо из папки базы и позван")
    must({"main.rs": linked + "tree;\nmod a;\nfn main() {}\n", "a.rs": "use crate::tree;\n"}, ["json"], [], "то же под другим именем, зовёт другой файл")
    must({"main.rs": linked + "json;\nfn main() {}\n"}, [], ["json"], "подключён прямо из папки базы, но не позван")
    must({"main.rs": 'include!("/kit/src/args.rs");\nfn main() { parse(); }\n// include!("/kit/src/json.rs");\n'}, ["args"], [], "вклеен из папки базы")

    must({"main.rs": '/* include!("/kit/src/json.rs"); */\n/*\n#[path = "/kit/src/args.rs"]\nmod args;\n*/\nfn main() { args::parse(); }\n'}, [], [], "то же в примечании между /* и */")
    must({"main.rs": '#[path = "/kit/src/lib.rs"]\nmod lib2;\n#[path = "kit/src/own.rs"]\nmod own;\nfn main() { lib2::go(); own::go(); }\n', "kit/src/own.rs": "pub fn go() {}\n"}, [], [], "ни список кусков lib.rs, ни своя папка kit/src — не куски")
    must({"main.rs": '#[path = "pieces/args.rs"]\nmod args;\nfn main() { args::parse(); }\n', "pieces/args.rs": args}, ["args"], [], "копия в своей папке, подключена через path")
    must({"main.rs": "mod pieces {\n    #[allow(dead_code)]\n    pub mod args;\n    pub mod diag;\n}\nfn main() { pieces::args::parse(); }\n", "pieces/args.rs": args, "pieces/diag.rs": diag}, ["args"], ["diag"], "копии в папке, подключены внутри mod { }")
    must({"main.rs": '#[path = "../../outside.rs"]\nmod args;\n#[path = "a\0b.rs"]\nmod b;\nfn main() {}\n'}, [], [], "дорога наружу и негодное имя не роняют")

    plain = [run / "program" for name in ("onion17b_pilot", "onion17b_pilot2", "onion17b_pilot3", "onion17b_pilot2b") for run in sorted((OUT / name / "runs").glob("*-*-*")) if (run / "program").is_dir()]
    loud = {str(work.relative_to(OUT)): seen for work in plain if (seen := count(work)) != ({}, [])}
    print("сошлось " if len(plain) == 32 and not loud else "НЕ СОШЛОСЬ", f"программ проб {len(plain)}, кусков в них нет: {loud or 'молчит'}")
    sys.exit(bool(wrong or loud or len(plain) != 32))


if __name__ == "__main__":
    main()
