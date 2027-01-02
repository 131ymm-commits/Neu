# Проверяющий: доли по неделям и по окну 1–12.10 правилами автора (count_work.py); папка games/ отдельно, у автора она в «прочем»
import sys,re,collections,runpy,datetime as dt
sys.argv=['x']
m=runpy.run_path('docs/2027-01-02_course/count_work.py',run_name='lib')
com=m['read'](); line_of=m['line_of']; OTHER=m['OTHER']; MACHINE=m['MACHINE']
CORE={'оценщик под отбором','согласие голов','головы вместе'}
W=collections.defaultdict(collections.Counter); win=collections.defaultdict(collections.Counter)
E=collections.defaultdict(dict)
for c in com:
    if MACHINE.search(c['t']): continue
    ids={mm.group(2) for f in c['f'] for mm in [re.match(r'experiments/(\d{4}-\d\d-\d\d)_([^/]+)/',f)] if mm}
    lines={line_of(i) for i in ids}-{None}
    if not lines:
        for n,rx in OTHER:
            if any(re.match(rx,f) for f in c['f']): lines={n}; break
    g=any(f.startswith('games/') for f in c['f'])
    d=dt.date.fromisoformat(c['d']); wk=(d-dt.timedelta(days=d.weekday())).isoformat()
    if not lines: lines={'games/ (у автора — прочее)'} if g else {'прочее'}
    for l in lines:
        W[wk][l]+=1/len(lines)
        for nm,a,b in (('01–12.10','2026-10-01','2026-10-12'),('06–12.10','2026-10-06','2026-10-12'),('13–31.10','2026-10-13','2026-10-31')):
            if a<=c['d']<=b: win[nm][l]+=1/len(lines)
def show(k,w):
    lined=sum(v for n,v in w.items() if n not in ('прочее','games/ (у автора — прочее)'))
    main=w['оценщик под отбором']; core=sum(w[n] for n in CORE); g=w['games/ (у автора — прочее)']
    if lined: print(k,'по линиям %.0f: оценщик %.0f %% ; основа %.0f %% ; стороннее %.0f %% | games/ %.0f: с ними оценщик %.0f %%, стороннее %.0f %%'%(lined,100*main/lined,100*core/lined,100*(lined-core)/lined,g,100*main/(lined+g),100*(lined-core+g)/(lined+g)))
for k in sorted(W): show(k,W[k])
for k in win: show(k,win[k])
