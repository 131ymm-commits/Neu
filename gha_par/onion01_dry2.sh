#!/usr/bin/env bash
# ONION-01, досдача сухого прогона: четвёртый дал 390 сверок и 2 расхождения, оба - в шпаргалке заглушки (файл «./guide.rst» она искала под именем «guide.rst»).
# Здесь - тот же сценарий с исправленной шпаргалкой, проверка исходов, потом правила трат, разбор и второй счёт по записям четвёртого прогона. Без трат.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
python3 -B "$E/bench/test_bench.py" | tail -1; python3 -B "$E/bench/test_analyze.py" | tail -1
bash "$E/bench/images.sh" libs orig
D="$PWD/gha_out/onion01_dry"; G=разные
python3 -B "$E/bench/pilot.py" join "$OUT/cheat-join" --stub cheat --limit 50 --repeats 1 --threads 4 --flight 0 --bodies "$D/good-build" --tasks D1,D2,D3,D4,D5,D6
python3 -B "$E/bench/check_dry.py" "$OUT"
python3 -B "$E/bench/rules.py" repeats "$D/good-build" "$D/good-join" && { echo "неполный первый повтор сошёл за полный"; exit 1; } || test $? = 3
python3 -B "$E/bench/rules.py" sonnet "$D/good-build" "$D/good-join" "$G" --left 5
python3 -B - "$D" "$OUT" <<"PY"
import json, os, shutil, sys
o, d0 = sys.argv[1:]; m = d0 + "/mix-join"; shutil.rmtree(m, ignore_errors=True); os.makedirs(m + "/runs"); rows = []
for d, odd in (("good-join", 1), ("break-join", 0)):
    for r in json.load(open(f"{o}/{d}/summary.json")):
        if int(r["задание"][1]) % 2 == odd: rows.append(r); shutil.copy(f"{o}/{d}/runs/{r['id']}.json.xz", m + "/runs/")
json.dump(rows, open(m + "/summary.json", "w"), ensure_ascii=False)
PY
python3 -B "$E/bench/analyze.py" "$OUT/pilot.json" "$D/good-build" "$D/good-scratch" "$OUT/mix-join" > "$OUT/analyze.txt"
python3 -B "$E/bench/recount.py" "$OUT/pilot.json" "$D/good-build" "$D/good-scratch" "$OUT/mix-join"
python3 -B - "$OUT/pilot.json" <<"PY"
import json, sys
(m,) = json.load(open(sys.argv[1]))["модели"].values(); j = m["стыки"]; want = -sum(int(t[1]) % 2 == 0 for t in j["задания"]) / len(j["задания"]); got = j["тело минус переходник"]["решено"]["точка"]
print("разница решённых", got, "ждали", want, "готовых тел", m["переваривание"].get("готовых тел")); sys.exit(abs(got - want) > 1e-9 or m["переваривание"].get("готовых тел") != 1)
PY
