"""Раунд MAIN 2. STREAMS-01: сколько закономерностей заявил перебор и сколько из них проверили.
Данные — gha_out/streams01_score/score.json ветки zealous-carson. Файлов не пишет. Запуск из корня репозитория: python3 -B <этот файл>"""
import json, subprocess
B = 'origin/claude/zealous-carson-87we1s'
d = json.loads(subprocess.run(['git', '--no-optional-locks', 'show', B + ':gha_out/streams01_score/score.json'], capture_output=True, text=True, check=True).stdout)
P = [p for p in d['patterns'] if p['claimed'] and p['kind'] in 'TW']
print('заявлено перебором (окно недели):', len(P))
for k, n in (('W', 'недельный ритм'), ('T', 'рост или падение ряда')):
    Q = [p for p in P if p['kind'] == k]
    print('  %-22s заявлено %d, проверяемо за неделю %d, подтвердилось %d' % (n, len(Q), sum(p['testable'] for p in Q), sum(bool(p['holds']) for p in Q)))
T = [p for p in P if p['kind'] == 'T']
print('  тренды: мощность от %.2f до %.2f; со знаком, обратным заявленному: %s' % (min(p['power'] for p in T), max(p['power'] for p in T),
      ', '.join('%s (z %.1f)' % (p['series'], p['z'] * p['direction']) for p in T if p['diff'] * p['direction'] < 0)))
