"""Стенд на самой программе: сколько в ней порч, сколько времени уходит на подготовку, срабатывают ли подсказки cargo-affected. Порчи не вносятся."""
from collections import Counter
from pathlib import Path

from checks import piece_of
from mutants import listed
from situations import signatures
from stand import RUN, Stand

stand = Stand(Path("/w"), RUN / "contracts_items", Path("/scratch"))
print("подготовка, с:", stand.prepare())
print("строк в подписях:", {piece: text.count("\n") for piece, text in signatures(stand).items()})
print("проверок:", len(stand.checks), "| порч:", len(listed(stand)))
print("что повторил бы каждый, если ничего не менялось:", {who: (len(a["checks"]), a["seconds"]) for who, a in stand.ask().items()})

# подсказки: в трёх файлах, где покрытие слепо, дописано одно пояснение; что выберут подсказки, выведено из Cargo.toml заранее
WANT = {"pieces/targz/src/cli.rs": {"targz": 4}, "pieces/inflate/src/codes.rs": {"inflate": 5, "gzip": 4, "targz": 4}, "pieces/crc32/src/table.rs": {"crc32": 5, "gzip": 4, "targz": 4}}
wrong = 0
for path, want in WANT.items():
    with open(stand.home / path, "a") as file:
        file.write("// пояснение\n")
    said = stand.ask()
    got = Counter(map(piece_of, said["affected"]["checks"]))
    wrong += got != want
    print("подсказка" if got == want else "НЕ ТАК  подсказка", path, dict(got), "| без подсказок:", len(said["unhinted"]["checks"]))
    stand.reset()
print("РАСХОЖДЕНИЙ:", wrong)
