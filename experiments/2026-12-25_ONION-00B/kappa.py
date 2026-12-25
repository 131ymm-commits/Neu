#!/usr/bin/env python3
"""ONION-00B: во сколько раз строка перемены дороже строки с нуля - прикидка по чужим данным, написана до чтения чисел замера.
Модели и задачи в двух источниках разные, поэтому это порядок величины, а не измерение: само K меряет пилот ONION-01.
С нуля - 2511.04064, таблица 3 (E2EDevBench: программа по списку требований, агент целиком). Перемена - 2511.13646, таблица 1 (исправления SWE-bench Verified, доллары на попытку);
добавленных строк в образцовом исправлении - 2609.21190, таблица состава SWE-bench Verified (среднее 9,94). Тексты трёх мест прочитаны полностью."""
import json, os
SCRATCH = {'Single, Flash': (6.67, 533.10), 'Single, Pro': (6.48, 209.02), 'DT, Flash': (6.22, 307.96), 'DT, Pro': (7.05, 328.28), 'DDT, Flash': (5.86, 340.86), 'DDT, Pro': (4.85, 344.92)}   # доллары, строк кода
FIX = {'mini, GPT-5': (.28, 65.0), 'mini, Claude 4.5 Sonnet': (.56, 70.6), 'mini, Gemini 3 Pro': (.46, 74.2), 'Live, GPT-5': (.27, 68.4), 'Live, Claude 4.5 Sonnet': (.68, 75.4), 'Live, Gemini 3 Pro': (.48, 77.4)}   # доллары на попытку, решено %
ADDED = 9.94

def span():
    a = [c / n for c, n in SCRATCH.values()]; b = [c / ADDED for c, _ in FIX.values()]; s = [c / ADDED / (r / 100) for c, r in FIX.values()]
    return {'с_нуля_за_строку': [min(a), max(a)], 'перемена_за_строку': [min(b), max(b)], 'перемена_за_строку_решённой': [min(s), max(s)], 'K': [min(b) / max(a), max(b) / min(a)], 'K_по_решённым': [min(s) / max(a), max(s) / min(a)]}

if __name__ == '__main__':
    R = span(); json.dump(R, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kappa.json'), 'w'), ensure_ascii=False, indent=1)
    for k, v in R.items(): print(k, ' - '.join(f'{x:.4f}' for x in v))
