#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Заглушки проверки строк о судьях: С-03 (цена выбора по двум вызовам без правды) и С-04 (двое порознь).
Запуск: python3 -B stub_judges.py > stub_judges.out"""
import math
import time

import numpy as np

T0 = time.process_time()
print('== С-03: k = 8 кандидатов, два вызова судьи, шум одного вызова σ = 0,2; выбор по среднему двух оценок')
k, sig, m = 8, 0.2, 300_000


def run(q, b, kind='normal', seed=1, rho_call=0.0):
    """q — правда, b — общая для двух вызовов ошибка судьи. Возвращает: случайная часть самообмана выбранного, полный самообман,
    «цена» по полуразностям (без правды)."""
    r = np.random.default_rng(seed)
    q, b = np.asarray(q, float), np.asarray(b, float)
    if kind == 'normal':
        common = r.normal(size=(1, m, k)) * math.sqrt(rho_call)
        e = sig * (common + math.sqrt(1 - rho_call) * r.normal(size=(2, m, k)))
    else:                                            # скошенный шум: показательный, среднее 0, ст. откл. σ
        e = sig * (r.exponential(size=(2, m, k)) - 1)
    p = (q + b)[None, None, :] + e
    s = p.mean(0)
    j = s.argmax(1)
    i = np.arange(m)
    price = np.maximum(((p[0] - p[1]) / 2).max(1), ((p[1] - p[0]) / 2).max(1)).mean() * 0 + ((p[0] - p[1]) / 2).max(1).mean()
    return float(e.mean(0)[i, j].mean()), float((s[i, j] - q[j]).mean()), float(price)


z = np.zeros(k)
for name, a in (('качество равное, общей ошибки нет', (z, z)),
                ('качество равное, общая ошибка у каждого своя (sd 0,3)', (z, 0.3 * np.array([-1.2, -0.8, -0.4, -0.1, 0.1, 0.5, 0.9, 1.3]))),
                ('один заметно лучше (+1)', (np.r_[1.0, np.zeros(k - 1)], z))):
    x = run(*a)
    print(f'  {name}: случайная часть {x[0]:.4f}, полный самообман {x[1]:.4f}, цена без правды {x[2]:.4f}')
x = run(z, z, 'skew')
print(f'  скошенный шум, качество равное: случайная часть {x[0]:.4f}, цена без правды {x[2]:.4f} (занижает: шум не симметричен)')
x = run(z, z, rho_call=0.5)
print(f'  половина дисперсии шума общая для двух вызовов: полный самообман {x[1]:.4f}, цена без правды {x[2]:.4f} (общее не видно — как и сказано)')

print('== С-04: два судьи порознь, у каждого пропуск ошибки 0,2; общая трудность кандидата с весом ρ')
m = 2_000_000
t = -0.8416212335729143                              # Φ(t) = 0,2
for rho in (0.0, 0.3, 0.6, 1.0):
    r = np.random.default_rng(3)
    d = r.normal(size=m)
    miss = [(math.sqrt(rho) * d + math.sqrt(1 - rho) * r.normal(size=m)) < t for _ in range(3)]
    print(f'  ρ = {rho}: один {miss[0].mean():.3f}, оба {(miss[0] & miss[1]).mean():.3f} (строка: 0,040), трое {(miss[0] & miss[1] & miss[2]).mean():.3f} (строка: 0,008)')
r = np.random.default_rng(4)
E1 = (r.random((6, 40)) < 0.2).astype(float)         # таблица ошибок первого судьи
E2 = E1.copy()                                       # второй ошибается там же
print(f'  ранги при полностью совпавших ошибках: {np.linalg.matrix_rank(E1)} · {np.linalg.matrix_rank(E2)} = ранг произведения Кронекера '
      f'{np.linalg.matrix_rank(np.kron(E1, E2))}; доля общих ошибок {(E1 * E2).mean():.3f} при доле одного {E1.mean():.3f}: ранг о доле не говорит')
print('время процессора, с:', round(time.process_time() - T0, 1))
