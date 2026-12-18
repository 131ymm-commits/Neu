# -*- coding: utf-8 -*-
"""Раннер моих мутантов замка на стенде (отдельный git-репозиторий в папке черновиков).
python3 run_mutants_track.py СТЕНД ИСХОДНИК ВЫХОД.json [--mine ПУТЬ_К_МОЕЙ_САМОПРОВЕРКЕ]
Для каждого мутанта: правка входит ровно один раз; мутированный reviewer_track.py кладётся в СТЕНД/tools;
запускается самопроверка автора (код != 0 — убит) и, если дана, моя (то же). Исходник восстанавливается."""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mutants_track import M  # noqa: E402


def run(cmd, cwd):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='1')
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env, timeout=120)
    return p.returncode, (p.stdout + p.stderr)


def main(stand, src, out, mine=None):
    orig = open(src, encoding='utf-8').read()
    target = os.path.join(stand, 'tools', 'reviewer_track.py')
    res = []
    try:
        for mid, old, new, note in M:
            n = orig.count(old)
            if n != 1:
                res.append(dict(id=mid, note=note, error=f'правка входит {n} раз'))
                continue
            open(target, 'w', encoding='utf-8').write(orig.replace(old, new))
            rc_a, o_a = run([sys.executable, 'tools/test_reviewer_track.py'], stand)
            fails_a = [l for l in o_a.splitlines() if l.startswith('FAIL') or 'Traceback' in l or 'Error' in l][:3]
            row = dict(id=mid, note=note, author_killed=rc_a != 0, author_fail=fails_a)
            if mine:
                rc_m, o_m = run([sys.executable, mine, stand], HERE)
                row['mine_killed'] = rc_m != 0
                row['mine_fail'] = [l for l in o_m.splitlines() if l.startswith('FAIL') or 'Traceback' in l][:4]
            res.append(row)
            print(mid, 'автор:', 'убит' if row['author_killed'] else 'ЖИВ', ('| мой: ' + ('убит' if row.get('mine_killed') else 'ЖИВ')) if mine else '', '|', note, flush=True)
    finally:
        open(target, 'w', encoding='utf-8').write(orig)
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    alive = [r['id'] for r in res if 'error' not in r and not r['author_killed']]
    print('мутантов', len(res), 'ошибок применения', sum('error' in r for r in res), 'живы у автора', len(alive), alive)
    if mine:
        both = [r['id'] for r in res if 'error' not in r and not r['author_killed'] and not r.get('mine_killed')]
        print('живы и у автора, и у меня', len(both), both)


if __name__ == '__main__':
    a = sys.argv[1:]
    mine = None
    if '--mine' in a:
        i = a.index('--mine'); mine = a[i + 1]; a = a[:i] + a[i + 2:]
    main(a[0], a[1], a[2], mine)
