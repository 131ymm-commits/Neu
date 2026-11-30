"""KAGGLE-01: завышение выбранного по открытой таблице лидеров Kaggle — меры по соревнованиям.
Показатель — счёт на открытой части теста (по нему команды выбирают подачи); экзамен — счёт той же подачи на закрытой части. Счёт приводится к виду «больше — лучше».
Годные подачи: до срока, оба счёта — числа. Единица проверки — соревнование.
Меры на одно соревнование:
  внутри команды (команды с числом годных подач не меньше 5):
    d = открытый счёт − закрытый счёт подачи; лучшая по показателю подача команды — с наибольшим открытым счётом (при равенстве — самая ранняя);
    G = d лучшей подачи − медиана d остальных подач команды;  z = G / sigma_d, где sigma_d = 1,4826·MAD величины d по всем годным подачам соревнования;
    K1 — медиана z по командам;  K2 — ранговая связь (Спирмен) z с числом подач команды;
    потолок чистого шума: z_max(n) = m(n)·sqrt(1 − p), m(n) — ожидание наибольшего из n стандартных нормальных, p — доля открытой части теста;
    «число независимых выборов» N_eff команды: m(N_eff)·sqrt(1 − p) = z;
    контроли той же мерой: z_priv — для подачи, лучшей по ЗАКРЫТОМУ счёту (команды его не видели: подгонка невозможна, остаётся только выбор по шуму, знак обратный);
    z_last — для последней подачи команды; z_rand — для случайной (должно быть около нуля);
    K2p — связь z_priv с числом подач: при выборе по шуму она отрицательна (больше подач — сильнее выбор, знак обратный),
          а если d растёт вместе с качеством подачи (подгонка или разная трудность частей теста) — положительна, как у K2;
    K4 — подгонка сверх выбора по шуму: z + z_priv·(1 − p)/p. При одном лишь выборе по шуму отношение z к |z_priv| лежит между sqrt((1 − p)/p) и (1 − p)/p,
         поэтому K4 > 0 означает завышение, которого выбор по шуму не объясняет (осторожная оценка: взята верхняя граница отношения).
  по таблице лидеров (команды с годными подачами; у команды берётся её лучшая по показателю подача):
    X, Y — нормальные метки рангов открытого и закрытого счёта этой подачи среди команд; rho — их корреляция;
    верх — десятая часть команд с наибольшим X; i — среднее X у верха; K3 = rho·i − среднее Y у верха (превышение спада над линейным прогнозом).
  python3 kg_analyze.py selftest
  python3 kg_analyze.py <файл выгрузки .pkl> <выход .json>"""
import json, math, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
MIN_SUBS_TEAM = 5; MIN_TEAMS = 100; MIN_TEAMS_WITHIN = 30; TOP = 0.10; SAME_SHARE_MAX = 0.5

def _phi(x): return np.exp(-x * x / 2) / math.sqrt(2 * math.pi)
_GRID = np.linspace(-9, 9, 7201); _CDF = np.array([0.5 * (1 + math.erf(v / math.sqrt(2))) for v in _GRID]); _PDF = _phi(_GRID)
def emax(n):
    """Ожидание наибольшего из n независимых стандартных нормальных (n может быть дробным ≥ 1)."""
    f = _GRID * n * _PDF * np.power(_CDF, n - 1); return float(np.sum((f[1:] + f[:-1]) / 2) * (_GRID[1] - _GRID[0]))
_NS = np.concatenate([np.arange(1, 50, 0.25), np.arange(50, 400, 2.0), np.arange(400, 20001, 50.0)]); _EM = np.array([emax(v) for v in _NS])
def n_eff(z, p):
    """Сколько независимых выборов дало бы такое завышение z при доле открытой части p; z ≤ 0 → 1."""
    t = z / math.sqrt(max(1e-9, 1 - p))
    if not np.isfinite(t) or t <= 0: return 1.0
    return float(np.interp(t, _EM, _NS)) if t < _EM[-1] else float(_NS[-1])

def normal_scores(v):
    """Нормальные метки рангов (средние ранги при равенстве)."""
    v = np.asarray(v, float); order = np.argsort(v, kind='mergesort'); r = np.empty(len(v)); sv = v[order]; i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and sv[j + 1] == sv[i]: j += 1
        r[order[i:j + 1]] = (i + j) / 2 + 1; i = j + 1
    u = (r - 0.5) / len(v)
    return np.interp(u, _CDF, _GRID)

def spearman(a, b):
    a = normal_scores(a); b = normal_scores(b)      # ранговая связь через метки рангов (Ван дер Варден)
    if np.std(a) < 1e-12 or np.std(b) < 1e-12: return float('nan')
    return float(np.corrcoef(a, b)[0, 1])

def competition(pub, priv, team, when, higher, p_public):
    """pub, priv, team, when — массивы по годным подачам одного соревнования; higher — больше ли значит лучше; p_public — доля открытой части (0–1)."""
    s = 1.0 if higher else -1.0; pub = s * np.asarray(pub, float); priv = s * np.asarray(priv, float); team = np.asarray(team); when = np.asarray(when)
    out = dict(subs=int(len(pub)), same_share=float(np.mean(pub == priv)) if len(pub) else None)
    d = pub - priv; med = np.median(d); sig = 1.4826 * float(np.median(np.abs(d - med)))
    order = np.lexsort((when, team)); pub, priv, team, when, d = pub[order], priv[order], team[order], when[order], d[order]
    bounds = np.flatnonzero(np.r_[True, team[1:] != team[:-1], True]); teams = len(bounds) - 1
    out.update(teams=int(teams), sigma_d=sig)
    X, Y, Z, N, ZP, ZL, ZR = [], [], [], [], [], [], []; rr = np.random.default_rng(12345)
    rel = lambda a, b, k: (d[k] - np.median(np.r_[d[a:k], d[k + 1:b]])) / sig
    for a, b in zip(bounds[:-1], bounds[1:]):
        k = a + int(np.argmax(pub[a:b]))                 # первая по времени среди лучших по открытому счёту
        X.append(pub[k]); Y.append(priv[k]); n = b - a
        if n >= MIN_SUBS_TEAM and sig > 0:
            Z.append(rel(a, b, k)); N.append(n)
            ZP.append(rel(a, b, a + int(np.argmax(priv[a:b])))); ZL.append(rel(a, b, b - 1)); ZR.append(rel(a, b, a + int(rr.integers(0, n))))
    X, Y, Z, N, ZP, ZL, ZR = map(np.asarray, (X, Y, Z, N, ZP, ZL, ZR))
    ok = teams >= MIN_TEAMS and out['same_share'] <= SAME_SHARE_MAX and sig > 0
    out['usable'] = bool(ok)
    if not ok: return out
    # внутри команды
    out['teams_within'] = int(len(Z))
    if len(Z) >= MIN_TEAMS_WITHIN:
        zc = np.clip(Z, -20, 20)
        out.update(K1_median_z=float(np.median(Z)), K1_mean_z_clipped=float(np.mean(zc)), K1_share_positive=float(np.mean(Z > 0)), K2_spearman_z_n=spearman(Z, N),
                   median_n=float(np.median(N)), z_ceiling_at_median_n=emax(float(np.median(N))) * math.sqrt(1 - p_public),
                   neff_median=float(np.median([n_eff(z, p_public) for z in Z])), neff_of_median_z=n_eff(float(np.median(Z)), p_public),
                   z_priv_median=float(np.median(ZP)), z_last_median=float(np.median(ZL)), z_rand_median=float(np.median(ZR)),
                   K4_fit_beyond_noise=(float(np.median(Z) * p_public / (1 - p_public) + np.median(ZP)) if p_public <= 0.5 else None),     # шкала §3 PREREG; при p > 0,5 не считается (совет 52)
                   K4_any_p=float(np.median(Z) * min(p_public / (1 - p_public), math.sqrt(p_public / (1 - p_public))) + np.median(ZP)),       # описание: граница max(x, √x) при любом p
                   best_minus_last=float(np.median(Z) - np.median(ZL)), K2p_spearman_zpriv_n=spearman(ZP, N), K2last_spearman_zlast_n=spearman(ZL, N))
        for lo, hi, nm in ((5, 9, '5_9'), (10, 19, '10_19'), (20, 49, '20_49'), (50, 10 ** 9, '50_plus')):
            m = (N >= lo) & (N <= hi)
            if m.sum() >= 10: out[f'z_median_n_{nm}'] = float(np.median(Z[m])); out[f'teams_n_{nm}'] = int(m.sum())
    # по таблице лидеров
    xs, ys = normal_scores(X), normal_scores(Y); rho = float(np.corrcoef(xs, ys)[0, 1]); k = max(10, int(round(TOP * teams))); top = np.argsort(-xs, kind='mergesort')[:k]
    i_top = float(xs[top].mean()); y_top = float(ys[top].mean())
    out.update(rho=rho, top_teams=int(k), i_top=i_top, y_top=y_top, K3_excess=rho * i_top - y_top, gap_top=i_top - y_top, gap_formula=(1 - rho) * i_top)
    return out

def run(path):
    import pandas as pd
    x = pd.read_pickle(path); s = x['subs']; meta = {c['id']: c for c in json.load(open(os.path.join(H, 'competitions_split.json')))['competitions']}
    v = s[(~s.after) & s['pub'].notna() & s['priv'].notna() & np.isfinite(s['pub']) & np.isfinite(s['priv'])]
    res = {}
    for cid, g in v.groupby('CompetitionId'):
        m = meta[int(cid)]; r = competition(g['pub'].values, g['priv'].values, g['TeamId'].values, g['date'].values.astype('datetime64[s]').astype('int64'), m['higher_is_better'], m['public_percent'] / 100)
        r.update(block=m['block'], segment=m['segment'], slug=m['slug'], public_percent=m['public_percent'], deadline=m['deadline']); res[int(cid)] = r
    return res

def selftest():
    ok = []
    def chk(name, cond): ok.append(bool(cond)); print(('  ok  ' if cond else '  ОШИБКА  ') + name)
    chk('ожидание наибольшего: m(1) = 0, m(2) = 0,5642, m(100) = 2,5076', abs(emax(1)) < 1e-6 and abs(emax(2) - 0.5642) < 1e-3 and abs(emax(100) - 2.5076) < 2e-3)
    chk('число выборов обратно к ожиданию: z = m(30)·sqrt(0,7) → 30', abs(n_eff(emax(30) * math.sqrt(0.7), 0.3) - 30) < 0.5 and n_eff(-1.0, 0.3) == 1.0)
    chk('метки рангов симметричны и монотонны', abs(normal_scores([1, 2, 3, 4, 5]).sum()) < 1e-9 and np.all(np.diff(normal_scores([3, 1, 2])[[1, 2, 0]]) > 0))
    r = np.random.default_rng(1)
    def world(teams=400, noise=1.0, spread_q=0.0, team_q=1.0, p=0.3, higher=True, n_fix=None, cheat=0.0):
        P, V, T, W = [], [], [], []
        for t in range(teams):
            n = n_fix or int(r.integers(5, 60)); q0 = r.normal(0, team_q); q = q0 + r.normal(0, spread_q, n)
            e1 = r.normal(0, noise / math.sqrt(p), n); e2 = r.normal(0, noise / math.sqrt(1 - p), n)
            pub = q + e1 + cheat * np.arange(n) / n; priv = q + e2                      # cheat: поздние подачи подогнаны к открытой части
            P += list(pub if higher else -pub); V += list(priv if higher else -priv); T += [t] * n; W += list(range(n))
        return competition(np.array(P), np.array(V), np.array(T), np.array(W), higher, p)
    a = world(noise=1.0, spread_q=0.0, n_fix=20)
    chk('чистый шум, 20 подач равного качества: z близко к потолку m(20)·sqrt(0,7)', abs(a['K1_median_z'] - emax(20) * math.sqrt(0.7)) < 0.15 and abs(a['z_ceiling_at_median_n'] - emax(20) * math.sqrt(0.7)) < 1e-9)
    chk('чистый шум: число независимых выборов близко к 20', 12 < a['neff_of_median_z'] < 30)
    b = world(noise=1.0, spread_q=0.0)
    chk('чистый шум, разное число подач: связь z с числом подач положительна, у контроля по закрытому счёту — отрицательна', b['K2_spearman_z_n'] > 0.15 and b['K2p_spearman_zpriv_n'] < -0.1)
    b2 = world(noise=0.05, spread_q=0.0, cheat=3.0, teams=600)
    chk('подгонка без выбора по шуму: связь с числом подач у обеих мер одного знака (контроль не отрицателен)', b2['K2p_spearman_zpriv_n'] > -0.1)
    c = world(noise=0.05, spread_q=3.0)
    chk('качество подач сильно различается, шум мал: завышение много ниже потолка, выборов мало', c['K1_median_z'] < 0.6 * c['z_ceiling_at_median_n'] and c['neff_of_median_z'] < 8)
    d = world(noise=1.0, spread_q=0.0, higher=False, n_fix=20)
    chk('счёт «меньше — лучше» переворачивается: тот же знак завышения', d['K1_median_z'] > 0.8)
    e = world(noise=0.0001, spread_q=1.0, n_fix=10)
    chk('шума почти нет: sigma_d около нуля, завышение в единицах шума не уходит в бесконечность', e['usable'] and abs(e['K1_median_z']) < 3)
    chk('чистый шум, равное качество: отношение z к |z_priv| близко к sqrt((1 − p)/p) = 1,53; случайная подача — около нуля',
        abs(a['K1_median_z'] / abs(a['z_priv_median']) - math.sqrt(0.7 / 0.3)) < 0.2 and abs(a['z_rand_median']) < 0.1 and a['z_priv_median'] < 0)
    S7 = 0.3 / 0.7     # совет 52: поле K4 переведено в шкалу §3 PREREG (K1·p/(1 − p) + z_priv); прежние допуски 0,12 и 0,3 (старая шкала) умножены на p/(1 − p) при p = 0,3
    c2 = world(noise=0.3, spread_q=3.0, n_fix=20, teams=8000)      # в старой шкале K4 одного соревнования гулял на ±0,05 (четыре повтора: −0,035; 0,065; −0,02; 0,03); в шкале §3 — в S7 раз меньше
    chk('шум при сильно разном качестве подач: отношение около (1 − p)/p = 2,33 (от 1,6 до 3,2), а K4 около нуля', 1.6 < c2['K1_median_z'] / abs(c2['z_priv_median']) < 3.2 and abs(c2['K4_fit_beyond_noise']) < 0.12 * S7)
    ch = world(noise=0.3, spread_q=3.0, n_fix=20, teams=8000, cheat=3.0)
    chk('подгонка под открытую часть (поздние подачи растут только на ней): K4 заметно больше нуля', ch['K4_fit_beyond_noise'] > 0.3 * S7)
    a7 = world(noise=1.0, spread_q=0.0, n_fix=20, p=0.7)          # совет 52: открытая часть больше половины, чистый шум, равное качество
    k4f = a7['K1_median_z'] * 0.7 / 0.3 + a7['z_priv_median']      # формула §3 без исключения: ожидание около 0,82 при ст. ошибке около 0,15 (400 команд)
    chk('p = 0,7: поле K4 не считается; формула §3 при чистом шуме дала бы K4 > 0 — смещение, которое нашёл совет 52', a7['K4_fit_beyond_noise'] is None and k4f > 0.3)
    chk('p = 0,7: описательная граница max(x, √x) снимает смещение — K4_any_p около нуля (ожидание 0, ст. ошибка около 0,11)', abs(a7['K4_any_p']) < 0.4 and a7['K4_any_p'] < k4f)
    chk('p = 0,3: K4_any_p совпадает с K4 (граница одна и та же)', abs(a['K4_any_p'] - a['K4_fit_beyond_noise']) < 1e-12)
    f = world(noise=1.0, spread_q=0.0, team_q=3.0, n_fix=8)
    chk('таблица лидеров, нормальный мир: превышение K3 около нуля; разрыв верха равен формуле', abs(f['K3_excess']) < 0.12 and abs(f['gap_top'] - f['gap_formula'] - f['K3_excess']) < 1e-9)
    chk('верх — десятая часть команд; i верха около 1,75', f['top_teams'] == 40 and 1.6 < f['i_top'] < 1.9)
    g = competition(np.r_[np.zeros(300), 1.0], np.r_[np.zeros(300), 1.0], np.arange(301), np.arange(301), True, 0.3)
    chk('одинаковые открытый и закрытый счёт → соревнование непригодно', g['usable'] is False and g['same_share'] == 1.0)
    h = world(teams=50, n_fix=6)
    chk('меньше 100 команд → непригодно', h['usable'] is False)
    # время: лучшая по показателю при равенстве — самая ранняя
    k = competition(np.array([1.0, 1.0, 0.0, 0.0, 0.0] * 120), np.array([0.0, 5.0, 0.0, 0.0, 0.0] * 120), np.repeat(np.arange(120), 5), np.tile(np.arange(5), 120), True, 0.3)
    chk('при равенстве открытого счёта берётся самая ранняя подача (d = 1, а не −4)', k['K1_median_z'] > 0 if k.get('K1_median_z') is not None else k['sigma_d'] == 0)
    print(f'самопроверка: {sum(ok)} из {len(ok)} пройдено'); return all(ok)

if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] == 'selftest': sys.exit(0 if selftest() else 1)
    assert selftest(), 'самопроверка не пройдена'
    res = run(sys.argv[1]); json.dump(res, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    us = [r for r in res.values() if r.get('usable')]; print('соревнований', len(res), 'пригодных', len(us))
