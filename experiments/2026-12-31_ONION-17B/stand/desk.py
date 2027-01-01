"""Коробка, в которой пишут программу: без сети, без ключа, корень только для чтения. Исполнители команд и правок — из стенда ONION-01."""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / "2026-12-25_ONION-01" / "bench"
sys.path[:0] = [str(HERE), str(OLD)]          # сначала свои: в старом стенде есть файлы с теми же именами (total.py)
from box import Docker, _run  # noqa: E402

SECONDS = 180


class Writer(Docker):
    """hidden — файлы живых программ, которых в этой коробке нет: той, что пишут. На их месте absent.sh."""

    def open(self, work: Path, build: Path, read: dict[str, Path], hidden: list[str], image: str = "work17m", cpus: int = 2, memory: str = "3500m") -> str:
        name = "onion17b-" + uuid.uuid4().hex[:12]
        mounts = [(work, "/work", "rw"), (build, "/build", "rw"), (OLD / "inside", "/opt/bench", "ro")]
        mounts += [(folder, place, "ro") for place, folder in read.items()]
        mounts += [(HERE / "absent.sh", path, "ro") for path in hidden]
        flags = ["--network", "none", "--memory", memory, "--cpus", str(cpus), "--pids-limit", "512", "--read-only", "--tmpfs", "/tmp:exec,size=1g,mode=1777",
                 "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", f"{os.getuid()}:{os.getgid()}"]
        env = {"HOME": "/tmp", "CARGO_HOME": "/tmp/cargo", "CARGO_TARGET_DIR": "/build", "CARGO_NET_OFFLINE": "true", "CARGO_TERM_COLOR": "never", "LANG": "C.UTF-8", "TERM": "dumb"}
        for source, place, mode in mounts:
            flags += ["-v", f"{Path(source).resolve()}:{place}:{mode}"]
        for key, value in env.items():
            flags += ["-e", f"{key}={value}"]
        done = _run(["docker", "run", "-d", "--rm", "--init", "--name", name, *flags, "-w", "/work", image, "sleep", "14400"])
        if done.returncode:
            raise RuntimeError("коробка не открылась: " + done.stderr.decode()[-500:])
        return name
