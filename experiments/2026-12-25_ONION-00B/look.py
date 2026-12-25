#!/usr/bin/env python3
"""ONION-00B: взгляд на программы по одной - размеры, перемены, крупнейшие правки с путём к файлу. Вызов: look.py <programs_*.json.xz ...>"""
import json, lzma, sys
for f in sys.argv[1:]:
    for r in json.loads(lzma.open(f).read()):
        if r.get('err') or r.get('размер_не_тот'): print(f"{r['kind']} {r['id']}: {r.get('err') or 'размер вне границ'} {r.get('L0', '')} | {r['с']} с"); continue
        S = r['L0']['own']; A = sum(c[1] for c in r['commits']); g = r['строк_git'] or 1
        print(f"{r['kind']} {r['id']}: до {r['L0']} | по годам {r['Ly']} | языки {r['langs']} | правок {len(r['commits'])}, добавлено {A}, новых {sum(c[2] for c in r['commits'])}, верх {A / S:.2f} | ветвь {r['строк_ветви'] / g:.2f}, итог {r['строк_итога'] / g:.2f} | имён {len(r['syms'])}, подъёмов {len(r['bumps'])}, порождённых файлов {r['gen']} | {r['с_скачивание']} + {r['с'] - r['с_скачивание']:.0f} с")
        for i, n, p, m in r['крупные'][:4]: print(f'      правка {i}: {n} строк, больше всего {m} в {p}')
