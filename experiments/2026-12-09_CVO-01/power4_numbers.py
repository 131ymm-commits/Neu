#!/usr/bin/env python3
"""CVO-01: числа PREREG §6, §7, §11 и §12 из вывода cvo01_power4 (gha_out/cvo01_power4/power4.json) — скриптом, а не с глаз.

  python3 power4_numbers.py [путь к power4.json] [--use P2,P3]   (вариант: P2 или P2L, P3 или P3L; по умолчанию — lock_decision)

Правила (PREREG, черновик 3; записаны до чтения вывода, коммиты 3b5b102e и a65dc617):
- вариант П2 и П3 — по решению lock_decision (`use` в выводе);
- вес направленного вердикта = log₂(max(P, 1/(sims + 1)) / max(0,0025; наибольшая доля по трём моделям нуля)),
  P — при ±SESOI в сторону вердикта (модель сдвига);
- вес «в пределах SESOI» = log₂(P / ложный уровень): P — наименьшая из трёх моделей нуля, ложный уровень — больший край
  ±SESOI; нулевая доля → 1/(sims + 1);
- итог серии по power4 — сумма наибольших по трём нулям долей направленных вердиктов П2 и П3 плюс 2 · 0,0025 у П1;
- ожидания — 0,95 · max(P, 1/(sims + 1)) в сценарии pilot (поле expect); E10 — p3_gate.expect_better_and_gate.
Только стандартная библиотека."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LEVEL = 0.0025
NULLS = ('0', '0nz', 'swap')
DIRS = {'P2': (('у C меньше', '-SESOI'), ('у C больше', '+SESOI')),
        'P3': (('голосование лучше', '-SESOI'), ('голосование хуже', '+SESOI'))}
SCEN = ('pilot', 'half', '+SESOI', '-SESOI', '0', '0nz', 'swap')


def c(x, nd=4):
    """Десятичная запятая; запись без степени (рецензент, п. 5)."""
    return f'{x:.{nd}f}'.replace('.', ',')


def numbers(rep, use=None):
    """use — вариант П2 и П3 ({'P2': 'P2' | 'P2L', 'P3': 'P3' | 'P3L'}); по умолчанию — решение lock_decision. Отступление
    10.12.2026 (PREREG §6, §8 п. 16): замок для П2 не берётся, use = {'P2': 'P2', 'P3': 'P3'}."""
    sims = rep['sims']
    floor = 1 / (sims + 1)
    sc, dec = rep['scenarios'], rep['decision']
    use = dict(use or rep['use'])
    if use['P3'] != rep['use']['P3']:
        raise SystemExit('вариант П3 другой, чем в выводе: ворота П3 (p3_gate) посчитаны при другом замке — E10 не пересчитать')
    out = dict(decision={r: dict(adopt=dec[r]['adopt'], bits_M4=dec[r]['M4']['bits'], bits_lock=dec[r]['lock']['bits'],
                                 parts={v: dec[r][v]['parts'] for v in ('M4', 'lock')})
                               for r in ('P2', 'P3')},
               use=use, weights={}, null_max={}, series=None)
    series = 2 * LEVEL
    for r in ('P2', 'P3'):
        key = use[r]
        for verdict, alt in DIRS[r]:
            nmax = max(sc[n][key][verdict] for n in NULLS)
            p = sc[alt][key][verdict]
            lvl = max(LEVEL, nmax)
            out['weights'][(r, verdict)] = dict(P=p, at_null=nmax, level=lvl, bits=math.log2(max(p, floor) / lvl))
            out['null_max'][(r, verdict)] = {n: sc[n][key][verdict] for n in NULLS}
            series += nmax
        v = 'в пределах SESOI'
        p = min(sc[n][key][v] for n in NULLS)
        edge = max(sc['+SESOI'][key][v], sc['-SESOI'][key][v])
        out['weights'][(r, v)] = dict(P=p, at_null=edge, level=edge, bits=math.log2(max(p, floor) / max(edge, floor)),
                                      by_null={n: sc[n][key][v] for n in NULLS})
    out['series'] = series
    e = dict(P1=rep['expect']['P1'], **{r: {v: 0.95 * max(x, floor) for v, x in sc['pilot'][use[r]].items()} for r in ('P2', 'P3')})
    out['E'] = [('E1', 'П1 «C больше»', e['P1']['C больше']), ('E2', 'П1 «C меньше»', e['P1']['C меньше']),
                ('E3', 'П1 «в пределах SESOI»', e['P1']['в пределах SESOI']),
                ('E4', 'П2 «у C меньше»', e['P2']['у C меньше']), ('E5', 'П2 «у C больше»', e['P2']['у C больше']),
                ('E6', 'П2 «в пределах SESOI»', e['P2']['в пределах SESOI']),
                ('E7', 'П3 «голосование лучше»', e['P3']['голосование лучше']),
                ('E8', 'П3 «голосование хуже»', e['P3']['голосование хуже']),
                ('E9', 'П3 «в пределах SESOI»', e['P3']['в пределах SESOI']),
                ('E10', 'П3 «голосование лучше» и ворота названия пройдены', rep['p3_gate']['expect_better_and_gate'])]
    return out


def compare(rep, r):
    """Основание отступления (PREREG §6, §8 п. 16): у правила r оба варианта рядом — доли направленных вердиктов в сценариях
    pilot и half (сдвиг к эффекту пилота и к его половине) и при ±SESOI; наибольшие ложные доли по трём нулям и уровень в весе
    (не ниже 0,0025); итог серии по power4 при каждом варианте r (другое правило — как в выводе)."""
    sc, floor = rep['scenarios'], 1 / (rep['sims'] + 1)
    res = {}
    for key in (r, r + 'L'):
        d = {}
        for verdict, alt in DIRS[r]:
            nmax = max(sc[n][key][verdict] for n in NULLS)
            d[verdict] = dict(pilot=sc['pilot'][key][verdict], half=sc['half'][key][verdict], sesoi=sc[alt][key][verdict],
                              null_max=nmax, level=max(LEVEL, nmax),
                              bits_pilot=math.log2(max(sc['pilot'][key][verdict], floor) / max(LEVEL, nmax)))
        use = dict(rep['use'], **{r: key})
        res[key] = dict(dirs=d, series=numbers(rep, use)['series'] if use['P3'] == rep['use']['P3'] else None)
    return res


def tables_md(rep):
    """Таблицы PREREG §6: у П2 и П3 по сценариям доли вердиктов «без замка / с замком»."""
    sc, L = rep['scenarios'], []
    for r in ('P2', 'P3'):
        cols = list(sc['pilot'][r])
        L += ['', f"| {r.replace('P', 'П')}, сценарий | " + ' | '.join(f'«{v}»' for v in cols) + ' |', '|---' * (len(cols) + 1) + '|']
        for s in SCEN:
            L.append(f"| {s.replace('-', '−')} | " + ' | '.join(f"{c(sc[s][r][v])} / {c(sc[s][r + 'L'][v])}" for v in cols) + ' |')
    return L


def render(rep, out):
    sc = rep['scenarios']
    L = [f"power4: N {rep['n_test']}, K {rep['K']}, повторов {rep['sims']}; доли d ≠ 0 в совокупности: П2 {c(rep['nz_share']['P2'])}, "
         f"П3 {c(rep['nz_share']['P3'])}", '', 'Решение о замке знаком (lock_decision):']
    for r in ('P2', 'P3'):
        d = out['decision'][r]
        L.append(f"  {r.replace('P', 'П')}: без замка {c(d['bits_M4'], 3)} бит, с замком {c(d['bits_lock'], 3)} бит → замок "
                 + ('берётся' if d['adopt'] else 'не берётся'))
        for var in ('M4', 'lock'):
            for vv, p in d['parts'][var].items():
                L.append(f"    {var} «{vv}»: мощность {c(p['power'])}, уровень {c(p['level'])} (берётся {c(p['level_used'])}), "
                         f"{c(p['bits'], 3)} бит")
    L += ['', 'Таблица §6 (доли вердиктов; П2/П3 — без замка и с замком):']
    for key in ('P1', 'P2', 'P2L', 'P3', 'P3L'):
        for s in SCEN:
            L.append(f"| {key} | {s} | " + ' | '.join(c(v) for v in sc[s][key].values()) + ' |')
        L.append(f"  (столбцы {key}: " + ', '.join(sc['pilot'][key]) + ')')
    L += ['', 'Таблицы §6 (без замка / с замком):'] + tables_md(rep)
    L += ['', f"Вес опоры §11 (вариант: П2 {out['use']['P2']}, П3 {out['use']['P3']}):"]
    for (r, v), w in out['weights'].items():
        L.append(f"| {r.replace('P', 'П')} | «{v}» | {c(w['P'])} | {c(w['at_null'])} | {c(w['level'])} | {c(w['bits'], 2)} |")
    L += ['', 'Ложные доли направленных вердиктов по трём моделям нуля (вариант §6):']
    for (r, v), d in out['null_max'].items():
        L.append(f"  {r.replace('P', 'П')} «{v}»: " + ', '.join(f'{n} {c(x)}' for n, x in d.items()))
    for r in ('P2', 'P3'):
        w = out['weights'][(r, 'в пределах SESOI')]
        L.append(f"  {r.replace('P', 'П')} «в пределах SESOI» при нуле: " + ', '.join(f'{n} {c(x)}' for n, x in w['by_null'].items())
                 + f"; на краю ±SESOI (больший) {c(w['at_null'])}")
    L.append(f"  итог серии по power4: {c(out['series'])}")
    cm = compare(rep, 'P2')
    L += ['', 'Сравнение вариантов П2 (основание отступления, PREREG §6 и §8 п. 16):']
    for key, x in cm.items():
        top = max(x['dirs'], key=lambda v: x['dirs'][v]['pilot'])          # направление эффекта пилота
        for v, d in x['dirs'].items():
            L.append(f"  {key} «{v}»: pilot {c(d['pilot'])}, half {c(d['half'])}, ±SESOI {c(d['sesoi'])}; ложная доля (наибольшая по "
                     f"трём нулям) {c(d['null_max'])}, уровень в весе {c(d['level'])}"
                     + (f"; вес при доле pilot {c(d['bits_pilot'], 2)} бит" if v == top else ''))
        L.append(f"  {key}: итог серии по power4 {c(x['series'])}")
    L += ['', 'Ожидания (десятичной записью):'] + [f"  {k} — {t}: {x:.7f}".replace('.', ',') for k, t, x in out['E']]
    g = rep['p3_gate']
    L += ['', f"Ворота названия П3 в модели: «лучше» и ворота {c(g['better_and_gate'])}, «лучше» без ворот {c(g['better_no_gate'])}"]
    cp = rep.get('cap')
    if cp:
        L += ['', f"Модель предела трат: средняя цена задачи пилота {c(cp['cost_mean'], 5)} $, CV {c(cp['cost_cv'], 3)}, части "
                  f"{cp['part_sizes']}, пределы {cp['caps']}, граница вызова {c(cp['r_call'], 5)} $"]
        for m in ('boot', 'fixed', 'lognorm'):
            x = cp[m]
            L.append(f"  {m}: старт остановлен хотя бы в одной части {c(x['p_any_cut'])}; отброшены посреди задачи {c(x['p_any_lost'])}; "
                     f"пропусков больше 10 {c(x['p_missing_over_10'])}; в среднем не начато {c(x['mean_cut'], 3)}, отброшено {c(x['mean_lost'], 4)}")
    return '\n'.join(L)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    use = None
    if '--use' in argv:
        i = argv.index('--use')
        use = dict(zip(('P2', 'P3'), argv[i + 1].split(',')))
        argv = argv[:i] + argv[i + 2:]
    fn = argv[0] if argv else os.path.join(ROOT, 'gha_out', 'cvo01_power4', 'power4.json')
    rep = json.load(open(fn, encoding='utf-8'))
    print(render(rep, numbers(rep, use)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
