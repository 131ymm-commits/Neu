#!/usr/bin/env bash
# ONION-01, итоговые наборы: восемь программ и двенадцать заданий - правда от исходных программ и эталонов, повторяемость, покрытие, сверка вторых эталонов и наивного стыка. Денег не тратит.
# Код 1, если набор не собрался или второй эталон разошёлся с первым хоть в одном случае: с такими наборами платный прогон начинать нельзя.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
Z="$(mktemp -d)"; cp "$OUT"/sets/*.xz "$Z/" 2> /dev/null || true; cp gha_out/onion01_tasks/sets/*.xz "$Z/" 2> /dev/null || true
rm -rf "$OUT/sets"
bash "$E/bench/images.sh" libs orig cover
python3 -B "$E/bench/sets.py" "$OUT"
python3 -B - "$OUT" "$Z" <<"PY"
import json, lzma, os, sys
out, old = sys.argv[1:]; rep = json.load(open(out + "/report.json")); bad = [k for k, v in rep.items() if "ошибка" in v or v.get("ref2.py", {}).get("сошлось") != v.get("ref2.py", {}).get("из")]
load = lambda p: {k: [{a: b for a, b in c.items() if a not in ("ms", "err")} for c in v] if isinstance(v, list) else v for k, v in json.loads(lzma.open(p).read()).items()}
for f in sorted(os.listdir(out + "/sets")): p = f"{old}/{f}"; print(f, "прежнего нет" if not os.path.exists(p) else "те же случаи и ответы" if load(p) == load(f"{out}/sets/{f}") else "ИЗМЕНИЛСЯ: мутантов считать заново")
print("наборов", len(rep), "негодных", bad, "без второго эталона", [k for k, v in rep.items() if v["род"] == "стык" and "ref2.py" not in v]); sys.exit(bool(bad) or len(rep) != 20)
PY
# шестой запуск 25.12.2026: к восьми программам добавлены двенадцать заданий
