# Шапка платных заданий ONION-17B. До неё задание ставит OUT и LIMIT — сумму пределов всех своих вызовов lead.
# Имя платного задания одноразовое, повтор прогона кнопкой запрещён: иначе прежние траты выпали бы из счёта. Ключ получает только lead.py.
KEY="${ANTHROPIC_API_KEY:-}"; unset ANTHROPIC_API_KEY
[ -n "$KEY" ] || { echo "нет ключа"; exit 1; }
[ "${GITHUB_RUN_ATTEMPT:-}" = 1 ] || { echo "это повтор прогона: платное задание повторяется только под новым именем"; exit 1; }
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
paid() { grep -E '^(gha_out/onion17b_.*purse\.json|gha_par/onion17b_.*\.sh)$' || true; }
git fetch -q origin "$GITHUB_REF_NAME"
FAR="$(git ls-tree -r --name-only FETCH_HEAD gha_out gha_par | paid)"; NEAR="$(git ls-files gha_out gha_par | paid)"
[ "$FAR" = "$NEAR" ] || { echo "платные задания и траты в ветке и в этом коммите разные:"; diff <(echo "$FAR") <(echo "$NEAR") || true; exit 1; }
NAME="$(basename "$OUT")"
case "$FAR" in *"gha_out/$NAME/"*) echo "имя занято: у задания уже есть траты"; exit 1;; esac
python3 "$E/stand/total.py" "$NAME"
python3 -m pip install -q --disable-pip-version-check anthropic==2.25.0; python3 -m pip freeze > "$OUT/freeze.txt"
K=$(mktemp -d)
date -u +%T
lead() { ANTHROPIC_API_KEY="$KEY" python3 "$E/stand/lead.py" "$@" --kit "$K/kit"; }
