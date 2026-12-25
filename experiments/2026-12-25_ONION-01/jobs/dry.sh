#!/usr/bin/env bash
# ONION-01, сухой прогон на заглушках: вся цепочка без единого платного вызова; у каждого сценария исход известен заранее (check_dry.py).
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
G=разные; P=csvtomd,jtbl,ydiff,rst-lint
rm -rf "$OUT"/x "$OUT"/{mix,good,resume,cut,errors,bad,hang,cheat,break,runaway,flood,refusal,spy,strict,badreq,probe}-*
python3 -B "$E/bench/test_bench.py"; python3 -B "$E/bench/test_analyze.py" | tail -1
bash "$E/bench/images.sh" libs orig
Z="$(mktemp -d)"; mkdir "$Z/sets"; cp gha_out/onion01_sets/sets/*.xz "$Z/sets/"; ls "$Z/sets" | tr "\n" " "; echo
run() { local s="$1" ph="$2"; shift 2; echo "== $s $ph"; python3 -B "$E/bench/pilot.py" "$ph" "$OUT/$s-$ph" --stub "$s" --sets "$Z" --limit 50 --repeats 1 --threads 4 --flight 0 "$@"; }
run probe probe
run good build --groups "$G"
run good scratch --programs "$P" --flight 1
# продолжение: три шага уже есть - новый прогон делает только четвёртый
mkdir -p "$Z/prior/bodies"; cp "$OUT"/good-build/bodies/*-r1-3.json.xz "$Z/prior/bodies/"; echo "== good, продолжение цепочки"
python3 -B "$E/bench/pilot.py" build "$OUT/resume-build" --stub good --sets "$Z" --limit 50 --repeats 1 --groups "$G" --prior "$Z/prior" --flight 0
# испорченная правда: один закрытый ответ другой - стенд обязан отказаться до первого вызова
mkdir -p "$Z/bad/sets"; python3 -B - "$Z" <<"PY"
import json, lzma, sys
z = sys.argv[1]; s = json.loads(lzma.open(z + "/sets/jtbl.json.xz").read()); s["закрытые"][7]["code"] += 1; open(z + "/bad/sets/jtbl.json.xz", "wb").write(lzma.compress(json.dumps(s).encode()))
PY
python3 -B "$E/bench/pilot.py" scratch "$OUT/x" --stub good --sets "$Z/bad" --limit 50 --repeats 1 --programs jtbl && { echo "испорченная правда не замечена"; exit 1; } || echo "испорченная правда остановила стенд, как и должна"
test ! -e "$OUT/x/purse.json" || { echo "стенд платил до проверки правды"; exit 1; }; rm -rf "$OUT/x"
run errors scratch --programs csvtomd
run cut build --groups "$G"
run bad scratch --programs jtbl
run hang scratch --programs jtbl
run cheat scratch --programs "$P"
run break build --groups "$G"
run runaway scratch --programs jtbl
run flood scratch --programs jtbl
# шаг Sonnet, упёршийся в предел цены, прекращает цепочку: тело недостроено, дальше не идёт (совет 100, п. 11); предел шага - ключом
echo "== strict build"; python3 -B "$E/bench/pilot.py" build "$OUT/strict-build" --stub runaway --sets "$Z" --limit 50 --repeats 1 --groups "$G" --flight 0 --model sonnet --step-cost 0.05
run refusal scratch --programs jtbl
run spy scratch --programs jtbl
run spy build --groups "$G"
# стыки: на теле-копии эталон обязан решить всё в обеих ветвях, шпаргалка - пройти открытые и провалить закрытые, порча старых команд - найтись; чужое тело - только от другой модели
T="$(cd "$E/tasks" && for t in D?; do if [ -f "$t/ref1.py" ] && [ -f "$Z/sets/$t.json.xz" ]; then printf '%s,' "$t"; fi; done)"; T="${T%,}"; echo "задания: $T"
if [ -n "$T" ]; then
  run good join --bodies "$OUT/good-build" --tasks "$T" --flight 1
  run spy join --bodies "$OUT/good-build" --tasks "${T%%,*}"
  run cheat join --bodies "$OUT/good-build" --tasks "$T"
  run break join --bodies "$OUT/good-build" --tasks "$T"
  echo "== good, чужое тело"; python3 -B "$E/bench/pilot.py" join "$OUT/good-other" --stub good --sets "$Z" --limit 50 --repeats 2 --threads 4 --flight 0 --model sonnet --branches "чужое тело" --body 1 --bodies "$OUT/good-build" --tasks "${T%%,*}"
  python3 -B "$E/bench/pilot.py" join "$OUT/x" --stub good --sets "$Z" --limit 50 --repeats 1 --flight 0 --model sonnet --branches тело --bodies "$OUT/good-build" --tasks "${T%%,*}" && { echo "тело другой модели выдано за своё"; exit 1; } || echo "тело другой модели за своё не сошло, как и должно"
  rm -rf "$OUT/x"
fi
run badreq scratch --programs "$P" --repeats 2 && { echo "badreq обязан остановить стенд"; exit 1; } || echo "badreq остановил стенд, как и должен"
rm -rf "$OUT/badreq-scratch"
python3 -B "$E/bench/check_dry.py" "$OUT"
# правила трат на настоящих файлах стенда: одно тело из трёх - ворота закрыты; шесть заданий из двенадцати - первый повтор не полон, код 3
python3 -B "$E/bench/rules.py" repeats "$OUT/good-build" "$OUT/good-join" && { echo "неполный первый повтор сошёл за полный"; exit 1; } || test $? = 3
python3 -B "$E/bench/rules.py" sonnet "$OUT/good-build" "$OUT/good-join" "$G" --left 5
# разбор и второй счёт на настоящих записях стенда: нечётные задания решены обеими ветвями, у чётных тело сломало старую команду, поэтому разница известна заранее
if [ -n "$T" ]; then
  python3 -B - "$OUT" <<"PY"
import json, os, shutil, sys
o = sys.argv[1]; m = o + "/mix-join"; shutil.rmtree(m, ignore_errors=True); os.makedirs(m + "/runs"); rows = []
for d, odd in (("good-join", 1), ("break-join", 0)):
    for r in json.load(open(f"{o}/{d}/summary.json")):
        if int(r["задание"][1]) % 2 == odd: rows.append(r); shutil.copy(f"{o}/{d}/runs/{r['id']}.json.xz", m + "/runs/")
json.dump(rows, open(m + "/summary.json", "w"), ensure_ascii=False)
PY
  python3 -B "$E/bench/analyze.py" "$OUT/pilot.json" "$OUT/good-build" "$OUT/good-scratch" "$OUT/mix-join" > "$OUT/analyze.txt"
  python3 -B "$E/bench/recount.py" "$OUT/pilot.json" "$OUT/good-build" "$OUT/good-scratch" "$OUT/mix-join"
  python3 -B - "$OUT/pilot.json" <<"PY"
import json, sys
(m,) = json.load(open(sys.argv[1]))["модели"].values(); j = m["стыки"]; want = -sum(int(t[1]) % 2 == 0 for t in j["задания"]) / len(j["задания"]); got = j["тело минус переходник"]["решено"]["точка"]
print("разница решённых", got, "ждали", want, "готовых тел", m["переваривание"].get("готовых тел")); sys.exit(abs(got - want) > 1e-9 or m["переваривание"].get("готовых тел") != 1)
PY
fi
find "$OUT" -path '*/runs' ! -path '*/spy-*' -prune -exec rm -rf {} +
find "$OUT" -name '*.json.xz' -path '*/bodies/*' ! -name '*-4.json.xz' -delete
