# Доля моды смещений C' в новом мире — граница точности сверху (T' = P(смещение 0) <= max_o P(смещение o) = C'), меток не нужно.
# Правило: заявка = min(точность головы на ID-метках, C'). По построению самообман не растёт никогда, незнание то же. Сколько это даёт?
# Две семьи голов: 9 голов Pythia (OCSHIFT-01, 10 сред) и 7 голов других производителей (OCDIV-04, 11 сред).
import json, sys, glob, numpy as np
sys.argv = ['x']; src = open('stub_exactnull.py', encoding='utf8').read().split("def fm(D):")[0].replace("return D[m], s[m]", "return D, m"); exec(src)
def pythia():
    d = json.load(open('/home/user/Neu/experiments/2026-11-15_OCSHIFT-01/run/out/answers.json'))
    for env in d['envs']:
        if env['kind'] == 'check' or len(env['problems']) < 500: continue
        P = env['problems']; t = np.array([p['a'] + p['b'] for p in P]); D = np.empty((len(P), len(d['heads'])), np.int64)
        for k, h in enumerate(d['heads']):
            for i, a in enumerate(h['cols'][env['name']]['answer']):
                try: v = int(a) - t[i]; D[i, k] = v if abs(v) < 10 ** 8 else NC + k
                except Exception: D[i, k] = NC + k
        yield env['name'], D, t >= env['bound']
def others():
    for e in [f'T_X{x}_p3' for x in (19, 29, 39, 49, 59, 69, 79, 89)] + ['L_X9_p3', 'L_X99_p3', 'L_X999_p3']: yield (e,) + load(e)
def mode(D): return np.array([np.unique(D[D[:, k] < NC, k], return_counts=True)[1].max() / len(D) for k in range(D.shape[1])])
def run(name, it):
    rows = []; pairs = []; bad = 0
    for e, D, m in it:
        Ti, To, Co = (D[~m] == 0).mean(0), (D[m] == 0).mean(0), mode(D[m]); bad += int((Co < To).sum()); h = int(Ti.argmax())
        rows.append((Ti[h], To[h], Co[h])); pairs += list(zip(Ti, To, Co))
    for lab, v in (('лучшая на ID голова (ONE-BEST)', rows), ('все пары голова–среда', pairs)):
        v = np.array(v); a = np.maximum(0, v[:, 0] - v[:, 1]); b = np.maximum(0, np.minimum(v[:, 0], v[:, 2]) - v[:, 1]); q = 1 - v[:, 1]
        print(f'{name} | {lab}: n={len(v)}; незнание {q.mean():.3f}; самообман: заявка по ID {a.mean():.4f} -> с границей {b.mean():.4f} (снят на {100*(1-b.sum()/a.sum()):.0f} %); ИОИ {(q+a).mean():.3f} -> {(q+b).mean():.3f}; граница сработала в {(v[:,2]<v[:,0]).sum()} из {len(v)}; где стало хуже: {(b>a+1e-12).sum()}')
    print(f'   нарушений T <= C: {bad}')
run('Pythia', pythia()); run('другие головы', others())
