#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05 «ТОКЕН-ОПЕРАТОРЫ», короткая проверка (решение автора): доли масштабов «прочих» смещений по каждой голове на пятизначных
суммах. «Прочий» ответ — числовой, неверный, не потеря переносов (`explore_d4.classify`). Масштаб смещения d — наибольшая степень 10,
делящая |d| (explore_d5.scale): 0 — единицы, 1 — десятки, 2 — сотни.
  Мера головы в среде — разность долей масштабов среди её «прочих» (решающая — Δ1* = s1 − s10 на слое, ниже). Механизм «соседний кусок»
  у OLMo (куски по три цифры) предсказывает для пятизначной суммы ±100k от первого куска и ±k от второго (HYPOTHESIS.md, строки 19–20).
  Интервал среды — бутстреп по задачам (строки одни для всех голов); правило по средам — часть А (M4 среднего сред: точка ± z · ст. откл.
  повторов среднего) и часть Б (t по средам против t(1 − уровень; m − 1)), как distill02.family_rule, но с уровнем как параметром.
  Варианты меры (совет 80; повтор 1 критика 29.11): 'star1' — решающая Δ1* = s1 − s10 на слое без переноса в разряды 1 и 2. На слое
  первый кусок суммы у OLMo — копия первого куска a, и механизм проверяется по второму куску: он предсказывает ±k, то есть масштаб 1
  (HYPOTHESIS.md, строки 19–20). Контраст C1* = s1(OLMo) − среднее s1 голов CONTRAST_SET. 'star' — Δ* = s100 − s10 на слое (ошибки
  копирования первого куска; описательно). 'old1', 'old' — те же меры по всем пятизначным суммам: в потерю переноса уходят и −10, и −100,
  направление смещения не определено (ERRORS № 246; описательно). 'all' — Δ по всем неверным числовым ответам (описательно).
  python3 scales_d5.py pilot ВЫХОД.json SPEC.json   — уже виденные пятизначные суммы: меры, мощность для сред теста (TEST_ENVS)
  python3 scales_d5.py test ВЫХОД.json SPEC.json    — тест (константы PREREG)
SPEC: {"sets": {имя: [папки сборок]}}; учитываются только задачи с пятизначной суммой."""
import hashlib
import json
import os
import sys
import time

import numpy as np
from scipy.stats import norm, t as student_t

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'experiments', '2026-11-19_DISTILL-04'))
import explore_d4 as XE  # noqa: E402
import explore_d5 as X5  # noqa: E402

D2 = XE.D2
OLMO = 'OLMo-2-0425-1B-Instruct'
HEADS = ('Falcon3-1B-Instruct', 'OLMo-2-0425-1B-Instruct', 'Qwen2.5-0.5B-Instruct', 'Qwen2.5-1.5B-Instruct', 'SmolLM2-1.7B-Instruct',
         'SmolLM2-360M-Instruct', 'TinyLlama-1.1B-Chat-v1.0')
N_DIGITS = 5
MIN_OTHER = 30                     # голова входит в среду, если у неё не меньше 30 «прочих» ответов
LEVEL = 0.0025                     # на сторону: Р1 OLMo (главное, HYPOTHESIS П1) и Р2; шесть контрольных голов (П2) — LEVEL / 6 (Бонферрони)
TEST_ENVS = tuple(f'T_X{x}_p3' for x in (119, 129, 149, 159, 179, 189, 199, 209,            # = distill05_extract.TEST7_X (сверяет тест)
                                         219, 229, 239, 249, 259, 269, 279, 289, 299, 309, 319, 329, 339, 349, 359, 369))
B_TEST, SEED = 4000, 9_950_000
# PREREG §4–§6: решающая мера — 'star1' (по построению, повтор 1 критика 29.11); правило активности и состав контраста — по пилоту 3
# (правило «Пилот и мощность», 29.11.2026; prereg_numbers_d5.py --pilot3 сверяет). До пилота 3 — None: анализ теста не идёт (замок в main).
DECISIVE = 'star1'
RULES_ACTIVE = {"Р1:Falcon3-1B-Instruct": False, "Р1:OLMo-2-0425-1B-Instruct": True, "Р1:Qwen2.5-0.5B-Instruct": False, "Р1:Qwen2.5-1.5B-Instruct": False, "Р1:SmolLM2-1.7B-Instruct": False, "Р1:SmolLM2-360M-Instruct": False, "Р1:TinyLlama-1.1B-Chat-v1.0": False, "Р2": True}   # = expect_d5.json (разбор пилота 3, p3sum2)
CONTRAST_SET = ["Falcon3-1B-Instruct", "SmolLM2-360M-Instruct", "TinyLlama-1.1B-Chat-v1.0"]   # = expect_d5.json (разбор пилота 3, p3sum2)


def level_of(key):
    """Уровень на сторону: Р1 OLMo и Р2 — LEVEL; Р1 шести контрольных голов — LEVEL / 6."""
    return LEVEL if key in ('Р2', f'Р1:{OLMO}') else LEVEL / 6


VARIANTS = ('star1', 'star', 'old1', 'old', 'all')
NUM = {'star1': 0, 'old1': 0, 'star': 2, 'old': 2, 'all': 2}     # мера = s[NUM] − s10; масштабы: 0 — единицы, 1 — десятки, 2 — сотни
STRATUM = ('star1', 'star')


def in_stratum(it):
    """Слой без переноса в разряды десятков и сотен (совет 80): задаётся только по (a, b)."""
    return not (set(XE.carry_positions(it['a'], it['b'])) & {1, 2})


def rows(items, offs_by_head, variant='old'):
    """Задачи с пятизначной суммой (у 'star' — только слой без переноса); по головам — метка ответа меры («прочий»; у 'all' — любой
    неверный числовой) и масштаб смещения (−1 — не входит)."""
    keep = [i for i, it in enumerate(items) if len(str(it['sum'])) == N_DIGITS and (variant not in STRATUM or in_stratum(it))]
    oth = {h: np.zeros(len(keep), bool) for h in offs_by_head}
    sc = {h: np.full(len(keep), -1) for h in offs_by_head}
    take = ('other', 'lost') if variant == 'all' else ('other',)
    for h, o in offs_by_head.items():
        for j, i in enumerate(keep):
            if XE.classify(items[i], o[i]) in take:
                oth[h][j] = True
                sc[h][j] = X5.scale(o[i])
    return dict(n=len(keep), other=oth, scale=sc, variant=variant)


def shares(R, W):
    """Доли масштабов 1, 10, 100 среди «прочих» каждой головы при весах задач W (строки — точка или повторы бутстрепа)."""
    out = {}
    for h in R['other']:
        o = R['other'][h].astype(float)
        den = W @ o
        with np.errstate(invalid='ignore', divide='ignore'):
            out[h] = {k: (W @ (R['scale'][h] == k).astype(float)) / den for k in (0, 1, 2)}
            out[h]['ge3'] = (W @ (R['scale'][h] >= 3).astype(float)) / den
        out[h]['n_other'] = den
    return out


def env_measures(R, B, rng, heads, num=2, cset=None):
    """Точка и повторы: мера s[num] − s10 по головам и контраст s[num](OLMo) − среднее s[num] голов контраста. Голова с < MIN_OTHER
    «прочих» в среде — NaN. cset — постоянный состав контраста (CONTRAST_SET): контраст определён, только если все его головы есть в
    среде (проверка 29.11, Ж1); cset = None — все головы с ≥ MIN_OTHER (пилот)."""
    n = R['n']
    W = np.vstack([np.ones((1, n)), np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(B)]).astype(float)])
    S = shares(R, W)
    ok = {h: R['other'][h].sum() >= MIN_OTHER for h in heads}
    delta = {h: (S[h][num] - S[h][1]) if ok[h] else np.full(B + 1, np.nan) for h in heads}
    six = [h for h in heads if h != OLMO and ok[h]] if cset is None else (list(cset) if all(ok.get(h, False) for h in cset) else [])
    c = (S[OLMO][num] - np.mean([S[h][num] for h in six], axis=0)) if (ok.get(OLMO, False) and six) else np.full(B + 1, np.nan)
    sh = {h: {str(k): float(S[h][k][0]) for k in (0, 1, 2)} | dict(ge3=float(S[h]['ge3'][0]), n_other=int(R['other'][h].sum())) for h in heads}
    return dict(delta={h: v for h, v in delta.items()}, contrast=c, shares=sh)


def rule(points, boots, level, part_b=True):
    """Правило по средам (как distill02.family_rule): А — точка среднего сред ± z(уровень) · ст. откл. повторов среднего; Б — t по средам
    против t(1 − уровень; m − 1). «больше» / «меньше» — А и Б в одну сторону; только А — «в среднем этих сред: …»; иначе «не решено»."""
    names = [n for n in points if np.isfinite(points[n])]
    m = len(names)
    if m < 2:
        return dict(verdict='не решено', m=m)
    x = np.array([points[n] for n in names])
    bm = np.nanmean(np.stack([boots[n] for n in names]), axis=0)
    mean, sd = float(x.mean()), float(np.nanstd(bm, ddof=1))
    z = float(norm.ppf(1 - level))
    lo, hi = mean - z * sd, mean + z * sd
    sdx = float(x.std(ddof=1))
    # нулевой разброс точек при ненулевом среднем — сильнейшее свидетельство, а не «не определено» (проверка 29.11, мелочь)
    tt = float(mean / (sdx / np.sqrt(m))) if sdx > 0 else (float(np.sign(mean)) * float('inf') if mean != 0 else float('nan'))
    crit = float(student_t.ppf(1 - level, m - 1))
    a_up, a_dn = lo > 0, hi < 0
    b_up, b_dn = (tt > crit, tt < -crit) if part_b else (True, True)
    if a_up and b_up:
        v = 'больше'
    elif a_dn and b_dn:
        v = 'меньше'
    elif a_up or a_dn:
        v = 'в среднем этих сред: ' + ('больше' if a_up else 'меньше') + ' (на новые среды не переносится)'
    else:
        v = 'не решено'
    return dict(verdict=v, mean=mean, ci=[lo, hi], boot_sd=sd, t=tt, crit=crit, z=z, m=m, level=level, by_env={n: float(points[n]) for n in names})


def power(points, sds, m, level, n=200_000, seed=SEED + 7):
    """Модель «новая среда» (как ocdiv4.power_entry4): точка среды ~ N(μ, τ² + s²); μ, τ, s — из пилота."""
    x, sp = np.asarray(points, float), np.asarray(sds, float)
    ok = np.isfinite(x) & np.isfinite(sp)
    x, sp = x[ok], sp[ok]
    if len(x) < 2:
        return None
    s = float(np.sqrt(np.mean(sp ** 2)))
    tau = float(np.sqrt(max(0.0, x.var(ddof=1) - s ** 2)))
    g = np.random.default_rng(seed)
    X = g.normal(x.mean(), np.sqrt(tau ** 2 + s ** 2), size=(n, m))
    mean, sd = X.mean(1), X.std(1, ddof=1)
    h = norm.ppf(1 - level) * s / np.sqrt(m)
    tt = mean / (sd / np.sqrt(m))
    crit = student_t.ppf(1 - level, m - 1)
    up, dn = (mean - h > 0) & (tt > crit), (mean + h < 0) & (tt < -crit)
    return dict(mu=float(x.mean()), tau=tau, s=s, n_envs=int(len(x)), more=float(up.mean()), less=float(dn.mean()), decisive=float(up.mean() + dn.mean()))


def load(dirs):
    out = []
    for d in dirs:
        out += list(D2.load_merged(d).items())
    return out


def check_heads(dirs):
    """Тест: СТОП, если в сборке не все головы с ответами или есть ошибки загрузки (повтор 2 критика, Н1): сбой задания не должен
    читаться как научный исход «не решено»."""
    for d in dirs:
        meta = json.load(open(os.path.join(d, 'answers.json'), encoding='utf-8'))
        ok = [h for h in meta.get('heads', []) if 'cols' in h]
        errs = meta.get('head_errors') or []
        assert len(ok) == len(HEADS) and not errs, f'СТОП: в сборке {d} голов с ответами {len(ok)} из {len(HEADS)}, ошибок загрузки {len(errs)}'


def _blank(text):
    """Строки констант PREREG заменяются меткой: хеш кода не зависит от их значений (повтор 2 критика, Н3). Константы — по одной строке."""
    import re
    return re.sub(r'^(DECISIVE|RULES_ACTIVE|CONTRAST_SET) = .*$', r'\1 = …', text, flags=re.M)


def code_hashes():
    def h(p):
        b = open(p, 'rb').read()
        if os.path.basename(p) == 'scales_d5.py':
            b = _blank(b.decode('utf-8')).encode('utf-8')
        return hashlib.sha256(b).hexdigest()
    return {os.path.basename(p): h(p) for p in (os.path.abspath(__file__), X5.__file__, XE.__file__, D2.__file__)}


def boot_seed(key, v):
    """Зерно бутстрепа среды и варианта: [SEED, первые 8 байт sha256 ключа «набор:среда:номер:вариант»] (distill02._h64). Прежняя
    формула int.from_bytes(ключ) % 2³² брала только первые 4 байта ключа («test»), и все среды получали один поток (ERRORS № 239)."""
    return [SEED, D2._h64(f'{key}:{v}')]


def measure_sets(spec, B, heads, cset=None, strict=False):
    """По каждой среде и варианту меры: точка и повторы бутстрепа (свой поток зёрен на среду и вариант: boot_seed)."""
    res = {}
    for name, dirs in spec['sets'].items():
        for k, (en, env) in enumerate(load(dirs)):
            items, offs = D2.env_table(env)
            hv = {h: offs[h] for h in heads if h in offs}
            assert not strict or len(hv) == len(heads), f'СТОП: в среде {en} голов {len(hv)} из {len(heads)} (повтор 2 критика, Н1)'
            key = f'{name}:{en}:{k}'
            var = {}
            for v in VARIANTS:
                R = rows(items, hv, v)
                if R['n'] == 0:
                    continue
                rng = np.random.default_rng(boot_seed(key, v))
                var[v] = dict(n=R['n'], **env_measures(R, B, rng, [h for h in heads if h in R['other']], NUM[v], cset))
            if var:
                res[key] = dict(env=en, **var)
    return res


def env_view(v):
    return dict(n=v['n'], shares=v['shares'], delta={h: float(v['delta'][h][0]) for h in v['delta']}, contrast=float(v['contrast'][0]))


def main(a):
    t0 = time.time()
    mode, dst, spec = a[0], a[1], json.load(open(a[2], encoding='utf-8'))
    heads = list(HEADS)
    if mode == 'test':
        assert RULES_ACTIVE is not None and CONTRAST_SET is not None and DECISIVE == 'star1', 'константы PREREG не записаны: анализ теста не идёт'
        assert set(RULES_ACTIVE) == set([f'Р1:{h}' for h in HEADS] + ['Р2']), 'RULES_ACTIVE — не все ключи правил (проверка 29.11, Н3)'
    B = int(spec.get('B', B_TEST if mode == 'test' else 400))
    if mode == 'test':
        for dirs in spec['sets'].values():
            check_heads(dirs)
    M = measure_sets(spec, B, heads, CONTRAST_SET if mode == 'test' else spec.get('cset'), strict=(mode == 'test'))   # пилот: проход 2 — с составом контраста
    if mode == 'test':
        names = {v['env']: k for k, v in M.items()}
        miss = [n for n in TEST_ENVS if n not in names]
        assert not miss, f'в тесте нет сред: {miss}'
        assert len(names) == len(M), 'одна среда теста дважды'
        M = {n: M[names[n]] for n in TEST_ENVS}
    out = dict(mode=mode, code=code_hashes(), B=B, seed=SEED, level=LEVEL, min_other=MIN_OTHER, decisive=DECISIVE,
               contrast_set=list(CONTRAST_SET) if mode == 'test' else spec.get('cset'),
               envs={k: dict(env=v['env'], **{var: env_view(v[var]) for var in VARIANTS if var in v}) for k, v in M.items()})
    keys = [f'Р1:{h}' for h in heads] + ['Р2']

    def series(var, key):
        pick = (lambda x: x['contrast']) if key == 'Р2' else (lambda x: x['delta'].get(key[3:]))
        return {n: pick(v[var]) for n, v in M.items() if var in v and pick(v[var]) is not None}
    if mode == 'pilot':
        out['power'] = {}
        for var in ('star1', 'star', 'old1', 'old'):
            out['power'][var] = {}
            for key in keys:
                ser = series(var, key)
                out['power'][var][key] = power([float(x[0]) for x in ser.values()], [float(np.nanstd(x[1:], ddof=1)) for x in ser.values()],
                                               len(TEST_ENVS), level_of(key))
                e = out['power'][var][key]
                print(var, key, {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in (e or {}).items()}, flush=True)
    else:
        out['rules'] = {}
        for var in VARIANTS:
            out['rules'][var] = {}
            for key in keys:
                ser = series(var, key)
                e = rule({n: float(x[0]) for n, x in ser.items()}, {n: x[1:] for n, x in ser.items()}, level_of(key))
                out['rules'][var][key] = dict(e, active=bool(var == DECISIVE and RULES_ACTIVE[key]))
                print(var, key, '|', e['verdict'], '| среднее', round(e.get('mean', float('nan')), 4), flush=True)
        # описательно: план из 8 сред до пилота 2 (X = 119 … 209), обе меры — изменило ли отступление вывод (проверка агента, находка 7)
        out['rules_plan8'] = {}
        for var in ('star1', 'star', 'old'):
            out['rules_plan8'][var] = {}
            for key in keys:
                ser = {n: x for n, x in series(var, key).items() if n in TEST_ENVS[:8]}
                e = rule({n: float(x[0]) for n, x in ser.items()}, {n: x[1:] for n, x in ser.items()}, level_of(key)) if len(ser) >= 2 \
                    else dict(verdict='не определено', n_envs=len(ser))
                out['rules_plan8'][var][key] = dict(e, active=False)
    out['seconds'] = round(time.time() - t0, 1)
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
