# Шапка платных заданий ONION-01: подключается после head.sh. Имя платного задания - одноразовое: если в папке уже есть счётчик трат, задание не идёт, иначе прежние траты потерялись бы из счёта.
[ -n "${ANTHROPIC_API_KEY:-}" ] || { echo "нет ключа"; exit 1; }
if find "$OUT" -name purse.json | grep -q .; then echo "имя занято: в $OUT уже есть траты"; exit 1; fi
python3 -m pip install -q --disable-pip-version-check anthropic==2.25.0; python3 -m pip freeze > "$OUT/freeze.txt"
python3 -B "$E/bench/test_bench.py"; python3 -B "$E/bench/test_analyze.py" | tail -1
bash "$E/bench/images.sh" libs orig
pilot() { python3 -B "$E/bench/pilot.py" "$@"; }
