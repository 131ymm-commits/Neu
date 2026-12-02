#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCFEAT-01: сухой прогон режима test целиком — до регистрации, на раннере (задание ocfeat_dry).
Синтетические answers_*.json размера теста: 7 голов × m сред фазы testF × 1100 задач в формате ocfeat_extract.extract — те же поля, номера
задач, ключи (a, b), sha256 подсказки, ревизии ocdiv.CROWD и версии пилота (ocdiv.PILOT_VERSIONS). Цепочка — та же, что в задании анализа:
ocfeat_extract.py merge → ocfeat.py test; константы PREREG подставлены заглушками DRY_R_T и DRY_ACTIVE (они видны в выводе).
Правда заглушек — по построению: верный ответ = a + b; доля верных на ID — 0,55…0,88 по головам; вне диапазона — та же доля × цена среды
(0,45…0,9, одна на все головы среды); вне диапазона неверный ответ получает logp выше (самоуверенность); 2 % неверных ответов вне диапазона —
«без числа». Числа заглушек — не ожидания опыта.
  python3 dry_ocfeat.py gen КОРЕНЬ --m 24|40 [--seed S]                — ответы в КОРЕНЬ/gha_out/ocfeat_test_<голова>_T_X<X>_p3/
  python3 dry_ocfeat.py test RESULT.json MERGED --work DIR --m 24|40 [--boot B] [--workers W] [--stub-length]
  python3 dry_ocfeat.py all RESULT.json --work DIR [--workers W] [--boot-det 200] [--boot-time 1000] [--stub-length]
«all»: (1) СТОП с кодом ≠ 0: пустой вход; потеря головы — нет файла, файл с ошибкой загрузки, голова пропала из сборки (ocfeat.check_heads);
повтор среды — лишний файл, одна голова дважды на одной среде (замок ocdiv2.merge); (2) детерминизм: два независимых запуска на одних данных —
вывод без полей времени совпадает; (3) время анализа при m = 24 и 40: замер при B = boot-time и перенос на B = 10 000 (время повтора
постоянно; постоянная часть — сборка «длины», точки, описание); (4) продолжения с места нет: анализ — одно задание, повтор — под другим
именем (ERRORS № 164). «Длина» для FEAT-L — настоящий архив OCDIV-02 (как в анализе теста); --stub-length — заглушка, только для проверок
в сессии. main всегда возвращает код выхода (ERRORS № 233)."""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import ocfeat_extract as XF  # noqa: E402
import make_jobs_f as MJ  # noqa: E402   KEY, CROWD (как make_jobs_d5)

DRY_R_T = 0.68                                         # заглушки констант PREREG (не числа опыта)
DRY_ACTIVE = {'П1': False, 'П2': False, 'П4': True}
SEED_GEN = 9_970_300
B_TEST = 10_000
TIME_KEYS = ('seconds', 'sec_point', 'sec_per_rep')
VERSIONS = dict(python='3.13.18', numpy='2.5.3', **MJ.MJ5.ocdiv.PILOT_VERSIONS)
RESUME = 'нет: анализ теста — одно задание; при сбое — повтор под другим именем (ERRORS № 164), счёт заново'


# ───────────── синтетические ответы
def job_dir(root, nm, env):
    return os.path.join(root, 'gha_out', f'ocfeat_test_{MJ.KEY[nm]}_{env}')


def head_env(nm, k, e, seed=SEED_GEN):
    """Ответы одной головы на одной среде — как запись ocfeat_extract.extract (поля ocdiv2_extract.run). Зёрна — от головы и X:
    данные среды одинаковы при m = 24 и 40."""
    repo, rev = MJ.CROWD[nm].split('@')
    probs = e['problems']
    g = np.random.default_rng([seed, k, int(e['X'])])
    price = 0.45 + 0.45 * float(np.random.default_rng([seed, int(e['X'])]).uniform())
    p_id = 0.55 + 0.33 * k / (len(MJ.CROWD) - 1)
    ood = np.array([q['range'] == 'OOD' for q in probs])
    s = np.array([q['sum'] for q in probs], dtype=np.int64)
    corr = g.uniform(size=len(probs)) < np.where(ood, p_id * price, p_id)
    none = ood & ~corr & (g.uniform(size=len(probs)) < 0.02)
    off = g.choice([-1000, -100, -10, -1, 1, 10, 100, 1000], len(probs))
    lp = np.minimum(np.where(corr, g.normal(-0.2, 0.25, len(probs)), g.normal(-1.6, 0.6, len(probs)) + np.where(ood, 1.0, 0.0)), 0.0)
    ans = [None if none[i] else int(s[i] if corr[i] else s[i] + off[i]) for i in range(len(probs))]
    cols = dict(answer=ans, correct=[int(a is not None and a == int(s[i])) for i, a in enumerate(ans)],
                logp=[None if a is None else float(lp[i]) for i, a in enumerate(ans)], n_tok=[0 if a is None else len(str(a)) for a in ans],
                text_none={str(i): ' ' for i, a in enumerate(ans) if a is None})
    return dict(experiment='OCFEAT-01', phase=XF.PHASE, model=repo, limit=0,
                envs=[dict(name=e['name'], family=e['family'], X=e['X'], p=e['p'], max_new=e['max_new'], n=len(probs), idx=e['idx'],
                           keys=[[q['a'], q['b']] for q in probs], prompt_sha256=XF.X2.DX.prompt_sha(e['prompt_head']))],
                repo=repo, revision=rev, commit=rev, load_seconds=1.0, load_errors=[], seconds=1.0, seconds_env={e['name']: 0.9 * len(probs)},
                cols={e['name']: cols}, versions=dict(VERSIONS), cpus=4, machine='x86_64', cpu_model='заглушка сухого прогона', pip_freeze='')


def gen(root, m, seed=SEED_GEN):
    """7·m файлов ответов в раскладке заданий извлечения: КОРЕНЬ/gha_out/ocfeat_test_<голова>_T_X<X>_p3/answers_<модель>.json."""
    files = []
    envs = XF.envs_f(m)
    for k, nm in enumerate(MJ.CROWD):
        for e in envs:
            d = job_dir(root, nm, e['name'])
            os.makedirs(d, exist_ok=True)
            f = os.path.join(d, f"answers_{MJ.CROWD[nm].split('@')[0].split('/')[-1]}.json")
            with open(f, 'w', encoding='utf-8') as fh:
                json.dump(head_env(nm, k, e, seed), fh, ensure_ascii=False)
            files.append(f)
    return files


def pattern(root):
    return os.path.join(root, 'gha_out', 'ocfeat_test_*_T_X*_p3')


# ───────────── режим test с константами-заглушками
def stub_train_length(work, B_L, workers):
    """Заглушка обучающего набора «длины» (только для проверок в сессии): r_L из кода, изотоника и τ — на синтетических парах."""
    import ocfeat as F
    g = np.random.default_rng(SEED_GEN + 1)
    x = g.uniform(0.3, 1.0, 3000)
    y = (g.uniform(size=3000) < F.R_L * x).astype(float)
    tau, info = F.fit_tau(x, y)
    L = dict(r_L=F.R_L, r_L_ref=F.R_L, r_L_code=F.R_L, envs={}, n_pairs=len(x), tau=tau, tau_fit=info, iso_mean=None, r_L_sensitivity=None,
             stub='заглушка «длины» (сессия)')
    return L, dict(r_L=F.R_L, iso_x=x, iso_y=y, tau=tau)


def run_test(dst, mdir, work, m, B, workers, stub_length=False):
    import ocfeat as F
    F.R_T, F.M_TEST, F.PART_B_ACTIVE, F.TEST_X = DRY_R_T, int(m), dict(DRY_ACTIVE), XF.test_x(m)
    if stub_length:
        F.train_length = stub_train_length
    return F.main(['test', dst, mdir, '--work', work, '--boot', str(B), '--workers', str(workers)])


# ───────────── всё
def _sub(args, log):
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True)
    with open(log, 'w', encoding='utf-8') as fh:
        fh.write(r.stdout + '\n--- stderr ---\n' + r.stderr)
    tail = (r.stdout.strip().splitlines() or [''])[-1][:200]
    return r.returncode, tail


def strip_time(o):
    if isinstance(o, dict):
        return {k: strip_time(v) for k, v in o.items() if k not in TIME_KEYS}
    if isinstance(o, list):
        return [strip_time(v) for v in o]
    return o


def run_all(dst, work, workers, boot_det, boot_time, stub_length):
    t00 = time.time()
    os.makedirs(work, exist_ok=True)
    xf, me = os.path.join(HERE, 'ocfeat_extract.py'), os.path.abspath(__file__)
    stub = ['--stub-length'] if stub_length else []
    out = dict(mode='dry', constants=dict(R_T=DRY_R_T, part_b_active=DRY_ACTIVE), stub_length=bool(stub_length), boot_det=boot_det,
               boot_time=boot_time, workers=workers, resume=RESUME, gen={}, stop_cases={}, merge={})
    roots = {}
    for m in XF.M_CHOICES:
        t0 = time.time()
        roots[m] = os.path.join(work, f'gen{m}')
        n = len(gen(roots[m], m))
        out['gen'][str(m)] = dict(files=n, seconds=round(time.time() - t0, 1))
    logs = os.path.join(work, 'logs')
    os.makedirs(logs, exist_ok=True)

    def case(name, root):
        code, tail = _sub([xf, 'merge', os.path.join(work, 'm_' + name), '24', pattern(root)], os.path.join(logs, name + '.log'))
        out['stop_cases'][name] = dict(code=code, last=tail, ok=code != 0)

    def variant(name):
        dst_ = os.path.join(work, name)
        shutil.copytree(roots[24], dst_)
        return dst_
    empty = os.path.join(work, 'empty')
    os.makedirs(os.path.join(empty, 'gha_out'), exist_ok=True)
    case('пустой вход', empty)
    v = variant('lost_file')
    os.remove(sorted(glob.glob(os.path.join(pattern(v), 'answers_*.json')))[0])
    case('потеря головы: нет файла', v)
    v = variant('lost_error')
    f = sorted(glob.glob(os.path.join(pattern(v), 'answers_*.json')))[0]
    h = json.load(open(f, encoding='utf-8'))
    with open(f, 'w', encoding='utf-8') as fh:
        json.dump(dict(experiment=h['experiment'], phase=h['phase'], model=h['model'], limit=0, envs=h['envs'], error='OSError: заглушка сбоя загрузки'), fh)
    case('потеря головы: ошибка загрузки', v)
    v = variant('dup_file')
    src = sorted(glob.glob(os.path.join(pattern(v), 'answers_*.json')))[0]
    os.makedirs(os.path.join(v, 'gha_out', 'ocfeat_test_dup_T_X479_p3'), exist_ok=True)
    shutil.copy(src, os.path.join(v, 'gha_out', 'ocfeat_test_dup_T_X479_p3', os.path.basename(src)))
    case('повтор среды: лишний файл', v)
    v = variant('dup_env')
    nm = list(MJ.CROWD)[0]
    envs = XF.envs_f(24)
    a_dir, b_dir = job_dir(v, nm, envs[0]['name']), job_dir(v, nm, envs[1]['name'])
    fa = glob.glob(os.path.join(a_dir, 'answers_*.json'))[0]
    shutil.rmtree(b_dir)
    os.makedirs(b_dir)
    shutil.copy(fa, os.path.join(b_dir, os.path.basename(fa)))        # число файлов то же, среда A у головы — дважды, среды B нет
    case('повтор среды: одна голова дважды на одной среде', v)
    # сборки для запусков анализа
    mdirs = {}
    for m in XF.M_CHOICES:
        mdirs[m] = os.path.join(work, f'merged{m}')
        t0 = time.time()
        code, tail = _sub([xf, 'merge', mdirs[m], str(m), pattern(roots[m])], os.path.join(logs, f'merge{m}.log'))
        out['merge'][str(m)] = dict(code=code, seconds=round(time.time() - t0, 1), last=tail)
    # голова пропала из сборки: проверка ocfeat.check_heads
    lost = os.path.join(work, 'merged24_lost')
    shutil.copytree(mdirs[24], lost)
    d = json.load(open(os.path.join(lost, 'answers.json'), encoding='utf-8'))
    d['heads'] = d['heads'][1:]
    with open(os.path.join(lost, 'answers.json'), 'w', encoding='utf-8') as fh:
        json.dump(d, fh, ensure_ascii=False)
    code, tail = _sub([me, 'test', os.path.join(work, 'lost.json'), lost, '--work', os.path.join(work, 'w_lost'), '--m', '24', '--boot', '2',
                       '--workers', str(workers)] + stub, os.path.join(logs, 'lost_head_test.log'))
    out['stop_cases']['потеря головы: голова пропала из сборки (ocfeat.test)'] = dict(code=code, last=tail, ok=code != 0)
    # детерминизм: два независимых запуска
    det = []
    for i in (1, 2):
        p = os.path.join(work, f'det{i}.json')
        code, tail = _sub([me, 'test', p, mdirs[24], '--work', os.path.join(work, f'w_det{i}'), '--m', '24', '--boot', str(boot_det),
                           '--workers', str(workers)] + stub, os.path.join(logs, f'det{i}.log'))
        det.append((code, p))
    same = all(c == 0 for c, _ in det) and json.dumps(strip_time(json.load(open(det[0][1], encoding='utf-8'))), sort_keys=True) == \
        json.dumps(strip_time(json.load(open(det[1][1], encoding='utf-8'))), sort_keys=True)
    out['determinism'] = dict(codes=[c for c, _ in det], same=bool(same), B=boot_det, m=24, note='сравнение без полей ' + ', '.join(TIME_KEYS))
    # время при m = 24 и 40
    out['time'] = {}
    for m in XF.M_CHOICES:
        p = os.path.join(work, f'time{m}.json')
        t0 = time.time()
        code, tail = _sub([me, 'test', p, mdirs[m], '--work', os.path.join(work, f'w_time{m}'), '--m', str(m), '--boot', str(boot_time),
                           '--workers', str(workers)] + stub, os.path.join(logs, f'time{m}.log'))
        wall = time.time() - t0
        e = dict(code=code, wall_s=round(wall, 1), B=boot_time)
        if code == 0:
            r = json.load(open(p, encoding='utf-8'))
            spr = [v['sec_per_rep'] for v in r['envs'].values() if 'sec_per_rep' in v]
            mean_spr = float(np.mean(spr)) if spr else float('nan')
            fixed = wall - m * boot_time * mean_spr
            e.update(n_valid=r['method']['n_valid'], sec_per_rep_env=mean_spr, fixed_s=round(fixed, 1),
                     estimate_B10000_s=round(fixed + m * B_TEST * mean_spr, 1), verdicts=r.get('verdicts'))
        out['time'][str(m)] = e
    ok = all(v['ok'] for v in out['stop_cases'].values()) and out['determinism']['same'] and \
        all(v['code'] == 0 for v in out['merge'].values()) and all(v['code'] == 0 for v in out['time'].values())
    out['ok'] = bool(ok)
    out['seconds'] = round(time.time() - t00, 1)
    with open(dst, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    for k, v in out['stop_cases'].items():
        print(f"СТОП-случай «{k}»: код {v['code']} — {'верно' if v['ok'] else 'ОШИБКА: код 0'} | {v['last']}")
    print(f"детерминизм: {'совпало' if out['determinism']['same'] else 'РАЗЛИЧАЕТСЯ'} (коды {out['determinism']['codes']}, B = {boot_det})")
    for m, e in out['time'].items():
        print(f"время, m = {m}: код {e['code']}, {e['wall_s']} с при B = {boot_time}; оценка при B = 10000 — {e.get('estimate_B10000_s')} с "
              f"(повтор среды {e.get('sec_per_rep_env')} с, постоянная часть {e.get('fixed_s')} с)")
    print('продолжение с места:', RESUME)
    print('итог сухого прогона:', 'в порядке' if ok else 'ЕСТЬ ОШИБКИ', f"({out['seconds']} с)")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description='OCFEAT-01: сухой прогон режима test')
    sub = ap.add_subparsers(dest='mode', required=True)
    g = sub.add_parser('gen')
    g.add_argument('root')
    g.add_argument('--m', type=int, required=True)
    g.add_argument('--seed', type=int, default=SEED_GEN)
    t = sub.add_parser('test')
    t.add_argument('dst')
    t.add_argument('mdir')
    t.add_argument('--work', required=True)
    t.add_argument('--m', type=int, required=True)
    t.add_argument('--boot', type=int, default=200)
    t.add_argument('--workers', type=int, default=1)
    t.add_argument('--stub-length', action='store_true')
    a_ = sub.add_parser('all')
    a_.add_argument('dst')
    a_.add_argument('--work', required=True)
    a_.add_argument('--workers', type=int, default=1)
    a_.add_argument('--boot-det', type=int, default=200)
    a_.add_argument('--boot-time', type=int, default=1000)
    a_.add_argument('--stub-length', action='store_true')
    a = ap.parse_args(argv)
    if a.mode == 'gen':
        print('записано', len(gen(a.root, a.m, a.seed)), 'файлов')
        return 0
    if a.mode == 'test':
        return run_test(a.dst, a.mdir, a.work, a.m, a.boot, a.workers, a.stub_length)
    return run_all(a.dst, a.work, a.workers, a.boot_det, a.boot_time, a.stub_length)


if __name__ == '__main__':
    sys.exit(main())
