#!/usr/bin/env python3
"""CVO-01: сухой прогон разбора теста (задание cvo01_test_dry). Ответы заглушки помечены stub = True, и analyze_cvo
на них даёт СТОП «ответы заглушки» — это замок. Здесь пометка снимается в копии в памяти, чтобы пройти всю цепочку разбора
на тех же файлах: набор задач, генератор, настройка, K, правила, пропуски, описательное. Числа вывода — от заглушки, смысла не несут.
Разбор идёт в двух вариантах замка знаком (П2 и П3 без замка; с замком) и, если замок уже задан в регистрации, — ещё в нём:
до cvo01_power4 REG['sign_lock'] не задан и разбор по регистрации дал бы СТОП, а цепочка должна быть проверена в обоих вариантах.
  --cap-check ФАЙЛ  — проверка прогона с принудительным упором в предел трат (рецензия ae1c97020ef4884ed, п. 7): ни одной
                      записанной задачи, одна отброшена «предел трат внутри задачи», остальные не начаты, потрачено не больше предела."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_cvo as an  # noqa: E402

VARIANTS = {'без замка': {'P2': False, 'P3': False}, 'с замком': {'P2': True, 'P3': True}}


def cap_check(path, n_items):
    d = json.load(open(path, encoding='utf-8'))
    disc = d.get('discarded', [])
    cut = d.get('cut', [])
    ok = (len(d.get('answers', [])) == 0 and len(disc) == 1 and disc[0].get('reason') == 'предел трат внутри задачи'
          and len(cut) == n_items - 1 and float(d.get('spent_usd', 0.0)) <= float(d['cap_usd']) + 1e-12
          and abs(float(disc[0].get('cost', -1.0)) - float(d.get('spent_usd', 0.0))) < 1e-12)
    print(f"упор в предел: записано {len(d.get('answers', []))}, отброшено {[x.get('reason') for x in disc]}, не начато {len(cut)}, "
          f"потрачено {float(d.get('spent_usd', 0.0)):.6f} $ из {float(d['cap_usd']):.6f} $, ожиданий резерва {d.get('budget_waits')} — "
          + ('как ожидалось' if ok else 'НЕ как ожидалось'))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--items', nargs='+')
    ap.add_argument('--answers', nargs='+')
    ap.add_argument('--out')
    ap.add_argument('--n-boot', type=int, default=2000)
    ap.add_argument('--cap-check', default=None)
    ap.add_argument('--cap-items', type=int, default=3)
    a = ap.parse_args(argv)
    if a.cap_check:
        return cap_check(a.cap_check, a.cap_items)
    if not (a.items and a.answers and a.out):
        ap.error('нужны --items, --answers и --out')
    items, ans, n0 = an.load(a.items, a.answers)
    if not ans.get('stub'):
        print('ответы не от заглушки — сухой прогон не для них')
        return 1
    regs = {k: dict(an.REG, sign_lock=v) for k, v in VARIANTS.items()}
    if an.REG.get('sign_lock') is not None:
        regs = {'регистрация': an.REG, **regs}
    out = dict(dry=dict(note='пометка заглушки снята в копии; числа — от заглушки', n0_items=n0), variants={})
    rc = 0
    for name, reg in regs.items():
        o = an.analyze(items, dict(ans, stub=False), reg, n_boot=a.n_boot)
        out['variants'][name] = o
        print(f"=== вариант «{name}»: замок знаком {reg['sign_lock']}")
        print(an.render(o))
        rc |= int(bool(o.get('stop')))
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return rc


if __name__ == '__main__':
    sys.exit(main())
