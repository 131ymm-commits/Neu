#!/bin/bash
# начало: пусто
# частей: 1
# JUDGE-01 (02.01.2027), до правды: самопроверка, склад, CVO-01 с вынутой правдой, прогнозы, мощность. План — experiments/2027-01-02_JUDGE-01/PLAN.md.
set -euo pipefail
out=$1; c=experiments/2027-01-02_JUDGE-01/judge01.py
python3 -m pip install -q numpy==2.3.5 2>&1 | tail -1 || true
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
{ date -u; git log -1 --format=%H -- experiments/2027-01-02_JUDGE-01; sha256sum "$c" experiments/2027-01-02_JUDGE-01/PLAN.md; python3 -c 'import sys,numpy;print(sys.version.split()[0],numpy.__version__)'; } | tee "$out/where.txt"
python3 "$c" selftest | tee "$out/selftest.txt"
python3 experiments/2027-01-02_JUDGE-01/test_judge01.py | tee "$out/test.txt"
python3 "$c" home "$out/home.json" | tee "$out/show.txt"
python3 "$c" blind "$out/blind.json" | tee -a "$out/show.txt"
# утечки нет: с испорченной правдой файл тот же до байта; потом вся цепочка — на выдуманной правде
python3 - "$c" "$out" <<'PY' | tee -a "$out/show.txt"
import importlib.util, json, os, sys, tempfile
import numpy as np
s = importlib.util.spec_from_file_location('j', sys.argv[1]); j = importlib.util.module_from_spec(s); s.loader.exec_module(j)
out = sys.argv[2]
with tempfile.TemporaryDirectory() as t:
    parts = []
    for p in j.PARTS:
        q = os.path.join(t, os.path.basename(p)); os.mkdir(q); parts.append(q)
        d = json.load(open(os.path.join(p, 'items.json')))
        for it in d['items']: del it['secret']
        a = json.load(open(os.path.join(p, 'answers.json')))['answers']       # ветвь A решала с верной формулой: её тоже вынуть
        json.dump(d, open(os.path.join(q, 'items.json'), 'w')); json.dump({'answers': [{'id': x['id'], 'SK': x['SK'], 'C': {'r1': x['C']['r1']}} for x in a]}, open(os.path.join(q, 'answers.json'), 'w'))
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()): j.cmd_blind(os.path.join(t, 'b.json'), parts)
    assert open(os.path.join(t, 'b.json')).read() == open(os.path.join(out, 'blind.json')).read(); print('без правды — тот же файл')
    n = json.load(open(os.path.join(out, 'blind.json')))['tasks']; rng = np.random.default_rng(5)
    with contextlib.redirect_stdout(io.StringIO()):
        j.cmd_open(os.path.join(out, 'blind.json'), os.path.join(out, 'home.json'), os.path.join(t, 'o.json'), {'SK': (rng.random((n, 6)) < .7).astype(float), 'R1': (rng.random((n, 4)) < .6).astype(float)})
        j.cmd_expect(os.path.join(t, 'o.json'))
    print('цепочка на выдуманной правде прошла')
PY
python3 "$c" power "$out/blind.json" "$out/home.json" "$out/power.json" | tee -a "$out/show.txt"
