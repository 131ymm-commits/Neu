#!/usr/bin/env python3
"""CVO-01: сухой прогон разбора теста (задание cvo01_test_dry). Ответы заглушки помечены stub = True, и analyze_cvo
на них даёт СТОП «ответы заглушки» — это замок. Здесь пометка снимается в копии в памяти, чтобы пройти всю цепочку разбора
на тех же файлах: набор задач, генератор, настройка, K, правила, описательное. Числа вывода — от заглушки, смысла не несут."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_cvo as an  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--items', nargs='+', required=True)
    ap.add_argument('--answers', nargs='+', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    items, ans, n0 = an.load(a.items, a.answers)
    if not ans.get('stub'):
        print('ответы не от заглушки — сухой прогон не для них')
        return 1
    out = an.analyze(items, dict(ans, stub=False), n_boot=2000)
    out['dry'] = dict(note='пометка заглушки снята в копии; числа — от заглушки', n0_items=n0)
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(an.render(out))
    return 1 if out.get('stop') else 0


if __name__ == '__main__':
    sys.exit(main())
