"""Судья на раннере: прогнать программу по случаям в коробке — без сети, без утилит GNU, от обычного пользователя."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import table

HERE = Path(__file__).resolve().parent
WHOLE = 240  # секунд на все случаи: программа, которая виснет на каждом, не держит стенд час; неспрошенные случаи — опоздавшие
BOX = ["docker", "run", "--rm", "--init", "--network", "none", "--user", "1000:1000", "--read-only", "--tmpfs", "/tmp:exec,mode=1777,size=500m",
       "--memory", "2g", "--pids-limit", "512", "--cap-drop", "ALL", "--security-opt", "no-new-privileges"]


def ask(folder: Path, program: str, cases: list[dict], whole: int = WHOLE) -> dict[str, dict]:
    """folder — папка на раннере, program — путь в ней; {} в пути заменяется именем утилиты. Ответ — что вышло на каждом случае."""
    with tempfile.TemporaryDirectory() as place:
        job = Path(place, "job.json")
        job.write_text(json.dumps({"program": f"/prog/{program}", "whole": whole, "cases": [table.bare(case) for case in cases]}))
        Path(place).chmod(0o777)
        job.chmod(0o644)
        subprocess.run([*BOX, "-v", f"{Path(folder).resolve()}:/prog:ro", "-v", f"{HERE}:/judge:ro", "-v", f"{place}:/job",
                        "judge17b", "python3", "-I", "/judge/run_table.py", "/job/job.json", "/job/out.json"], check=True)
        return {row["key"]: row for row in json.loads(Path(place, "out.json").read_text())}
