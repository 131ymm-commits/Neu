# Шапка платных заданий ONION-01. До неё задание ставит OUT и LIMIT - сумму пределов всех своих вызовов pilot (сверяет test_bench.py).
# Имя платного задания одноразовое, повтор прогона кнопкой запрещён: иначе прежние траты выпали бы из счёта. Ключ получает только pilot.py.
KEY="${ANTHROPIC_API_KEY:-}"; unset ANTHROPIC_API_KEY
[ -n "$KEY" ] || { echo "нет ключа"; exit 1; }
[ "${GITHUB_RUN_ATTEMPT:-}" = 1 ] || { echo "это повтор прогона: платное задание повторяется только под новым именем"; exit 1; }
purses() { grep -E '^gha_out/onion01_.*purse\.json$' | grep -v '^gha_out/onion01_dry' || true; }
git fetch -q origin "$GITHUB_REF_NAME"
FAR="$(git ls-tree -r --name-only FETCH_HEAD gha_out | purses)"; NEAR="$(git ls-files gha_out | purses)"
[ "$FAR" = "$NEAR" ] || { echo "траты в ветке и в этом коммите разные:"; diff <(echo "$FAR") <(echo "$NEAR") || true; exit 1; }
case "$FAR" in *"gha_out/$(basename "$OUT")/"*) echo "имя занято: у задания уже есть траты"; exit 1;; esac
python3 -B experiments/2026-12-25_ONION-01/bench/total.py "$LIMIT"
source experiments/2026-12-25_ONION-01/jobs/head.sh
python3 -m pip install -q --disable-pip-version-check anthropic==2.25.0; python3 -m pip freeze > "$OUT/freeze.txt"
python3 -B "$E/bench/test_bench.py" | tail -1; python3 -B "$E/bench/test_analyze.py" | tail -1
bash "$E/bench/images.sh" libs orig
pilot() { ANTHROPIC_API_KEY="$KEY" python3 -B "$E/bench/pilot.py" "$@"; }
