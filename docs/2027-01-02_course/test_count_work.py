#!/usr/bin/env python3
"""Проверка count_work.py на игрушечном репозитории с известным ответом. Запуск: python3 -B docs/2027-01-02_course/test_count_work.py [ФАЙЛ]"""
import contextlib
import datetime
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('cw', os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, 'count_work.py'))
cw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cw)
bad = 0


def ok(name, cond, got=''):
    global bad
    bad += not cond
    print(('да  ' if cond else 'НЕТ ') + name + ('' if cond else f' — вышло: {got}'))


COMMITS = [  # (день, тема, файлы)
    ('2026-10-01', 'раньше окна', ['experiments/2026-10-01_LINUX-00/a']),
    ('2026-10-02', 'тренер', ['games/Dota2_VoiceCoach/a.txt']),
    ('2026-10-03', 'игра', ['experiments/2026-10-01_PLAY-01/a']),
    ('2026-10-14', 'судья', ['experiments/2026-10-07_SELECT-01/a']),
    ('2026-10-14', 'судья и ядро', ['experiments/2026-10-07_SELECT-01/b', 'experiments/2026-11-17_LINUX-01/a']),
    ('2026-10-14', 'голоса', ['experiments/2026-10-09_HIVE-09/a']),
    ('2026-10-15', 'журнал', ['journal/a.md']),
    ('2026-10-15', 'Прогон GitHub Actions: linux', ['experiments/2026-11-17_LINUX-01/b']),
    ('2026-10-15', 'новое имя', ['experiments/2026-10-15_НЕЧТО-01/a']),
]
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
    subprocess.run(['git', 'init', '-q', '.'], check=True)
    for day, msg, files in COMMITS:
        for f in files:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, 'a').write(msg)
        subprocess.run(['git', 'add', '-A'], check=True)
        subprocess.run(['git', 'commit', '-q', '-m', msg], check=True,
                       env=dict(env, GIT_AUTHOR_DATE=day + 'T12:00:00+0000', GIT_COMMITTER_DATE=day + 'T12:00:00+0000'))
    sys.argv = ['x', '--json', 'r.json', '--until', '2026-10-15']
    with contextlib.redirect_stdout(io.StringIO()) as out:
        cw.main()
    r = json.load(open('r.json', encoding='utf-8'))
    p = {x['from']: x for x in r['periods']}
    ok('1–12 октября: три коммита, всё стороннее', (p['2026-10-01']['lined'], p['2026-10-01']['side_pct']) == (3, 100), p['2026-10-01'])
    x = p['2026-10-13']
    ok('с 13 октября: три коммита; оценщик 1,5, с головами 2,5, стороннее 0,5',
       (x['lined'], x['main_pct'], x['osnova_pct'], x['side_pct']) == (3, 50, 83.3, 16.7), x)
    ok('журнал и машина в долях не участвуют', r['all']['lined'] == 6 and r['machine_commits'] == 1 and r['work_commits'] == 8, (r['all'], r['work_commits']))
    ok('папка games/ сосчитана отдельно', r['games_folder_only'] == {'все': 1, 'Dota': 1}, r['games_folder_only'])
    ok('имя без линии названо', r['unknown'] == {'НЕЧТО-01': 1}, r['unknown'])
    ok('пустой период не падает', p['2026-11-16'] == {'from': '2026-11-16', 'to': '2026-11-22', 'lined': 0}, p['2026-11-16'])
    day = datetime.date(2026, 10, 15)
    b = cw.brief(today=day, few=1)                                  # 2–15 октября: 5 коммитов, оценщик 1,5, головы вместе 1, стороннее 2,5
    ok('две недели: поровну — без предупреждения',
       'оценщик 30 %, работа голов вместе 20 %, сторонние линии 50 %' in b and 'ПОЛОВИНЫ' not in b, b)
    b = cw.brief(today=datetime.date(2026, 10, 14), few=1)           # 1–14 октября: 6 коммитов, стороннее 3,5
    ok('больше половины — предупреждение', 'сторонние линии 58 %' in b and 'БОЛЬШЕ ПОЛОВИНЫ' in b, b)
    ok('имя без линии названо и в строке', 'НЕЧТО-01' in cw.brief(today=day, few=1), cw.brief(today=day, few=1))
    ok('мало коммитов — доли не считаются', 'мало (5)' in cw.brief(today=day) and '%' not in cw.brief(today=day), cw.brief(today=day))
    ok('будущее в счёт не идёт', 'НЕЧТО' not in cw.brief(today=datetime.date(2026, 10, 14), few=1), '')
    os.chdir(HERE)
print('не прошло:', bad)
sys.exit(bad > 0)
