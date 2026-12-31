"""Rust для hashloom 0.6.0: два переходника.

items   — по образцу их переходника Go: договор на одно определение, соседний код в том же файле не виден.
pieces  — договор на кусок целиком: все файлы пакета, тела прямых опор, настройки сборки, замок на проверках.

Запуск вместо hashloom: rust_adapter.py items|pieces <слова командной строки hashloom>
"""
from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import yaml
from hashloom import api, cli, indexer, langs, verify
from hashloom.errors import HashloomError
from hashloom.langs.deps import dep_suffix

from checks import check_name, ended, piece_of, report
from rust_pieces import Program, fingerprint
from rust_source import definition, digest


@lru_cache
def rustc() -> str:
    return subprocess.run(["rustc", "-vV"], capture_output=True, text=True, check=True).stdout


def nextest(program: Path, *args: str, timeout: float) -> tuple[int, str]:
    command = ["cargo", "nextest", "run", "--offline", "--color", "never", *args]
    run = subprocess.Popen(command, cwd=program, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        said = run.communicate(timeout=timeout)[1]
    except subprocess.TimeoutExpired:
        os.killpg(run.pid, signal.SIGKILL)  # вместе с самой проверкой, а не только с cargo
        run.communicate()
        raise HashloomError("tests_failed_to_run", f"проверки не закончились за {timeout} с")
    return run.returncode, said


class Items:
    def resolve_toolchain(self, root: Path, override: str | None = None) -> str:
        return "cargo"

    def toolchain_identity(self, root: Path, override: str | None = None) -> str:
        return rustc().splitlines()[0] + dep_suffix(root, ("Cargo.lock",))

    def impl_hash(self, root: Path, impl: str, contract: str | None = None) -> str:
        path, _, name = impl.partition("::")
        source = self.impl_source(root, impl)
        found = source and definition(source, name)
        if not found:
            raise HashloomError("impl_not_found", f"нет '{name}' в {path}", contract=contract)
        return digest(found)

    def impl_source(self, root: Path, impl: str) -> str | None:
        path = root / impl.partition("::")[0]
        return path.read_text() if path.is_file() else None

    def test_source_hash(self, root: Path, node_ids: list[str]) -> str:
        parts = []
        for node in sorted(node_ids):
            try:
                parts.append(f"{node}={self.impl_hash(root, node)}")
            except HashloomError:
                parts.append(f"{node}=id")
        return digest(parts)

    def asked(self, program: Path, piece: str, checks: set[str]) -> list[str]:
        """Какие проверки запускать: ровно те, что названы в договоре."""
        pairs = [check.split(" ") for check in sorted(checks)]
        return ["-E", " + ".join(f"(binary_id(={suite}) & test(={name}))" for suite, name in pairs)]

    def run_tests(self, root: Path, node_ids: list[str], toolchain: str, timeout: float) -> tuple[bool, str]:
        program = (root / "pieces").resolve().parent  # договоры могут лежать отдельно от программы
        listed = {check_name(node) for node in node_ids}
        report(program).unlink(missing_ok=True)
        piece = piece_of(min(listed))
        code, said = nextest(program, "-p", piece, *self.asked(program, piece, listed), timeout=timeout)
        ends = ended(program)
        if ends is None:
            errors = " ".join(line for line in said.splitlines() if "error" in line)
            raise HashloomError("tests_failed_to_run", errors[:300] or f"nextest закончился с кодом {code}")
        if listed != set(ends):
            raise HashloomError("other_checks", f"в договоре и в программе разные проверки: {sorted(listed ^ set(ends))}")
        return all(good for good, _ in ends.values()), " ".join(sorted(name for name, (good, _) in ends.items() if not good))


class Pieces(Items):
    def toolchain_identity(self, root: Path, override: str | None = None) -> str:
        settings = [root / name for name in ("Cargo.toml", "Cargo.lock", ".cargo/config.toml", ".config/nextest.toml")]
        return digest([rustc(), *(fingerprint(path) for path in settings if path.is_file())])

    def impl_hash(self, root: Path, impl: str, contract: str | None = None) -> str:
        piece, program = contract, Program(root)
        promise = yaml.safe_load((root / "contracts" / f"{piece}.yaml").read_text())
        needs = program.stands_on(piece)
        if sorted(promise.get("deps", [])) != needs:
            raise HashloomError("wrong_deps", f"в договоре опоры {promise.get('deps', [])}, в Cargo.toml — {needs}", contract=piece)
        self.check_locks(program, piece, promise)
        bodies = [part for name in [piece, *needs] for part in [name, *program.files(name, checks=False)]]
        return digest([*bodies, *program.features(piece)])

    def check_locks(self, program: Program, piece: str, promise: dict) -> None:
        """Образец — часть обещания, остальные проверки — судья. Изменить их молча нельзя."""
        for path, lock in program.sample_locks(piece):
            if {"in": path, "out": lock} not in promise.get("examples", []):
                raise HashloomError("sample_changed", f"образец {path} не тот, что в договоре: это другое обещание", contract=piece)
        if not any(program.judge_lock(piece) in line for line in promise.get("invariants", [])):
            raise HashloomError("judge_changed", "проверки изменились: пересчитайте, сколько порч они ловят", contract=piece)

    def test_source_hash(self, root: Path, node_ids: list[str]) -> str:
        piece = Path(node_ids[0]).parts[1]
        return digest([*sorted(node_ids), *Program(root).files(piece, checks=True)])

    def asked(self, program: Path, piece: str, checks: set[str]) -> list[str]:
        """Все проверки куска, и собран он так, как его просят собрать соседи: сам по себе он был бы другим."""
        features = Program(program).features(piece)
        return ["--features", ",".join(features)] if features else []


def main() -> int:
    mode, *args = sys.argv[1:]
    adapter = {"items": Items, "pieces": Pieces}[mode]()
    for module in (langs, api, indexer, verify):
        module.adapter_for = lambda impl: adapter
    if mode == "pieces":
        lost = [piece for piece in Program(Path.cwd()).cargo if not Path(f"contracts/{piece}.yaml").is_file()]
        if lost:
            print(f"куски без договора: {' '.join(lost)}", file=sys.stderr)
            return 1
        # их status помнит отпечаток по дате одного файла, а у куска файлов много
        api.cached_impl_hash = lambda root, store, impl, contract=None: adapter.impl_hash(root, impl, contract=contract)
    return cli.main(args)


if __name__ == "__main__":
    sys.exit(main())
