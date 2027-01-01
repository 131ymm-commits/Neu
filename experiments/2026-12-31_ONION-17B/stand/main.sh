# Порядок основного прогона ONION-17B. Один и тот же у платного задания (jobs/onion17b_main.sh) и у сухого прогона (dry.py): решений человека внутри нет.
# До него заданы: OUT, E, PIECES — папка базы, LIMIT — предел всего задания, функция lead; PAUSE — сколько секунд ждать, если что-то сорвалось.
# Папки: first — первые четыре программы с базой, first2 — повтор сорванного, rest — остальное, rest2 — повтор сорванного.
LATE=$(($(date +%s) + 17400))     # позже этого прогон не начинается: на шаг задания раннер даёт 340 минут
BROKE=0

go() {  # имя папки, программы, ветви, предел вместе с прежними папками, прежние папки
  local name=$1 on=$2 arms=$3 limit=$4; shift 4
  [ "$BROKE" = 0 ] || sleep "${PAUSE:-600}"     # прежняя папка кончилась срывом: причина могла быть временной
  date -u "+%T $name"
  BROKE=0; lead write "$OUT/$name" --on "$on" --arms "$arms" --repeats 1 --limit "$limit" --cost 0.25 --calls 250 --threads 4 --until "$LATE" --pieces "$PIECES" --done "$@" || BROKE=$?
  [ "$BROKE" = 0 ] || [ "$BROKE" = 3 ]          # 3 — сорвались отдельные прогоны; всё другое — поломка, дальше нельзя
}

go first первые kit 1.2
go first2 первые kit 1.8 "$OUT/first"
code=0; python3 "$E/stand/tally.py" used "$OUT/first" "$OUT/first2" --least 2 || code=$?
case $code in
  0) go rest проверка crates,kit "$LIMIT" "$OUT/first" "$OUT/first2"
     go rest2 проверка crates,kit "$LIMIT" "$OUT/first" "$OUT/first2" "$OUT/rest"
     python3 "$E/stand/tally.py" used "$OUT"/{first,first2,rest,rest2};;
  4) ;;                            # остановка: tally.py её назвал
  *) exit "$code";;
esac
date -u +%T
