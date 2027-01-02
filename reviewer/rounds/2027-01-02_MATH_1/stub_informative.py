# Какая доля задач может что-то сказать тесту с нулём N3c? Статистика «ложное большинство» постоянна на орбите группы перестановок, если
# верных голов c <= 1 (тогда она 1 при любом совпадении) или неверных числовых m < c (тогда 0). Информативны только задачи с c >= 2 и m >= c.
import numpy as np, sys
sys.argv = ['x']; exec(open('stub_exactnull.py', encoding='utf8').read().split("rng = np.random.default_rng(5)")[0])
envs = [f'T_X{x}_p3' for x in (19, 29, 39, 49, 59, 69, 79, 89)] + ['L_X9_p3', 'L_X99_p3', 'L_X999_p3']
print('среда  задач  информативных  F  F0 точно  наибольший возможный прирост Δ')
for e in envs:
    D, s = load(e); c = (D == 0).sum(1); m = ((D != 0) & (D < NC)).sum(1); inf = (c >= 2) & (m >= c); F = fm(D).mean(); F0 = exact(D, s)
    print(f'{e:10s} {len(D):5d}  {inf.mean():.3f}  {F:.4f}  {F0:.4f}  {(inf & ~fm(D)).mean():.3f}')
