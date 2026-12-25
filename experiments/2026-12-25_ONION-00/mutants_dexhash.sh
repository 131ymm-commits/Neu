#!/bin/bash
# ONION-00: мутанты разборщика — одна механическая правка dexhash.c. Проверка test_dexhash.py обязана поймать каждый (код 1).
# Вызов: mutants_dexhash.sh <файл.dex> <выход.txt>. Код выхода 1, если мутант не применился или выжил.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; W="$(mktemp -d)"; bad=0; n=0; : > "$2"
while IFS= read -r m; do
  [ -n "$m" ] || continue
  sed "$m" "$D/dexhash.c" > "$W/m.c"; n=$((n+1))
  if cmp -s "$W/m.c" "$D/dexhash.c"; then echo "не применился: $m" >> "$2"; bad=1; continue; fi
  gcc -O2 -w -o "$W/m" "$W/m.c" || { echo "не собрался: $m" >> "$2"; bad=1; continue; }
  if python3 -I "$D/test_dexhash.py" "$W/m" "$1" "$W/t.json" > "$W/log" 2>&1; then echo "ВЫЖИЛ: $m" >> "$2"; bad=1
  else echo "пойман ($(grep НЕВЕРНО "$W/log" | sed 's/^\(К[0-9]*\).*/\1/' | tr '\n' ' ')): $m" >> "$2"; fi
done <<'M'
s/ra = rb = SA\[ix\]/ra = rb = 5/
/FB\[i\] = /s/platform(typ(c)) ? SA\[n\] : 7/SA[n]/
/MB\[i\] = /s/platform(typ(c)) ? SA\[n\] : 7/SA[n]/
s/a = mix(a, v); c = mix(c, v); } }$/a = mix(a, 0); c = mix(c, 0); } }/
s/rb = MB\[ix\]/rb = 3/
s/rb = TB\[ix\]/rb = TA[ix]/
s/rb = FB\[ix\]/rb = FA[ix]/
s/a = mix(a, w); c = mix(c, w);/a = mix(a, op); c = mix(c, op);/
s/ra = TA\[ix\]; rb/ra = 3; rb/
s/ra = MA\[ix\]; rb/ra = 3; rb/
s/ra = FA\[ix\]; rb/ra = 3; rb/
s/{ ha, hb, MA\[m\] }/{ ha, hb, SA[r32(omth + 8 * (size_t)m + 4)] }/
s/{ ha, hb, MA\[m\] }/{ ha, hb, MB[m] }/
s/{ ha, hb, MA\[m\] }/{ ha, hb, ha }/
M
echo "мутантов $n, непойманных или негодных: $(grep -vc '^пойман' "$2")" | tee -a "$2"
rm -rf "$W"; exit $bad
