#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05: заглушки вывода 168 заданий test7 и 2 повторов — для сухого прогона задания анализа `jobs/distill05_sum_test.sh`
(повтор 2 критика 29.11, Н1; урок ERRORS № 233). По заглушке критика повтора 2 (`gen_answers.py`).
Ответ: 70 % верно; остальное — сумма + смещение: у OLMo 70 % ±10k и 30 % ±k (Δ1* < 0), у прочих поровну. Ответов настоящих голов
здесь нет: это только проверка цепочки.
  python3 dry_answers_d5.py КОРЕНЬ [--fail olmo1_T_X179_p3]   — с --fail вывод этого задания содержит error вместо cols"""
import json
import os
import sys

import numpy as np

ROOT = os.path.abspath(sys.argv[1])
FAIL = sys.argv[sys.argv.index('--fail') + 1] if '--fail' in sys.argv else None
sys.path.insert(0, os.path.join(ROOT, 'experiments/2026-11-25_DISTILL-05'))
sys.path.insert(0, os.path.join(ROOT, 'experiments/2026-11-16_OCDIV-01'))
import distill05_extract as X5  # noqa: E402
import make_jobs_d5 as MJ  # noqa: E402
import ocdiv  # noqa: E402

envs = {e['name']: e for e in X5.envs_d5('test7')}
rng = np.random.default_rng(5)


def out_of(nm, env):
    repo, rev = ocdiv.CROWD[nm].split('@')
    e = envs[env]
    ans = []
    for q in e['problems']:
        s = q['sum']
        if rng.random() < 0.7:
            ans.append(s)
            continue
        k = int(rng.integers(1, 10)) * (1 if rng.random() < 0.5 else -1)
        tens = rng.random() < (0.7 if nm.startswith('OLMo') else 0.5)
        ans.append(s + (10 * k if tens else k))
    res = dict(experiment='DISTILL-05', phase='test7', model=repo, limit=0,
               envs=[dict(name=e['name'], family=e['family'], X=e['X'], p=e['p'], max_new=e['max_new'], n=len(e['problems']), idx=e['idx'],
                          keys=[[q['a'], q['b']] for q in e['problems']], prompt_sha256=X5.X2.DX.prompt_sha(e['prompt_head']))])
    res.update(repo=repo, revision=rev, commit=rev, load_seconds=1.0, load_errors=[], seconds=1.0, seconds_env={env: 1.0},
               cols={env: dict(answer=ans, correct=[int(a == q['sum']) for a, q in zip(ans, e['problems'])], logp=[-1.0] * len(ans),
                               n_tok=[5] * len(ans), text_none={})},
               versions=dict(python='3.13', torch='x', transformers='x', numpy='x'), cpus=4, machine='x', cpu_model='x', pip_freeze=[])
    return res


def main():
    jobs = [(f'distill05_test_{MJ.KEY[nm]}_{env}', nm, env) for nm, env in MJ.all_jobs()]
    jobs += [(f'distill05_rep_{MJ.KEY[nm]}_{env}', nm, env) for nm, env in (('Falcon3-1B-Instruct', 'T_X339_p3'), ('OLMo-2-0425-1B-Instruct', 'T_X179_p3'))]
    for name, nm, env in jobs:
        d = os.path.join(ROOT, 'gha_out', name)
        os.makedirs(d, exist_ok=True)
        r = out_of(nm, env)
        if FAIL and name == f'distill05_test_{FAIL}':
            r = {k: v for k, v in r.items() if k != 'cols'} | dict(error='OSError: стоп-заглушка: загрузка не удалась')
        json.dump(r, open(os.path.join(d, f'answers_{nm}.json'), 'w', encoding='utf-8'))
    print('заглушек:', len(jobs), '| сбой:', FAIL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
