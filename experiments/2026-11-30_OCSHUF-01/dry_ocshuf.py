#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01: заглушка answers.json размера теста для сухого прогона на раннере (PREPROMPT ред. 4, §3 шаг 6).
9 голов с теми же метками, что HEADS_TEST (модель и ревизия), мир «свои навыки» из test_ocshuf.world; n_id и n_ood задаются.
  python3 dry_ocshuf.py DST_DIR N_ID N_OOD [--drop-head]      пишет DST_DIR/answers.json
--drop-head — без последней головы (проверка останова: «СТОП: нет голов»)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ocshuf as O  # noqa: E402
import test_ocshuf as T  # noqa: E402


def main(a):
    dst, n_id, n_ood = a[0], int(a[1]), int(a[2])
    d = T.world('pos', n_id=n_id, n_ood=n_ood, n_heads=len(O.HEADS), seed=31)
    for h, lab in zip(d['heads'], O.HEADS):
        model, _, rev = lab.partition('@')
        h['model'], h['revision'] = model, (rev or 'main')
    if '--drop-head' in a:
        d['heads'] = d['heads'][:-1]
    os.makedirs(dst, exist_ok=True)
    json.dump(d, open(os.path.join(dst, 'answers.json'), 'w', encoding='utf-8'))
    print(f'заглушка: голов {len(d["heads"])}, задач {n_id} + {n_ood}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
