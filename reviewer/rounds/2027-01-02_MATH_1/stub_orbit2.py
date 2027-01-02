# Повтор проверки М-06 на данных, которых не видел, когда писал строку: OCDIV-04, 7 голов других производителей, одиннадцать сред вне диапазона.
# Заявка без правды = доля самого частого смещения ответа (ответ − a − b); настоящая точность = доля нулевого смещения.
import numpy as np, sys
sys.argv = ['x']; exec(open('stub_exactnull.py', encoding='utf8').read().split("def fm(D):")[0])
envs = [f'T_X{x}_p3' for x in (19, 29, 39, 49, 59, 69, 79, 89)] + ['L_X9_p3', 'L_X99_p3', 'L_X999_p3']; gap = []; ok = 0; S = []
print('среда | выбрана без меток: точность, заявка | оракул: точность | у скольких голов мода — не ноль')
for e in envs:
    D, s = load(e); T = (D == 0).mean(0); C = []; z = 0
    for k in range(D.shape[1]):
        v, c = np.unique(D[D[:, k] < NC, k], return_counts=True); C.append(c.max() / len(D)); z += v[c.argmax()] != 0
    C = np.array(C); gap += list(C - T); j = C.argmax(); o = T.argmax(); ok += j == o; S.append((T[j], C[j], T[o])); print(f'{e:10s} | {H[j]:9s} {T[j]:.3f} {C[j]:.3f} | {H[o]:9s} {T[o]:.3f} | {z} из 7')
g = np.array(gap); S = np.array(S).mean(0); print(f'пар голова–среда {len(g)}: самообман в среднем {g.mean():.4f}, наибольший {g.max():.4f}; оракул выбран в {ok} средах из {len(envs)}; среднее: точность {S[0]:.3f}, заявка {S[1]:.3f}, оракул {S[2]:.3f}')
