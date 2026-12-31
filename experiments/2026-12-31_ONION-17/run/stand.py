"""Стенд ONION-17: рабочая копия программы, полный прогон её проверок и ответы инструментов «что перепроверить»."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import yaml

from checks import check_name, ended, piece_of, report

RUN = Path(__file__).resolve().parent
STATE = (".hashloom", ".assay", "assay.json")  # что инструменты помнят между запусками
os.environ["CARGO_NET_OFFLINE"] = "true"


def sh(*args: str, cwd: Path, timeout: float = 900) -> subprocess.CompletedProcess:
    return subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout)


def must(run: subprocess.CompletedProcess) -> str:
    if run.returncode:
        raise SystemExit(f"не вышло: {' '.join(run.args)}\n{run.stdout[-3000:]}\n{run.stderr[-3000:]}")
    return run.stdout


class Stand:
    def __init__(self, program: Path, items: Path, place: Path):
        self.home = place / "program"
        self.items = place / "items"  # договоры по образцу Go живут отдельно: у hashloom один корень — одна папка договоров
        shutil.copytree(program, self.home, ignore=shutil.ignore_patterns("target", ".hashloom", ".assay"))
        (self.home / ".gitignore").write_text("target\n.hashloom\n.assay\nassay.json\n__pycache__\n")
        git = ("git", "-c", "user.name=neu", "-c", "user.email=neu@localhost")
        for args in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "как было")):
            must(sh(*git, *args, cwd=self.home))
        self.items.mkdir()
        self.items_from = items
        shutil.copytree(items, self.items / "contracts")
        for name in ("pieces", "Cargo.lock"):
            (self.items / name).symlink_to(self.home / name)
        self.pieces = sorted(path.name for path in (self.home / "pieces").iterdir())
        self.saved = place / "saved"

    # ---- полный прогон

    def truth(self) -> dict[str, bool] | None:
        """Прошла ли каждая проверка программы; None — программа не собирается."""
        report(self.home).unlink(missing_ok=True)
        self.said = sh("cargo", "nextest", "run", "--color", "never", cwd=self.home)
        ends = ended(self.home)
        if ends is None:
            return None
        self.seconds = {name: seconds for name, (_, seconds) in ends.items()}
        return {name: good for name, (good, _) in ends.items()}

    # ---- подготовка: каждый инструмент видит исправную программу

    def prepare(self) -> dict:
        spent = {}

        def step(name: str, act) -> None:
            start = time.time()
            act()
            spent[name] = round(time.time() - start, 2)

        self.checks = self.truth()
        if not self.checks or not all(self.checks.values()):
            raise SystemExit("исправная программа не проходит проверки:\n" + self.said.stderr[-6000:])
        spent["всё подряд"] = sum(self.seconds.values())
        step("rdeps", self._learn_rdeps)
        step("affected", lambda: must(sh("cargo", "affected", "collect", cwd=self.home)))
        step("assay", self._learn_assay)
        for mode, root in (("items", self.items), ("pieces", self.home)):
            step("hashloom " + mode, lambda: self._learn_hashloom(mode, root))
        for root in (self.home, self.items):
            for name in STATE:
                if (root / name).exists():
                    copy(root / name, self.saved / root.name / name)
        return spent

    def _learn_rdeps(self) -> None:
        self.rdeps = {piece: self.listed(f"rdeps(={piece})") for piece in self.pieces}

    def listed(self, filterset: str) -> set[str]:
        run = sh("cargo", "nextest", "list", "--message-format", "json", "-E", filterset, cwd=self.home)
        suites = json.loads(must(run))["rust-suites"]
        return {f"{suite} {name}" for suite, about in suites.items() for name, case in about["testcases"].items()
                if case["filter-match"]["status"] == "matches"}

    def _learn_assay(self) -> None:
        must(sh("assay", "init", "--depth", "3", cwd=self.home))
        modules = json.loads((self.home / "assay.json").read_text())["modules"]
        for piece in self.pieces:
            own = [name for name in modules if name == f"pieces/{piece}" or name.startswith(f"pieces/{piece}/")]
            if not self.attest(piece, own):
                raise SystemExit(f"Assay: проверки {piece} не прошли на исправной программе")

    def attest(self, piece: str, modules: list[str]) -> bool:
        """Прогнать проверки куска и записать свидетельство Assay; второй участник его принимает."""
        run = sh("assay", "attest", "tests-pass", "--subject", ",".join(modules), "--run", f"cargo test --offline -p {piece}", "--as", "doer", cwd=self.home)
        if run.returncode == 0:
            must(sh("assay", "review", run.stdout.partition(":")[0], "accept", "--as", "reviewer", cwd=self.home))
        return run.returncode == 0

    def stale(self) -> dict[str, list[str]]:
        """Куски, свидетельства которых устарели, и их модули."""
        must(sh("assay", "index", "--quiet", cwd=self.home))
        claims = json.loads(must(sh("assay", "claims", "--json", cwd=self.home)))
        return {Path(claim["subjects"][0]).parts[1]: claim["subjects"] for claim in claims if not claim["fresh"]}

    def _learn_hashloom(self, mode: str, root: Path) -> None:
        must(self.hashloom(mode, "init"))
        said = json.loads(must(self.hashloom(mode, "index")))
        if said["indexed"] != len(list((root / "contracts").glob("*.yaml"))):
            raise SystemExit(f"не все договоры прочитаны: {said}")
        must(self.hashloom(mode, "verify", *self.contracts(root)))

    def hashloom(self, mode: str, *args: str) -> subprocess.CompletedProcess:
        return sh("python3", "-B", RUN / "rust_adapter.py", mode, *args, cwd=self.items if mode == "items" else self.home)

    def contracts(self, root: Path) -> list[str]:
        return sorted(path.stem for path in (root / "contracts").glob("*.yaml"))

    # ---- порча и возврат

    def changed(self) -> list[str]:
        lines = must(sh("git", "status", "--porcelain", "--untracked-files=all", cwd=self.home)).splitlines()
        return [line[3:].strip('"') for line in lines]

    def reset(self) -> None:
        must(sh("git", "checkout", "-q", "--", ".", cwd=self.home))
        must(sh("git", "clean", "-fdq", cwd=self.home))
        shutil.copytree(self.items_from, self.items / "contracts", dirs_exist_ok=True)
        for root in (self.home, self.items):
            for name in STATE:
                if (root / name).exists():
                    drop(root / name)
                if (self.saved / root.name / name).exists():
                    copy(self.saved / root.name / name, root / name)

    # ---- ответы: какие проверки инструмент считает нужным повторить (без самого повтора)

    def ask(self) -> dict[str, dict]:
        answers = {}
        for name in ("rdeps", "affected", "impact", "assay", "items", "pieces"):
            start = time.time()
            checks = getattr(self, "_ask_" + name)()
            answers[name] = {"checks": sorted(checks), "seconds": round(time.time() - start, 2)}
        return answers

    def _of_pieces(self, pieces: set[str]) -> set[str]:
        return {check for check in self.checks if piece_of(check) in pieces}

    def touched(self) -> set[str] | None:
        """Куски, в которых что-то изменилось; None — правка вне кусков, проверять надо всё."""
        found = set()
        for path in self.changed():
            place = Path(path).parts
            if place[0] == "contracts":
                continue
            if place[0] != "pieces" or place[1] not in self.rdeps:
                return None
            found.add(place[1])
        return found

    def _ask_rdeps(self) -> set[str]:
        pieces = self.touched()
        return set(self.checks) if pieces is None else {check for piece in pieces for check in self.rdeps[piece]}

    def _ask_affected(self) -> set[str]:
        report = self.home / "target/affected.json"
        run = sh("cargo", "affected", "status", "--report-json", report, "--report-detail", "full", cwd=self.home)
        must(run)
        tests = json.loads(report.read_text())["selection"]["selected_tests"]
        return set(self.checks) if tests is None else {f"{t['binary_id']} {t['test_name']}" for t in tests}

    def impact(self) -> str:
        """Выражение для nextest; пустое — повторять нечего."""
        return must(sh("cargo", "impact", "--test", cwd=self.home)).strip()

    def _ask_impact(self) -> set[str]:
        names = re.findall(r"test\((\w+)\)", self.impact())
        return {check for check in self.checks if any(name in check.partition(" ")[2] for name in names)}

    def _ask_assay(self) -> set[str]:
        return self._of_pieces(set(self.stale()))

    def _ask_items(self) -> set[str]:
        return {check_name(node) for name in self._dirty("items") for node in self.promise(self.items, name).get("tests", [])}

    def _ask_pieces(self) -> set[str]:
        return self._of_pieces(set(self._dirty("pieces")))

    def _dirty(self, mode: str) -> list[str]:
        must(self.hashloom(mode, "index"))
        return json.loads(must(self.hashloom(mode, "status")))["dirty"]

    def promise(self, root: Path, name: str) -> dict:
        return yaml.safe_load((root / "contracts" / f"{name}.yaml").read_text())


def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(source, target, dirs_exist_ok=True)
    else:
        shutil.copy2(source, target)


def drop(path: Path) -> None:
    shutil.rmtree(path) if path.is_dir() else path.unlink()
