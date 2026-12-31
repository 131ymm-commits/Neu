"""Архивы, на которых видно, изменилось ли поведение всей программы, и сравнение с настоящими программами."""
from __future__ import annotations

from pathlib import Path


class Corpus:
    def __init__(self, folder: Path, program: Path):
        raise NotImplementedError
