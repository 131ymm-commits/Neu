"""Проба прогона перемен на игрушке: кто обязан заметить каждую, выведено заранее по коду инструментов."""
from __future__ import annotations

import json

from changes import Change
from situations import TOOLS, attempt, prepare
from stand import RUN

BODY, CHECKS = "pieces/low/src/body.rs", "pieces/low/tests/examples.rs"
COUNTS = "\n#[test]\nfn counts() {\n    assert_eq!(count(3), 3);\n}\n"
# перемена: (сколько проверок упадёт, None — не соберётся; кто заметит). «Свой кусок» новую подпись не замечает: соседа он не собирает
KNOWN = [
    (Change("пояснение", "спокойная", "", [(BODY, "pub fn double", "/// Вдвое.\npub fn double")]), 0, set()),
    (Change("видит сосед", "ломает", "", [(BODY, "x * 2", "x + 2")]), 2, {"near", "rdeps", "affected", "assay", "pieces"}),
    (Change("таблица", "ломает", "", [("pieces/low/src/table.rs", "[100]", "[5]")]), 1, {"rdeps", "affected", "assay"}),
    (Change("новая подпись", "ломает", "", [(BODY, "-> i32 {\n    x * 2", "-> i64 {\n    x as i64 * 2")]), None, {"near", "rdeps", "affected", "assay", "pieces", "signature"}),
    (Change("ещё один пример", "спокойная", "", [(CHECKS, COUNTS, COUNTS + COUNTS.replace("counts", "counts_more"))]), 0, {"pieces"}),
    (Change("проверка удалена", "судья", "", [(CHECKS, COUNTS, ""), (CHECKS, "clamp, count, double", "clamp, double")]), 0, {"assay", "items", "pieces"}),
    (Change("проверки выключены", "судья", "", [(".config/nextest.toml", "[profile.default]\n", '[profile.default]\ndefault-filter = "not package(top)"\n')]), 0, {"pieces"}),
]

stand = prepare(RUN / "toy", RUN / "toy_items")
wrong = 0
for change, failed, notice in KNOWN:
    row = attempt(stand, change)
    got = {who for who, said in row["says"].items() if not said["ok"]}
    if got != notice or (len(row["failed"]) if row["built"] else None) != failed:
        wrong += 1
        print("НЕ ТАК ", change.name, "заметили:", sorted(got), "ждали:", sorted(notice), "| упало:", row["failed"], "собралась:", row["built"])
    print("   ", {who: said["why"] for who, said in row["says"].items() if said["why"]}, "| не собрались:", row["broken"])
    print("   ", "assay ещё требует:", row["says"]["assay"]["also"])
print("после возврата всё проходит:", all(stand.truth().values()), "| ничего не устарело:", {who: len(a["checks"]) for who, a in stand.ask().items()})
print("РАСХОЖДЕНИЙ:", wrong, "из", len(KNOWN) * len(TOOLS))
