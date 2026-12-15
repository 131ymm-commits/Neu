#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Послужной список Независимого проверяющего (reviewer/track.jsonl): раунды, находки, вердикты, его калибровка.
Слова автора 15.12.2026: «Мне нравится независимый проверяющий. Сделай его постоянно живущей сущностью.»
и «Правило про мутантов запиши. И вообще мне нравится этот подход. Его нужно реализовывать постоянно.»

Строки (только дописываются):
  op=round   — пишет проверяющий: находки с его уверенностью p (что находка верна);
  op=verdict — пишет автор кода после проверки находки: верно | частично | неверно | не проверено;
  op=history — раунды до 15.12.2026, собранные из отчётов; уверенности p там нет, вердикт — как записан в отчёте.
Брайер его уверенности: верно = 1, частично = 0,5, неверно = 0; «не проверено» и находки без вердикта не считаются.

  python3 tools/reviewer_track.py            сводка
  python3 tools/reviewer_track.py --brief    одна строка (хук начала сессии)
  python3 tools/reviewer_track.py --open     находки без вердикта
  python3 tools/reviewer_track.py --json F   сводка в json (числа отчёта — из json)"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TRACK = os.path.join(ROOT, 'reviewer', 'track.jsonl')
SCORE = {'верно': 1.0, 'частично': 0.5, 'неверно': 0.0}
VERDICTS = ('верно', 'частично', 'неверно', 'не проверено')


def load(path=TRACK):
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]


def key(exp, rnd, fid):
    return (str(exp), str(rnd), str(fid))


def build(rows):
    """Раунды и находки; вердикт находки — последняя строка op=verdict с тем же (опыт, раунд, id), у history — свой."""
    rounds = [r for r in rows if r.get('op') in ('round', 'history')]
    ver = {}
    for r in rows:
        if r.get('op') == 'verdict':
            assert r.get('verdict') in VERDICTS, f"вердикт {r.get('verdict')!r} не из {VERDICTS}"
            ver[key(r.get('experiment'), r.get('round'), r.get('id'))] = r
    finds = []
    for r in rounds:
        for f in r.get('findings') or []:
            v = ver.get(key(r.get('experiment'), r.get('round'), f.get('id')))
            verdict = v['verdict'] if v else (f.get('verdict') if r.get('op') == 'history' else None)
            finds.append(dict(op=r['op'], experiment=r.get('experiment'), round=r.get('round'), id=f.get('id'),
                              p=f.get('p'), short=f.get('short', ''), verdict=verdict,
                              harm=(v or {}).get('harm', f.get('harm'))))
    return rounds, finds


def summary(rows):
    rounds, finds = build(rows)
    judged = [f for f in finds if f['verdict'] in SCORE]
    scored = [f for f in judged if isinstance(f['p'], (int, float))]
    out = {
        'раундов': len(rounds),
        'из них живых (с 15.12.2026)': sum(1 for r in rounds if r['op'] == 'round'),
        'мутантов': sum(int(r.get('mutants') or 0) for r in rounds),
        'живых мутантов на самопроверке автора': sum(int(r.get('alive_on_author') or 0) for r in rounds),
        'находок': len(finds),
        'вердикты': {v: sum(1 for f in finds if f['verdict'] == v) for v in VERDICTS},
        'без вердикта': sum(1 for f in finds if f['verdict'] is None),
        'доля верных среди проверенных': round(sum(SCORE[f['verdict']] == 1.0 for f in judged) / len(judged), 4) if judged else None,
    }
    if scored:
        out['Брайер уверенности'] = round(sum((f['p'] - SCORE[f['verdict']]) ** 2 for f in scored) / len(scored), 4)
        out['находок с уверенностью и вердиктом'] = len(scored)
        out['средняя уверенность'] = round(sum(f['p'] for f in scored) / len(scored), 4)
        out['средний исход'] = round(sum(SCORE[f['verdict']] for f in scored) / len(scored), 4)
    return out, finds


def main(argv):
    rows = load()
    s, finds = summary(rows)
    if '--brief' in argv:
        if not rows:
            print('  проверяющий: послужной список пуст (reviewer/track.jsonl)')
            return
        b = f", Брайер {s['Брайер уверенности']} на {s['находок с уверенностью и вердиктом']}" if 'Брайер уверенности' in s else ''
        print(f"  проверяющий: раундов {s['раундов']}, находок {s['находок']}, верно {s['вердикты']['верно']}, "
              f"неверно {s['вердикты']['неверно']}, без вердикта {s['без вердикта']}{b} (reviewer/track.jsonl)")
        return
    if '--open' in argv:
        for f in finds:
            if f['verdict'] is None:
                print(f"{f['experiment']} раунд {f['round']} № {f['id']}: {f['short']} (p {f['p']})")
        return
    if '--json' in argv:
        json.dump(s, open(argv[argv.index('--json') + 1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(sys.argv[1:])
