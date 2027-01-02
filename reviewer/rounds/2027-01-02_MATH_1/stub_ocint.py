import json, glob, sys
import statistics as st
for p in sys.argv[1:]:
    d = json.load(open(p))
    if 'envs' not in d: continue
    print('==', p, list(d)[:12])
    R = {}
    for n, e in d['envs'].items():
        for s, v in e['stats'].items():
            c = v.get('curve'); 
            if not c: continue
            y1, y14, y12, y34 = v['point'], c['0.25'], c['0.5'], c['0.75']
            R.setdefault(s, []).append((n, y1, y34, y12, y14, v['shift_boot'], v['shift_half']))
    for s, rows in R.items():
        r3 = [(r[4]-r[1])/(r[3]-r[1]) if abs(r[3]-r[1])>1e-9 else None for r in rows]
        r33 = [(r[2]-r[1])/(r[3]-r[1]) if abs(r[3]-r[1])>1e-9 else None for r in rows]
        rb = [r[5]/r[6] if abs(r[6])>1e-9 else None for r in rows]
        f = lambda z: round(st.median([x for x in z if x is not None]), 3)
        print(f'{s:28s} n={len(rows)} медиана (y¼−y1)/(y½−y1)={f(r3)} [ждём 3]  (y¾−y1)/(y½−y1)={f(r33)} [ждём 0,333]  бутстреп/половины={f(rb)} [ждём 1]  сумма сдвигов ¼/½ = {sum(r[4]-r[1] for r in rows)/sum(r[3]-r[1] for r in rows):.3f}')
