#!/usr/bin/env python3
"""Числа отчёта ТЕНЗОР-01, которых нет в tensor.json (11.12.2026).

- прогоны GitHub Actions: ответ API по каждому номеру и строка ROUND/FINAL в коммите, с которого шёл прогон
  (второй источник для номеров прогонов в отчёте);
- расход разметки: сумма по журналу `labels/journal/tensor_labels.jsonl`;
- мутанты К1 на клетках теста: счёт по `gha_out/tensor_final/k1.json`;
- копии чисел итогового задания, которых нет в папке опыта (время, сводка К1, каппа главной области);
- калибровка ставок опыта: строки 'ТЕНЗОР-01' в `tools/self_calibration.py`, общий итог — первая строка
  `journal/SELF_CALIBRATION.md`.

Вывод — `report/report_numbers.json`. Запуск из корня репозитория:
    python3 experiments/2026-12-10_TENSOR-01/report/report_numbers.py
"""
import ast
import json
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
EXP = os.path.join(ROOT, 'experiments', '2026-12-10_TENSOR-01')
REPO = '131ymm-commits/Neu'
# номер прогона → (задание, ожидаемая строка в коммите прогона)
RUNS = {
    48681237399: ('gha_par/tensor_build.sh', 'ROUND=1'),
    48682681797: ('gha_par/tensor_build.sh', 'ROUND=2'),
    48684192690: ('gha_par/tensor_build.sh', 'ROUND=3'),
    48685473194: ('gha_par/tensor_build.sh', 'ROUND=4'),
    48691520217: ('gha_par/tensor_build.sh', 'ROUND=5'),
    48693765631: ('gha_par/tensor_build.sh', 'ROUND=6'),
    48695912125: ('gha_par/tensor_final.sh', 'FINAL=1'),
}
FIELDS = ('id', 'name', 'head_branch', 'head_sha', 'event', 'status', 'conclusion', 'created_at', 'updated_at')


def sh(*cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout, r.stderr


def runs():
    out = []
    for rid, (script, want) in RUNS.items():
        rc, so, se = sh('gh', 'api', f'repos/{REPO}/actions/runs/{rid}')
        if rc != 0:
            out.append({'id': rid, 'error': se.strip()[:300]})
            continue
        r = json.loads(so)
        rec = {k: r.get(k) for k in FIELDS}
        rc2, src, _ = sh('git', 'show', f"{r['head_sha']}:{script}")
        lines = [ln.strip() for ln in src.splitlines() if re.match(r'^\s*(ROUND|FINAL)=', ln)] if rc2 == 0 else []
        rec.update({'script': script, 'expected_line': want, 'lines_in_commit': lines,
                    'match': rc2 == 0 and want in lines})
        out.append(rec)
    return out


def labels_usage():
    calls = good = out_tokens = thinking = 0
    cost = 0.0
    models = set()
    for line in open(os.path.join(EXP, 'labels', 'journal', 'tensor_labels.jsonl'), encoding='utf-8'):
        r = json.loads(line)
        calls += 1
        good += r.get('final') == 'годный'
        mu = r.get('model_usage_out') or {}
        out_tokens += sum(mu.values())
        models.update(mu)
        thinking += r.get('thinking_tokens') or 0
        cost += (r.get('usage') or {}).get('cost_usd') or 0.0
    return {'calls': calls, 'good': good, 'output_tokens': out_tokens, 'thinking_tokens': thinking,
            'cost_usd': round(cost, 4), 'models': sorted(models)}


def k1_test():
    """Мутанты К1 на клетках теста (файлы клеток — из tensor.json), по вердикту и виду."""
    t = json.load(open(os.path.join(ROOT, 'gha_out', 'tensor_final', 'tensor.json'), encoding='utf-8'))
    k = json.load(open(os.path.join(ROOT, 'gha_out', 'tensor_final', 'k1.json'), encoding='utf-8'))
    files = {c['file']: cid for cid, c in t['cells'].items() if c.get('file')}
    cells, kinds, extra = 0, {}, {}
    for c in k['cells']:
        cid = files.get(c['cell'])
        if cid is None:
            continue
        cells += 1
        for m in c['mutants']:
            key = f"{m['verdict']}|{m['kind']}"
            kinds[key] = kinds.get(key, 0) + 1
            if m['kind'] != 'нужна_или_синтаксис':
                extra.setdefault(cid, []).append(m['mutant'])
    return {'test_cells': cells, 'mutants': sum(kinds.values()), 'by_kind': kinds, 'not_needed_by_cell': extra}


def final_facts():
    """Числа итогового задания, которые отчёт берёт вне tensor.json-мер (копия с путём к источнику)."""
    fin = os.path.join(ROOT, 'gha_out', 'tensor_final')
    t = json.load(open(os.path.join(fin, 'tensor.json'), encoding='utf-8'))
    k = json.load(open(os.path.join(fin, 'k1.json'), encoding='utf-8'))
    tm = json.load(open(os.path.join(fin, 'timing.json'), encoding='utf-8'))
    acc = {cid: c['closure_size'] for cid, c in t['cells'].items() if c.get('accepted')}
    lo, hi = min(acc, key=acc.get), max(acc, key=acc.get)
    return {'source': 'gha_out/tensor_final/{tensor,k1,timing}.json',
            'final_total_s': tm['total_s'], 'k1_summary': k['summary'],
            'L_kappa_main_domain': t['L_kappa_main_domain'], 'L_agree_main_domain': t['L_agree_main_domain'],
            'closure_median_accepted': t['M3_cost']['closure_median_accepted'],
            'closure_min_accepted': {'cell': lo, 'size': acc[lo]},
            'closure_max_accepted': {'cell': hi, 'size': acc[hi]},
            'closure_accepted_n': len(acc)}


def calibration():
    src = open(os.path.join(ROOT, 'tools', 'self_calibration.py'), encoding='utf-8').read()
    rows = [ast.literal_eval(s.strip().rstrip(',')) for s in src.splitlines() if s.strip().startswith("('ТЕНЗОР-01'")]
    num = lambda r: int(r[1].split(':')[0])
    done = [(r[4], r[5]) for r in rows if r[5] is not None]
    n = len(done)
    cells = [r for r in rows if 19 <= num(r) <= 42]
    head = open(os.path.join(ROOT, 'journal', 'SELF_CALIBRATION.md'), encoding='utf-8').read()
    m = re.search(r'Предсказаний с исходом: (\d+)\. Балл Брайера ([0-9.]+)', head)
    s = re.search(r'самообман\s+([−\-0-9.]+)', head)
    return {
        'experiment': {
            'bets': len(rows), 'with_outcome': n,
            'brier': round(sum((p - o) ** 2 for p, o in done) / n, 6),
            'mean_confidence': round(sum(p for p, _ in done) / n, 6),
            'hit_rate': round(sum(o for _, o in done) / n, 6),
            'cells_bets': len(cells), 'cells_sum_p': round(sum(r[4] for r in cells), 4),
            'cells_hits': sum(r[5] for r in cells if r[5] is not None),
            'by_number': {str(num(r)): {'p': r[4], 'outcome': r[5]} for r in rows},
        },
        'overall': {'with_outcome': int(m.group(1)), 'brier': float(m.group(2)),
                    'self_deception': float(s.group(1).replace('−', '-'))} if m and s else None,
    }


def main():
    res = {'runs': runs(), 'labels_usage': labels_usage(), 'k1_test': k1_test(), 'final_facts': final_facts(),
           'calibration': calibration()}
    res['runs_all_match'] = all(r.get('match') for r in res['runs'])
    path = os.path.join(EXP, 'report', 'report_numbers.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({'runs_all_match': res['runs_all_match'], 'labels_usage': res['labels_usage'],
                      'calibration': {k: v for k, v in res['calibration']['experiment'].items() if k != 'by_number'},
                      'overall': res['calibration']['overall']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
