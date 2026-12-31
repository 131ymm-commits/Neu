"""Стенд на самой программе: сколько в ней порч и сколько времени уходит на подготовку. Порчи не вносятся."""
from pathlib import Path

from mutants import listed
from situations import signatures
from stand import RUN, Stand

stand = Stand(Path("/w"), RUN / "contracts_items", Path("/scratch"))
print("подготовка, с:", stand.prepare())
print("строк в подписях:", {piece: text.count("\n") for piece, text in signatures(stand).items()})
print("проверок:", len(stand.checks), "| порч:", len(listed(stand)))
print("что повторил бы каждый, если ничего не менялось:", {who: (len(a["checks"]), a["seconds"]) for who, a in stand.ask().items()})
