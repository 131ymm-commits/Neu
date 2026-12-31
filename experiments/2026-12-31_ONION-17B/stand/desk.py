"""Коробка, в которой пишут программу: без сети, без ключа, корень только для чтения. Исполнители команд и правок — из стенда ONION-01."""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / "2026-12-25_ONION-01" / "bench"
sys.path.insert(0, str(OLD))
from box import Docker, _run  # noqa: E402

SECONDS = 180


class Writer(Docker):
    """hidden — чего в этой коробке нет: программы, которую пишут, и её близнецов. На их месте absent.sh, а у переваривающего — BusyBox, чтобы оболочка работала."""

    def open(self, work: Path, build: Path, read: dict[str, Path], hidden: list[str], stand_in: Path = HERE / "absent.sh", image: str = "work17b", cpus: int = 2) -> str:
        name = "onion17b-" + uuid.uuid4().hex[:12]
        mounts = [(work, "/work", "rw"), (build, "/build", "rw"), (OLD / "inside", "/opt/bench", "ro")]
        mounts += [(folder, place, "ro") for place, folder in read.items()]
        mounts += [(stand_in, f"/usr/bin/{prog}", "ro") for prog in hidden]
        flags = ["--network", "none", "--memory", "3500m", "--cpus", str(cpus), "--pids-limit", "512", "--read-only", "--tmpfs", "/tmp:exec,size=1g,mode=1777",
                 "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", f"{os.getuid()}:{os.getgid()}"]
        env = {"HOME": "/tmp", "CARGO_HOME": "/tmp/cargo", "CARGO_TARGET_DIR": "/build", "CARGO_NET_OFFLINE": "true", "CARGO_TERM_COLOR": "never", "LC_ALL": "C", "TERM": "dumb"}
        for source, place, mode in mounts:
            flags += ["-v", f"{Path(source).resolve()}:{place}:{mode}"]
        for key, value in env.items():
            flags += ["-e", f"{key}={value}"]
        done = _run(["docker", "run", "-d", "--rm", "--init", "--name", name, *flags, "-w", "/work", image, "sleep", "14400"])
        if done.returncode:
            raise RuntimeError("коробка не открылась: " + done.stderr.decode()[-500:])
        return name
