#!/usr/bin/env python3
"""ТЕНЗОР-01, пост-хок (после отчёта и совета 93; вердикт не меняет): клетки, где К1 слеп хотя бы в одном месте.

Правило (из вывода К1, а не из списка по выбору): клетка теста «проверена К1 не полностью», если хотя бы одно удаление её
строки-кандидата принято, а заявленная область осталась (вид «лишняя_строка» в k1.json). Значит, удалённая опора области
продублирована в другой строке (вторая альтернатива `first`, второй `have`, экземпляр из библиотеки), и в этом месте
украшение К1 не увидел бы. Остальные строки-кандидаты таких клеток К1 проверил как обычно.

Меры (поля с суффиксом _posthoc; зарегистрированные S_K1, S_K1_all, U, S_combined_worst не меняются):
- U_posthoc — клетки без полной скрытой проверки: прежние U плюс клетки по правилу;
- S_K1_posthoc — пометки К1 среди остальных клеток;
- S_combined_worst_posthoc — помеченные (S_combined) плюс клетки по правилу, без двойного счёта.

Запуск из корня репозитория:
    python3 experiments/2026-12-10_TENSOR-01/report/posthoc_k1_duplicates.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(EXP))
sys.path.insert(0, EXP)
from recount import clopper_pearson  # noqa: E402  (тот же интервал, что во втором способе)


def prop(k, n):
    lo, hi = clopper_pearson(k, n)
    return {'k': k, 'n': n, 'p': round(k / n, 4) if n else None, 'ci95': [round(lo, 4), round(hi, 4)]}


def main():
    fin = os.path.join(ROOT, 'gha_out', 'tensor_final')
    t = json.load(open(os.path.join(fin, 'tensor.json'), encoding='utf-8'))
    k1 = json.load(open(os.path.join(fin, 'k1.json'), encoding='utf-8'))
    mine = {cid for cid, c in t['cells'].items() if c['accepted'] and not c['external']}
    by_file = {c['file']: cid for cid, c in t['cells'].items() if cid in mine}
    cells = {}
    for c in k1['cells']:
        cid = by_file.get(c['cell'])
        if cid is None:
            continue
        kinds = [m['kind'] for m in c['mutants']]
        cells[cid] = {'candidates': len(kinds),
                      'not_needed': [m['mutant'] for m in c['mutants'] if m['kind'] == 'лишняя_строка'],
                      'needed_or_syntax': kinds.count('нужна_или_синтаксис'),
                      'decorative': c['decorative'], 'testable': c['testable']}
    rule = sorted(cid for cid, c in cells.items() if c['not_needed'])
    n = len(mine)
    rows = {r['id']: r for r in t['S_rows']}          # зарегистрированный счёт S по клеткам (analyze.py)
    comb = {cid for cid, r in rows.items() if r['fail']}
    u_old = {cid for cid, r in rows.items() if r['unchecked']}
    u_new = u_old | set(rule)
    rest = [cid for cid in mine if cid not in u_new]
    s_k1_rest = [cid for cid in rest if cells.get(cid, {}).get('decorative')]
    res = {
        'note': 'пост-хок после отчёта и совета 93; вердикт не меняет; правило — из k1.json (вид «лишняя_строка»)',
        'rule_cells': rule,
        'rule_sites': {cid: cells[cid]['not_needed'] for cid in rule},
        'rule_cells_detail': {cid: {kk: cells[cid][kk] for kk in ('candidates', 'needed_or_syntax')} for cid in rule},
        'S_combined_cells_registered': sorted(comb),
        'U_registered_cells': sorted(u_old),
        'U_posthoc': prop(len(u_new), n),
        'S_K1_posthoc': prop(len(s_k1_rest), len(rest)),
        'S_combined_worst_posthoc': prop(len(comb | u_new), n),
        'S_combined_worst_registered': t['S_combined_worst'],
    }
    out = os.path.join(HERE, 'posthoc_k1_duplicates.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != 'rule_sites'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
