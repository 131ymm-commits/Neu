"""Архивы .tar.gz, которые люди раздают: скачать по правилу, записанному до скачивания. real_fetch.py СВЯЗИ.json ПАПКА СПИСОК.json [ПО_СКОЛЬКУ]

Rust — самые скачиваемые пакеты; Python и npm — известные имена, список составлен по памяти; GitHub — десять программ из части Г;
Ubuntu — случайные исходники из main, сид 17: там лежат архивы разных лет и разных авторов.
Если список уже есть, берутся те же адреса, и каждая сумма обязана сойтись.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import random
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BIG = 20_000_000  # байт; больше не берём
PYTHON = """requests urllib3 certifi idna numpy pandas click flask jinja2 markupsafe django pytest pluggy packaging setuptools wheel six attrs pyyaml rich
tqdm pillow cryptography cffi pycparser sqlalchemy pydantic fastapi starlette httpx aiohttp scipy matplotlib psutil lxml redis boto3 docutils pygments black""".split()
NPM = """react react-dom lodash express typescript webpack axios chalk commander debug semver moment uuid vue jquery eslint prettier next rollup vite
babel-core glob minimist yargs async rxjs ws dotenv underscore bluebird jest mocha chai left-pad is-odd rimraf mkdirp tar tslib zod""".split()
GITHUB = """tokio-rs/tokio tokio-rs/axum BurntSushi/ripgrep nextest-rs/nextest astral-sh/uv astral-sh/ruff bytecodealliance/wasmtime
rust-lang/cargo rust-lang/rust-analyzer denoland/deno""".split()
UBUNTU = "http://archive.ubuntu.com/ubuntu/"


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "archive-check"}), timeout=60) as answer:
        return answer.read(BIG * 4)


def rust(many: int) -> list[tuple[str, str]]:
    found = json.loads(get(f"https://crates.io/api/v1/crates?sort=downloads&per_page={many}"))["crates"]
    return [(one["id"], f"https://static.crates.io/crates/{one['id']}/{one['id']}-{one['max_stable_version'] or one['max_version']}.crate") for one in found]


def python(name: str) -> str | None:
    return next((one["url"] for one in json.loads(get(f"https://pypi.org/pypi/{name}/json"))["urls"] if one["filename"].endswith(".tar.gz")), None)


def npm(name: str) -> str:
    return json.loads(get(f"https://registry.npmjs.org/{name}/latest"))["dist"]["tarball"]


def ubuntu(many: int) -> list[tuple[str, str]]:
    found = []
    for about in gzip.decompress(get(UBUNTU + "dists/noble/main/source/Sources.gz")).decode().split("\n\n"):
        place = re.search(r"^Directory: (.+)$", about, re.M)
        for size, name in set(re.findall(r"^ [0-9a-f]{32} (\d+) (\S+\.orig\.tar\.gz)$", about, re.M)):
            if int(size) <= 5_000_000:
                found.append((name.removesuffix(".orig.tar.gz"), f"{UBUNTU}{place[1]}/{name}"))
    return random.Random(17).sample(sorted(set(found)), many)


def main() -> None:
    edges, folder, told = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), Path(sys.argv[3])
    many = int(sys.argv[4]) if len(sys.argv) > 4 else 50

    def fetch(source: str, name: str, url) -> dict:
        try:
            link = url() if callable(url) else url
            data = get(link) if link else b""
        except OSError as error:
            return {"откуда": source, "имя": name, "не скачалось": str(error)[:200]}
        if not link or len(data) > BIG or data[:2] != b"\x1f\x8b":
            return {"откуда": source, "имя": name, "не взят": "нет .tar.gz" if not link else f"{len(data)} байт"}
        file = f"{source}-{name.replace('/', '_')}.arc"
        (folder / file).write_bytes(data)
        return {"откуда": source, "имя": name, "адрес": link, "байт": len(data), "sha256": hashlib.sha256(data).hexdigest(), "файл": file}

    if told.exists():
        before = [row for row in json.loads(told.read_text()) if "файл" in row]
        with ThreadPoolExecutor(8) as pool:
            now = list(pool.map(lambda row: fetch(row["откуда"], row["имя"], row["адрес"]), before))
        other = [row["имя"] for row, again in zip(before, now) if row != again]
        print("тот же список:", len(before), "| сумма другая или не скачалось:", other)
        raise SystemExit(bool(other))
    asked = [("rust", *one) for one in rust(many)] + [("ubuntu", *one) for one in ubuntu(many)]
    asked += [("python", name, lambda name=name: python(name)) for name in PYTHON[:many]] + [("npm", name, lambda name=name: npm(name)) for name in NPM[:many]]
    asked += [("github", name, f"https://codeload.github.com/{name}/tar.gz/{edges[name.split('/')[1]]['ревизия']}") for name in GITHUB[:many]]
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(lambda one: fetch(*one), asked))
    told.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print("спрошено", len(rows), "скачано", sum("файл" in row for row in rows), "нет:", [(row["откуда"], row["имя"], row.get("не взят") or row.get("не скачалось")) for row in rows if "файл" not in row])


if __name__ == "__main__":
    main()
