# Оценщик без правды по эквивариантности: f(a+s, b+t) = f(a,b) + s + t. У головы смещение e(x) = ответ − (a+b) сравнивается вдоль орбиты;
# чтобы сравнить два ответа, правда не нужна: A(x') − (сдвиг) против A(x). Заявка головы = доля самого частого смещения в орбите.
# Самообман этой заявки = заявка − точность. Ноль, когда самое частое смещение — ноль; потолок бед — ЭКВИВАРИАНТНЫЕ ошибки (постоянное смещение).
import json, collections, numpy as np
d = json.load(open('/home/user/Neu/experiments/2026-11-15_OCSHIFT-01/run/out/answers.json')); S = []; bad = []
def num(x):
    try: return int(x)
    except Exception: return None
for env in d['envs']:
    if env['kind'] == 'check' or len(env['problems']) < 500: continue
    P = env['problems']; ood = np.array([p['a'] + p['b'] >= env['bound'] for p in P]) if 'bound' in env else np.zeros(len(P), bool)
    row = []
    for h in d['heads']:
        e = [None if num(x) is None else num(x) - p['a'] - p['b'] for x, p in zip(h['cols'][env['name']]['answer'], P)]
        for part, m in (('ID', ~ood), ('OOD', ood)):
            v = [x for x, k in zip(e, m) if k]; c = collections.Counter(x for x in v if x is not None); (off, n), = c.most_common(1) or [(None, 0)]
            S.append((env['name'], h['model'], part, sum(x == 0 for x in v) / len(v), n / len(v), off, len(v)))
for part in ('ID', 'OOD'):
    R = [s for s in S if s[2] == part]; z = [s for s in R if s[5] == 0]
    print(f'{part}: пар голова–среда {len(R)}, задач в части {R[0][6]}; самое частое смещение равно 0 у {len(z)}; точность медиана {np.median([s[3] for s in R]):.3f}; самообман заявки: среднее {np.mean([s[4]-s[3] for s in R]):.4f}, наибольший {max(s[4]-s[3] for s in R):.3f}')
    for s in R:
        if s[5] != 0: print('   эквивариантная ошибка:', s[0], s[1], f'точность {s[3]:.3f}, частое смещение {s[5]} у {s[4]:.3f}')
# выбор лучшей головы в каждой среде по заявке без правды (вне диапазона)
envs = sorted({s[0] for s in S}); out = []
for en in envs:
    R = [s for s in S if s[0] == en and s[2] == 'OOD']; j = max(R, key=lambda s: s[4]); out.append((en, j[1], j[3], j[4], max(s[3] for s in R)))
print('выбор головы без правды, вне диапазона: точность', np.round(np.mean([o[2] for o in out]), 3), 'заявка', np.round(np.mean([o[3] for o in out]), 3), 'оракул', np.round(np.mean([o[4] for o in out]), 3), '| сред, где выбран оракул:', sum(abs(o[2] - o[4]) < 1e-12 for o in out), 'из', len(out))
