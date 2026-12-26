#!/usr/bin/env bash
# ONION-01B, шаг 2: сухой прогон двух ветвей на заглушках - вся цепочка без единого платного вызова; исход каждого сценария известен заранее (check_branches.py). Потом меры, чтение и расчёт чувствительности.
# Прогон 3 (26.12.2026): правки по замечаниям независимой проверки - просьбы, своя мера у второго сравнения, примеры для списка отличий (probe_list.py), чувствительность каждого сравнения отдельно.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-26_ONION-01B/jobs/head.sh
S="$PWD/gha_out/onion01b_sets"; rm -rf "$OUT"/{good,one,resume,money,spy,x,lists,labels}; Z="$(mktemp -d)"
python3 -m pip install -q --disable-pip-version-check pyyaml==6.0.3
python3 -B "$E/bench/test_bench.py" | tail -1; python3 -B "$B/bench/test_one.py"; python3 -B "$B/bench/test_count.py" | tail -1; python3 -B "$B/bench/test_branches.py" | tail -1
bash "$E/bench/images.sh" libs orig
docker build --progress plain -t onion01:one "$B/bench/one" > "$Z/one.log" 2>&1 || { tail -40 "$Z/one.log"; exit 1; }
# хватает ли слов просьбы: те же ответы без библиотеки на C
python3 -B "$B/bench/loader_check.py" "$S" "$OUT/loader.json"
run() { local d="$1" s="$2"; shift 2; echo "== $d, заглушка $s"; python3 -B "$B/bench/branches.py" "$OUT/$d" --stub "$s" "$@"; }
# примеры и оговорки списка отличий: один вход - исходной программе и эталону
python3 -B "$B/bench/probe_list.py" "$OUT/probe.json"
# испорченная правда: один закрытый ответ второй ветви другой - стенд обязан отказаться до первого вызова
cp -r "$S" "$Z/bad"; python3 -B - "$Z/bad/rule/sets/yamale.json.xz" <<"PY"
import json, lzma, sys
f = sys.argv[1]; s = json.loads(lzma.open(f).read()); s["закрытые"][7]["code"] += 1; open(f, "wb").write(lzma.compress(json.dumps(s).encode()))
PY
run x one --sets "$Z/bad" --limit 50 --repeats 1 && { echo "испорченная правда не замечена"; exit 1; } || echo "испорченная правда остановила стенд, как и должна"
test ! -e "$OUT/x/purse.json" || { echo "стенд платил до проверки правды"; exit 1; }; rm -rf "$OUT/x"
run good good --sets "$S" --limit 50 --repeats 1 --flight 0
run one one --sets "$S" --limit 50 --repeats 1 --flight 0
# продолжение: три шага уже есть - новый прогон делает только четвёртый
for b in exact rule; do mkdir -p "$Z/prior/$b/bodies"; cp "$OUT/one/$b/bodies/"*-r1-3.json.xz "$Z/prior/$b/bodies/"; done
run resume one --sets "$S" --limit 50 --repeats 1 --flight 0 --prior "$Z/prior"
# деньги: предел чуть больше запаса на одну пару - вторая и третья не начинаются
run money one --sets "$S" --limit 0.876 --repeats 3 --flight 0
run spy spy --sets "$S" --limit 50 --repeats 1 --flight 0
# меры: тела заглушки one и три тела пилота на закрытых случаях ветви «точно»; метки у тел заглушки подставные, у пилота - настоящие
python3 -B "$B/bench/branch_measure.py" смотреть "$OUT/seen.json.xz" "$S" "$OUT/one" --pilot
python3 -B "$B/bench/branch_measure.py" тексты "$OUT/lists" "$OUT/one"
python3 -B - "$OUT" <<"PY"
import json, os, re, sys
o = sys.argv[1]
for f in sorted(os.listdir(o + "/lists")):
    ids = re.findall(r"^=== (F\d+) \| \S+ \| (\S+) \|", open(f"{o}/lists/{f}", encoding="utf-8").read(), re.M); job = {"launch": "yaml-in", "only": "yaml-out"}
    for q in "AB": os.makedirs(f"{o}/labels/{q}", exist_ok=True); json.dump({i: job.get(name, "convert") for i, name in ids}, open(f"{o}/labels/{q}/{f[:-4]}.json", "w"))
PY
python3 -B "$B/bench/branch_measure.py" счёт "$OUT/measure.json" "$OUT/seen.json.xz" "$OUT/one" "$OUT/labels"
# чувствительность считается по телам пилота, от заглушек не зависит
python3 -B "$B/bench/power.py" "$OUT/power.json" "$OUT/seen.json.xz"
python3 -B "$B/bench/check_branches.py" "$OUT" "$S"
rm -rf "$OUT"/{resume,money,spy,lists,labels} "$OUT"/*/*/bodies/*-[123].json.xz
