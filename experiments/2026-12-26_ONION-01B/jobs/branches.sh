#!/usr/bin/env bash
# ONION-01B, шаг 2: ПЛАТНЫЙ прогон двух ветвей. Лежит здесь как черновик: в gha_par/ под именем onion01b_branches.sh попадает только после слова автора о списке отличий, потому что любой коммит в gha_par/ запускает задание.
# Имя одноразовое, повтор кнопкой запрещён: прежние траты выпали бы из счёта. Ключ получает только branches.py. Досдача - новым именем, с --prior и остатком денег.
# Тем же коммитом, каким задание ставится, его предел записывается в bench/reserved.json: пока траты не вернулись в ветку, весь предел считается истраченным.
set -euo pipefail
OUT="$(realpath "$1")"; JOB="$(basename "$OUT")"; LIMIT=3.2; BOOK=experiments/2026-12-26_ONION-01B/bench/reserved.json
KEY="${ANTHROPIC_API_KEY:-}"; unset ANTHROPIC_API_KEY
[ -n "$KEY" ] || { echo "нет ключа"; exit 1; }
[ "${GITHUB_RUN_ATTEMPT:-}" = 1 ] || { echo "это повтор прогона: платное задание повторяется только под новым именем"; exit 1; }
# слово автора: ровно те просьбы, эталон, наборы и список, которые он видел; отсюда же число тел на ветвь
REPEATS="$(python3 -B experiments/2026-12-26_ONION-01B/bench/approval.py проверить)" || { echo "утверждения автора нет: $REPEATS"; exit 1; }
purses() { grep -E '^gha_out/onion01b_.*purse\.json$' | grep -v '^gha_out/onion01b_dry' || true; }
git fetch -q origin "$GITHUB_REF_NAME"
FAR="$(git ls-tree -r --name-only FETCH_HEAD gha_out | purses)"; NEAR="$(git ls-files gha_out | purses)"
[ "$FAR" = "$NEAR" ] || { echo "траты в ветке и в этом коммите разные:"; diff <(echo "$FAR") <(echo "$NEAR") || true; exit 1; }
git diff --quiet FETCH_HEAD -- "$BOOK" || { echo "записи о деньгах в ветке и в этом коммите разные"; exit 1; }
source experiments/2026-12-26_ONION-01B/jobs/head.sh
python3 -B "$B/bench/spent.py" "$JOB" "$LIMIT"
python3 -m pip install -q --disable-pip-version-check anthropic==2.25.0 pyyaml==6.0.3; python3 -m pip freeze > "$OUT/freeze.txt"
python3 -B "$E/bench/test_bench.py" | tail -1; python3 -B "$B/bench/test_one.py"; python3 -B "$B/bench/test_count.py" | tail -1; python3 -B "$B/bench/test_branches.py" | tail -1
bash "$E/bench/images.sh" libs orig
Z="$(mktemp -d)"; docker build --progress plain -t onion01:one "$B/bench/one" > "$Z/one.log" 2>&1 || { tail -40 "$Z/one.log"; exit 1; }
S="$PWD/gha_out/onion01b_sets"
ANTHROPIC_API_KEY="$KEY" python3 -B "$B/bench/branches.py" "$OUT" --sets "$S" --limit "$LIMIT" --repeats "$REPEATS" || echo "у стенда были сбои: код $?" | tee "$OUT/trouble.txt"
unset KEY
# наблюдение и списки для слепых читателей: ключа здесь уже нет
python3 -B "$B/bench/branch_measure.py" смотреть "$OUT/seen.json.xz" "$S" "$OUT" --pilot
python3 -B "$B/bench/branch_measure.py" тексты "$OUT/lists" "$OUT"
