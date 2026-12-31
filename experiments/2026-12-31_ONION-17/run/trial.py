"""Проба стенда на игрушке, где все ответы известны заранее. Печатает всё, что разошлось с ожиданием."""
from __future__ import annotations

import json
import re
from pathlib import Path

from mutants import judge, listed, spoil
from stand import RUN, Stand, must, sh

LOW = {"low::examples counts", "low::examples doubles", "low::examples small_stays", "low::sample same_as_sample"}
MID = {"mid::examples quads", "mid::examples small_is_not_capped"}
TOP = {"top::examples big_is_capped"}
IMPACT = {"count": {"low::sample same_as_sample"}}  # cargo-impact видит только вызовы вне макросов, а такой в игрушке один
DOUBLE, CLAMP, COUNT = {"low::examples doubles"}, {"low::examples small_stays"}, {"low::examples counts", "low::sample same_as_sample"}
# порча: (что упадёт, что назовёт «свой кусок по определению», что назовёт покрытие)
KNOWN = {
    "replace double -> i32 with 0": (DOUBLE | MID | TOP, DOUBLE, DOUBLE | MID | TOP),
    "replace * with + in double": (MID, DOUBLE, DOUBLE | MID | TOP),
    "replace > with == in clamp": (TOP, CLAMP, CLAMP | {"mid::examples small_is_not_capped"} | TOP),
    "replace > with >= in clamp": (set(), CLAMP, CLAMP | {"mid::examples small_is_not_capped"} | TOP),
    "replace += with *= in count": (COUNT, COUNT, COUNT),
}
wrong = 0


def same(what: str, got, want) -> None:
    global wrong
    if set(got) != set(want):
        wrong += 1
        print(f"НЕ ТАК  {what}: {sorted(got)}, ждали {sorted(want)}")


def edit(stand: Stand, path: str, old: str, new: str) -> None:
    text = (stand.home / path).read_text()
    assert text.count(old) == 1, (path, old)
    (stand.home / path).write_text(text.replace(old, new))


stand = Stand(RUN / "toy", RUN / "toy_items", Path("/scratch"))
print("подготовка, с:", stand.prepare())
same("все проверки", stand.checks, LOW | MID | TOP)
rows = listed(stand)
print("порч:", len(rows), "| первая:", json.dumps(rows[0], ensure_ascii=False)[:900])
seen = set()
for mutant in rows:
    spoil(stand, mutant)
    row = judge(stand, None)
    name = re.sub(r"^\S+: ", "", mutant["name"])
    if row["built"]:
        same(name + ": impact", row["answers"]["impact"]["checks"], IMPACT.get((mutant.get("function") or {}).get("function_name"), set()))
    answers = {who: len(answer["checks"]) for who, answer in row.get("answers", {}).items()}
    print(f"{mutant['name']:70} {'не собралось' if not row['built'] else 'упало ' + str(len(row['failed']))} {row['seconds']} с  {answers}")
    if name in KNOWN:
        seen.add(name)
        failed, items, affected = KNOWN[name]
        same(name + ": упало", row["failed"], failed)
        for who, want in {"own": LOW, "near": LOW | MID, "rdeps": LOW | MID | TOP, "pieces": LOW | MID, "assay": LOW | MID | TOP, "items": items,
                          "affected": affected, "unhinted": affected}.items():
            same(f"{name}: {who}", row["answers"][who]["checks"], want)
        print("   ", {who: a["seconds"] for who, a in row["answers"].items()})
        # правда ли, что настоящий запуск повторяет ровно то, что назвала проба
        for mode, root in (("items", stand.items), ("pieces", stand.home)):
            said = json.loads(stand.hashloom(mode, "verify", *stand.contracts(root)).stdout)
            print("   ", mode, json.dumps(said, ensure_ascii=False)[:1500])
        said = sh("cargo", "affected", "run", cwd=stand.home)
        print("    affected:", re.findall(r"cargo-affected: .*|Summary.*", said.stdout + said.stderr))
    stand.reset()
same("порчи с известным ответом", seen, KNOWN)

print("== правка в файле, где одна таблица")
edit(stand, "pieces/low/src/table.rs", "[100]", "[5]")
row = judge(stand, None)
same("таблица: упало", row["failed"], TOP)
for who, want in {"own": LOW, "near": LOW | MID, "rdeps": LOW | MID | TOP, "affected": LOW | MID | TOP, "unhinted": set(), "impact": set(),
                  "assay": LOW | MID | TOP, "items": set(), "pieces": LOW | MID}.items():
    same(f"таблица: {who}", row["answers"][who]["checks"], want)
stand.reset()
must(sh("git", "diff", "--quiet", cwd=stand.home))
same("после возврата", [name for name, good in stand.truth().items() if not good], [])
print("РАСХОЖДЕНИЙ:", wrong)
