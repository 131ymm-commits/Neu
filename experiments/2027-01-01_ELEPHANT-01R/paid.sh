# Шапка платных заданий СЛОН-01R. До неё задание ставит OUT. Имя платного задания одноразовое, повтор прогона кнопкой запрещён. Ключ получает только turn_run.py.
# Прежние задания — все gha_par/elephant01r_*.sh, кроме этого: их папки шапка находит сама, забыть одну нельзя. Предел --limit — на весь опыт.
# Задание погибло и ничего не записало — назвать его в LOST: оплаченные им пакеты turn_run.py найдёт по списку пакетов ключа.
KEY="${ANTHROPIC_API_KEY:-}"; unset ANTHROPIC_API_KEY
[ -n "$KEY" ] || { echo "нет ключа"; exit 1; }
[ "${GITHUB_RUN_ATTEMPT:-}" = 1 ] || { echo "это повтор прогона: платное задание повторяется только под новым именем"; exit 1; }
[ "$GITHUB_REF_NAME" = claude/pensive-franklin-1y9fv5 ] || { echo "ветка $GITHUB_REF_NAME: платное задание идёт только из своей"; exit 1; }
E=$PWD/experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
paid() { grep -E '^(gha_out/elephant01r_.*/purse\.json|gha_par/elephant01r_.*\.sh)$' || true; }
git fetch -q origin "$GITHUB_REF_NAME"
FAR="$(git ls-tree -r --name-only FETCH_HEAD gha_out gha_par | paid)"; NEAR="$(git ls-files gha_out gha_par | paid)"
[ "$FAR" = "$NEAR" ] || { echo "платные задания и траты в ветке и в этом коммите разные:"; diff <(echo "$FAR") <(echo "$NEAR") || true; exit 1; }
NAME="$(basename "$OUT")"; DONE=()
case "$FAR" in *"gha_out/$NAME/"*) echo "имя занято: у задания уже есть траты"; exit 1;; esac
# файл задания меняли: прежний прогон либо сорвался до первой платы — тогда журнал есть, а трат нет, — либо погиб вместе с записями
[ "$(git rev-list --count FETCH_HEAD -- "gha_par/$NAME.sh")" = 1 ] || git cat-file -e "FETCH_HEAD:gha_out/$NAME/log.txt" 2> /dev/null || { echo "имя занято: прежний прогон мог заплатить и не сохранить записей"; exit 1; }
for job in gha_par/elephant01r_*.sh; do
  was="$(basename "$job" .sh)"
  if [ "$was" = "$NAME" ]; then continue; fi
  if [[ " ${LOST:-} " == *" $was "* ]]; then echo "записям задания $was не верю: его пакеты ищутся по списку ключа"
  elif [ -f "gha_out/$was/purse.json" ]; then DONE+=("gha_out/$was")
  else echo "у задания $was нет записи о тратах: оно идёт сейчас или погибло; погибшее назвать в LOST"; exit 1; fi
done
echo "прежние задания: ${DONE[*]:-нет}"
python3 -m pip install -q --disable-pip-version-check anthropic==2.25.0; python3 -m pip freeze > "$OUT/freeze.txt"
date -u +%T
heads() { ANTHROPIC_API_KEY="$KEY" python3 "$E/turn_run.py" "$OUT" "$@" --done "${DONE[@]}"; }
