#!/bin/bash
# ONION-00: мутанты разбора — одна механическая правка analyze.py. test_analyze.py обязан поймать каждый (код 1).
# Вызов: mutants_analyze.sh <выход.txt>. Код выхода 1, если мутант не применился или выжил.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; W="$(mktemp -d)"; bad=0; n=0; : > "$1"
while IFS= read -r m; do
  [ -n "$m" ] || continue
  sed "$m" "$D/analyze.py" > "$W/analyze.py"; n=$((n+1))
  if cmp -s "$W/analyze.py" "$D/analyze.py"; then echo "не применился: $m" >> "$1"; bad=1; continue; fi
  if python3 "$D/test_analyze.py" "$W/analyze.py" > "$W/log" 2>&1; then echo "ВЫЖИЛ: $m" >> "$1"; bad=1; else echo "пойман ($(tail -1 "$W/log" | cut -c1-60)): $m" >> "$1"; fi
done <<'M'
s/!= np.maximum.reduceat(f, st)/== np.maximum.reduceat(f, st)/
s/f = fam_row\[o\]; return/f = np.arange(len(o)); return/
s/s = A\['n'\] >= T;/s = A['n'] > 0;/
s/common = nfam >= 3/common = nfam >= 2/
s/clear = ren < .1/clear = ren < 2/
s/od = np.bincount(app, n \* (own & dup), N)/od = np.bincount(app, n * dup, N)/
s/np.lexsort((kr, -cnt, kg))/np.lexsort((kr, cnt, kg))/
s/np.where(kind == REN, attr\[g\], -2)/np.where(kind == REN, -1, -2)/
s/np.minimum.reduceat(rank\[ua\], st)/np.maximum.reduceat(rank[ua], st)/
s/>= 300 for v, ps/>= 100 for v, ps/
s/(c >= 2).mean()/(c >= 1).mean()/
s/if len(so\[(sz, crc)\]) > 1/if len(so[(sz, crc)]) > 0/
s/strict = level(A, 'a'/strict = level(A, 'b'/
s/if all(len(x) <= 2 for x in pkg)/if all(len(x) <= 0 for x in pkg)/
s/key = np.unique(g \* N + app)/key = np.unique(g * N + app)[::2]/
M
echo "мутантов $n, непойманных или негодных: $(grep -vc '^пойман' "$1")" | tee -a "$1"
rm -rf "$W"; exit $bad
