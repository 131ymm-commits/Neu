#!/bin/bash
# кеш: o13-look
# вместе: 20
# начало: пусто
# собрать: o10-photocraft o10-vectorcraft o10-filmcraft o10-wordcraft o10-gridcraft o10-soundcraft o10-lightcraft o10-designcraft o10-deckcraft o10-effectcraft o10-cadcraft o10-figcraft o10-texturecraft o10-materialcraft o10-loopcraft o10-stencilcraft o10-boxcraft o10-craft-anything o10-chimera3 o10-chimera o10-chimera-b
# ONION-13, диагностика перед основными прогонами: все ли готовые программы ONION-10 ещё лежат в кеше и какой файл портила прежняя настройка «тесного» образа. Числа в ответ не берутся. Бесплатно. Попытка 1.
C=$HOME/neu-cache-all; cat "$C/found.txt"; M="$C/o10-chimera3/x/обычная"
for n in photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything; do
  for f in "$C/o10-$n/p/$n-cli" "$M/$n-cli"; do if [ -s "$f" ]; then echo "есть $(stat -c %s "$f") ${f#"$C/"}"; else echo "НЕТ ${f#"$C/"}"; fi; done
done
for c in o10-chimera3 o10-chimera o10-chimera-b; do ls -l "$C/$c/x/обычная/chimera" || echo "НЕТ $c"; done
bash experiments/2026-12-29_ONION-13/run/start.sh look "$1" 1
