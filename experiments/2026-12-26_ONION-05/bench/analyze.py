"""ONION-05: разбор по правилам PLAN.md §5. analyze.py COUNT.json [DATES.json] [--labels МЕТКИ.json] > печать; рядом пишется analysis.json. Код написан до данных."""
import argparse, collections, json, os, statistics as st, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import count as K

LINK = 3; med = lambda x: float(st.median(x)) if len(x) else None; pct = lambda x: None if x is None else round(100 * x, 2)


def rank(x): o = np.argsort(np.argsort(x, kind='stable'), kind='stable').astype(float); x = np.asarray(x, float); return np.array([o[x == v].mean() for v in x])


def spearman(x, y): return float(np.corrcoef(rank(x), rank(y))[0, 1]) if len(x) > 2 and np.std(rank(y)) > 0 else None


def cost(a): return a['осталось'] + LINK * (a['ссылок_своих'] + a['ссылок_чужих'])


def growth(rows, key_a, key_b, lo, hi):
    """Средняя доля A в случайной части B на разных размерах; для сравнения lo и hi берутся одни и те же B, доросшие до hi."""
    B = sorted({r['B'] for r in rows if r['B'] in key_b and r['s'] == hi}); val = {}
    for s in sorted({r['s'] for r in rows}):
        x = [v for r in rows if r['s'] == s and r['B'] in key_b for a, v in r['доля'].items() if a in key_a and a != r['B']]; y = [v for r in rows if r['s'] == s and r['B'] in B for a, v in r['доля'].items() if a in key_a and a != r['B']]
        val[s] = dict(все=float(np.mean(x)) if x else None, те_же=float(np.mean(y)) if y else None, B=len({r['B'] for r in rows if r['s'] == s and r['B'] in key_b}))
    a, b = (val.get(s, {}).get('те_же') for s in (lo, hi)); return dict(по_размеру=val, B_до_конца=B, рост=b / a if a and b else None)


def word3(own, alien):
    """Правило 3: ниже сотой доли сравнивать нечего, как бы велико ни было отношение."""
    if own is None or alien is None: return None, None
    q = own / alien if alien else None
    return q, 'общего почти нет нигде' if max(own, alien) < .01 else 'у одного издателя общего намного больше' if own >= .01 and (not alien or q >= 3) else 'больше' if q >= 1.5 else 'заметной разницы нет'


def pair_stats(pairs, names, t, words, near):
    out = []; soft = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if a in words and b in words: soft[a, b] = (near.get(a, {}).get(b, 0) + near.get(b, {}).get(a, 0)) / max(1, words[a] + words[b])
    for p in pairs:
        if p['A'] in names and p['B'] in names:
            q = p.get(str(t)); tot = words[p['A']] + words[p['B']]
            out.append(dict(A=p['A'], B=p['B'], сопоставимо=(q['слов_A'] + q['слов_B']) / tot if q else 0., одинаковых=2 * q['слов_A_в_одинаковых'] / tot if q else 0., замен=q['заменено'] / max(1, q['совпало'] + q['заменено']) if q else None, вставок=(q['вставлено'] + q['потеряно']) / max(1, q['совпало'] + q['заменено'] + q['вставлено'] + q['потеряно']) if q else None, пар=q['пар'] if q else 0, слов=q['совпало'] + q['заменено'] if q else 0, заменено=q['заменено'] if q else 0))
    have = {(o['A'], o['B']) for o in out} | {(o['B'], o['A']) for o in out}; out += [dict(A=a, B=b, сопоставимо=0., одинаковых=0., замен=None, вставок=None, пар=0, слов=0, заменено=0) for i, a in enumerate(names) for b in names[i + 1:] if a in words and b in words and (a, b) not in have]
    z = [o['замен'] for o in out if o['замен'] is not None and o['пар'] >= 5]; return dict(пар_программ=len(out), с_похожей_медиана=med(list(soft.values())), с_похожей_край=[min(soft.values()), max(soft.values())] if soft else None, сопоставимо_медиана=med([o['сопоставимо'] for o in out]), сопоставимо_край=[min(o['сопоставимо'] for o in out), max(o['сопоставимо'] for o in out)] if out else None, одинаковых_медиана=med([o['одинаковых'] for o in out]), замен_медиана=med(z), замен_всего=sum(o['заменено'] for o in out) / max(1, sum(o['слов'] for o in out)), вставок_медиана=med([o['вставок'] for o in out if o['вставок'] is not None and o['пар'] >= 5]), самые_близкие=sorted(out, key=lambda o: -o['сопоставимо'])[:8])


def archive(A):
    n = sum(x['слов'] for x in A.values()); l = sum(x['строк'] for x in A.values()); r = dict(программ=len(A), слов=n, строк=l)
    for m in next(iter(A.values()))['сама']:
        one = sum(cost(x['сама'][m]) for x in A.values()); two = sum(cost(x['с базой'][m]) for x in A.values()); r[m] = dict(отдельно=one / n, вместе=two / n, выигрыш=(one - two) / n, строк_отдельно=round(l * one / n), строк_вместе=round(l * two / n))
    d = {m: [sum(x['с базой'][m]['по_длине'][k] for x in A.values()) / n for k in range(6)] for m in ('10',) if m in next(iter(A.values()))['с базой']}; r['снято по длине куска'] = d.get('10'); r['чужих ссылок, доля снятого'] = sum(x['с базой']['10']['снято_чужих'] for x in A.values()) / max(1, sum(x['с базой']['10']['снято_чужих'] + x['с базой']['10']['снято_своих'] for x in A.values())); return r


def labels(path):
    """Метки трёх читателей: {читатель: {номер: same|other_way|different}}; ключ - вид пары"""
    d = json.load(open(path)); out = collections.defaultdict(lambda: collections.Counter()); near = collections.defaultdict(list)
    for i, kind in d['ключ'].items():
        v = collections.Counter(r.get(i) for r in d['читатели'].values() if r.get(i)); w, n = v.most_common(1)[0] if v else (None, 0); out[kind][w if n >= 2 else 'спор'] += 1; near[kind].append(len(v) == 1)
    r = {k: dict(v, всего=sum(v.values())) for k, v in out.items()}; share = lambda k: r[k].get('other_way', 0) / r[k]['всего'] if k in r else 0.; ctl = max(share('случайные'), share('одно слово имени')); r['единогласно, доля'] = {k: sum(v) / len(v) for k, v in near.items()}; r['то же дело другим способом сверх контроля'] = share('тёзки') - ctl; r['контроль'] = ctl; return r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('count'); ap.add_argument('dates', nargs='?'); ap.add_argument('--labels'); ap.add_argument('--out'); a = ap.parse_args(); d = json.load(open(a.count)); W, apps = {n: v['слов'] for n, v in d['размеры'].items()}, [n for n in K.APPS if n in d['размеры']]; big, alien, adobe, same = K.BIG, K.ALIEN, K.ADOBE, K.SAME; R = {}
    sh = lambda n, g, m='50': d['доли'][n][g][m] / W[n]; both = 'библиотека и другие клоны'
    R['клоны'] = {n: dict(строк=d['размеры'][n]['строк'], слов=W[n], **{f'{g}, от {m}': sh(n, g, m) for g in ('в себе', 'библиотека', 'другие клоны', both, 'тот же издатель, другое', 'чужие') for m in ('20', '50', '100', '300')}, без_таблиц={g: d['доли'][n]['без таблиц, от 50'][g] / max(1, W[n] - d['размеры'][n]['слов_в_таблицах']) for g in d['доли'][n]['без таблиц, от 50']}, таблиц=d['размеры'][n]['слов_в_таблицах'] / W[n], без_имён=d['доли без имён'][n][both]['50'] / W[n], без_имён_чужие=d['доли без имён'][n]['чужие']['50'] / W[n]) for n in apps}
    R['чужие'] = {n: dict(строк=d['размеры'][n]['строк'], слов=W[n], другие_чужие=sh(n, 'чужие'), клоны=sh(n, 'другие клоны'), в_себе=sh(n, 'в себе')) for n in alien}
    R['медианы'] = {f'{g}, от {m}': med([sh(n, g, m) for n in apps]) for g in ('в себе', 'библиотека', 'другие клоны', both, 'тот же издатель, другое', 'чужие', 'чужие восемь') for m in ('10', '20', '50', '100', '300')}; R['медианы без таблиц, от 50'] = {g: med([R['клоны'][n]['без_таблиц'][g] for n in apps]) for g in ('в себе', 'библиотека', 'другие клоны', both, 'чужие')}; R['медианы']['чужая в других чужих, от 50'] = med([sh(n, 'чужие') for n in alien]); R['медианы без имён'] = {f'{g}, от {m}': med([d['доли без имён'][n][g][m] / W[n] for n in apps]) for g in ('в себе', 'библиотека', both, 'чужие') for m in ('50', '100', '300')}
    x = [W[n] for n in apps]; r = {m: spearman(x, [sh(n, both, m) for n in apps]) for m in ('20', '50', '100')}; f = d['функции']; t = f['порог']; it = K.TS.index(t); r['функции'] = spearman(x, [f['доли'][n][both][it] for n in apps]); r['чужие в чужих'] = spearman([W[n] for n in alien], [sh(n, 'чужие') for n in alien]); rho = r['50']; R['правило 1'] = dict(связь=r, вывод='по этим программам не решается' if rho is None or abs(rho) < .43 else 'у больших клонов доля общего больше' if rho > 0 else 'у больших клонов доля общего меньше')
    lo, hi = (100_000, 1_600_000) if any(q['s'] == 1_600_000 for q in d['размер']) else (min(q['s'] for q in d['размер']), max(q['s'] for q in d['размер'])); G = {}
    for tag, rows in (('повторы', d['размер']), ('функции', d['размер, функции'])): G[tag] = {name: growth(rows, A, B, lo, hi) for name, A, B in (('клон в клоне', apps, apps), ('клон в чужой', apps, big), ('чужая в чужой', big, big), ('чужая в клоне', big, apps), ('клон в rerun', apps, ['rerun-io/rerun']), ('клон в другом того же издателя', apps, same))}
    G['повторы от 20'] = {name: growth([dict(q, доля=q['доля20']) for q in d['размер']], A, B, lo, hi) for name, A, B in (('клон в клоне', apps, apps), ('клон в чужой', apps, big), ('клон в rerun', apps, ['rerun-io/rerun']), ('клон в другом того же издателя', apps, same))}; R['слов во второй программе на деле'] = {s: float(np.mean([q['слов'] for q in d['размер'] if q['s'] == s])) for s in sorted({q['s'] for q in d['размер']})}
    R['правило 2'] = dict(от=lo, до=hi, **{k: {n: dict(рост=v['рост'], от=v['по_размеру'].get(lo), до=v['по_размеру'].get(hi), B=v['B_до_конца']) for n, v in g.items()} for k, g in G.items()}); R['рост'] = G
    R['правило 3'] = {}
    for tag, key in (('от 50', 'повторы'), ('от 20', 'повторы от 20')):
        c1, c2 = (G[key][k]['по_размеру'].get(hi, {}).get('все') for k in ('клон в клоне', 'клон в чужой')); q, w = word3(c1, c2); R['правило 3'][tag] = dict(клон_в_клоне=c1, клон_в_чужой=c2, отношение=q, вывод=w)
    P = f['взаимно лучшие пары']; fw = f['слов']; near = f['слов с похожей']; R['правило 4'] = dict(порог=t, порог_упёрся=f['порог упёрся в 0,7'], ложных=f['ложных у клонов по порогам'][it], ложных_на_второй_половине=f['то же на второй половине чужих'][it], длиннее_предела=f['длиннее предела'], семь_adobe=pair_stats(P, adobe, t, fw, near), клоны=pair_stats(P, apps, t, fw, near), восемь_чужих=pair_stats(P, big, t, fw, near)); R['правило 4']['функции клонов с роднёй'] = {g: med([f['доли'][n][g][it] for n in apps]) for g in ('в себе', 'библиотека', 'другие клоны', both, 'чужие', 'чужие для проверки')}
    B = d['целые программы']; whole = {}
    for tag, names in (('семь клонов Adobe', adobe), ('клоны', apps), ('восемь чужих', big)):
        for z in ('все', 'своей системы'):
            L = [(p[z], max(1, p[z]['всего_A'] + p[z]['всего_B'])) for p in B['пары'] if p['A'] in names and p['B'] in names]; v = [2 * sum(p['одинаковых'].values()) / q for p, q in L]
            whole[f'{tag}, {z}'] = dict(пар=len(L), одинаковых=med(v), край=[min(v), max(v)] if v else None, другого_выпуска=med([2 * sum(p['другого_выпуска'].values()) / q for p, q in L]), по_частям={q: med([2 * p['одинаковых'][q] / w for p, w in L]) for q in (L[0][0]['одинаковых'] if L else ())}, библиотека_другого_выпуска=med([2 * p['другого_выпуска']['библиотека'] / w for p, w in L]))
    R['целые программы'] = whole; R['наборы'] = B['наборы']; R['состав'] = {n: {tag: {q: v[2] for q, v in x.items()} for tag, x in p.items()} for n, p in B['программы'].items()}; R['ревизий библиотеки'] = len({x for p in B['ревизии'].values() for w, v in p.items() if w in K.OWN_LIBS for x in v}); X = d.get('общее есть в сторонних пакетах'); R['общее есть в сторонних пакетах'] = dict(доля=sum(X['слов'].values()) / max(1, sum(d['доли'][n][both]['50'] for n in apps)), слов=X['слов'], пакеты=X['пакеты']) if X else None
    R['у скольких клонов'] = {q: v / max(1, sum(W[n] for n in apps)) for q, v in d['у скольких клонов'].items()} if d.get('у скольких клонов') else None
    s4 = R['правило 4']['семь_adobe']; human = lambda c, z: 'как у человека и шимпанзе' if c >= .9 and z is not None and z <= .02 else 'сопоставимо почти всё, но замен больше' if c >= .9 else 'внутри сопоставимого отличий столько же мало, но сопоставимо меньше' if z is not None and z <= .02 else 'ни то ни другое'; R['правило 4']['вывод, свой код'] = human(s4['с_похожей_медиана'] or 0, s4['замен_медиана'])   # по более мягкой мере: она в пользу мысли автора
    R['правило 5'] = {k: archive(v) for k, v in d['архив'].items()}; word = lambda g: 'большой' if g >= .1 else 'умеренный' if g >= .03 else 'малый'
    for k, v in R['правило 5'].items(): v['вывод'] = {m: word(v[m]['выигрыш']) for m in ('10', '20', '50') if m in v}
    own8, big8 = (R['правило 5'][k]['10'] for k in ('восемь своих', 'восемь чужих')); R['правило 5, главное'] = dict(восемь_своих=own8['выигрыш'], восемь_чужих=big8['выигрыш'], вывод=f"восемь своих: {word(own8['выигрыш'])}, восемь чужих: {word(big8['выигрыш'])}")
    if d.get('маленькие'): m = d['маленькие']; R['маленькие'] = dict(строк=m['строк'], архив=archive(m['архив']), доли={q: med([m['доли'][n][q] / m['слов'][n] for n in m['слов']]) for q in ('10', '20', '50')})
    s = f['семьи']; R['семьи'] = {n: dict(v, доля_новых=v['слов_новых'] / max(1, v['слов'])) for n, v in s.items()}; R['копии прибора'] = d['вставленные копии']; R['тёзки'] = d['тёзки']
    if d.get('обычный архиватор'): z = d['обычный архиватор']; R['обычный архиватор'] = {k: dict(отдельно=sum(z['отдельно'][n][1] for n in names), вместе=z['вместе'][k][1], исходно=z['вместе'][k][0], выигрыш=1 - z['вместе'][k][1] / sum(z['отдельно'][n][1] for n in names)) for k, names in (('клоны с библиотекой', K.LIBS + apps), ('восемь своих', K.PEERS), ('восемь чужих', big))}
    R['где общее'] = [dict(где=k, слов=v[0], общих=v[1]) for k, v in sorted(d['где общее'].items(), key=lambda q: -q[1][1])[:25]]; R['где своё'] = [dict(где=k, слов=v[0], общих=v[1]) for k, v in sorted(d['где общее'].items(), key=lambda q: q[1][1] - q[1][0])[:25]]; R['самые длинные общие куски'] = d['самые длинные общие куски'][:25]; R['общее с чужими'] = d['общее чужих'][:12]
    if a.dates:
        D = json.load(open(a.dates)); R['по датам'] = {}; days = list(D)
        def even(v, s, where, A=None):
            x = [z for q in v['равный_размер'] if q['s'] == s and q['B'] in where for a_, z in q['доля'].items() if a_ in K.APPS and a_ != q['B'] and (A is None or (a_ in A and (q['B'] in A or q['B'] in K.LIBS)))]; return float(np.mean(x)) if x else None
        s0 = min((q['s'] for v in D.values() for q in v['равный_размер']), default=0); stay = set(K.APPS)   # клоны, доросшие до первого размера уже к первой дате, где таких не меньше трёх
        first = next((x for x in days if len({q['B'] for q in D[x]['равный_размер'] if q['s'] == s0 and q['B'] in K.APPS}) >= 3), days[-1]); stay &= {q['B'] for q in D[first]['равный_размер'] if q['s'] == s0}
        for day, v in D.items():
            n = [q for q in v['размеры'] if q not in K.LIBS]; w = sum(v['размеры'][q]['слов'] for q in n); R['по датам'][day] = dict(клонов=len(n), строк=sum(v['размеры'][q]['строк'] for q in n), строк_библиотеки=sum(v['размеры'][q]['строк'] for q in v['размеры'] if q in K.LIBS), в_клонах=sum(v['доли'][q]['другие клоны']['50'] for q in n) / max(1, w), в_библиотеке=sum(v['доли'][q].get('библиотека', {}).get('50', 0) for q in n) / max(1, w), архив=archive(v['архив']), равный_размер={str(s): dict(клон_в_клоне=even(v, s, K.APPS), клон_в_библиотеке=even(v, s, K.LIBS), те_же_клоны=even(v, s, K.APPS, stay), те_же_в_библиотеке=even(v, s, K.LIBS, stay)) for s in sorted({q['s'] for q in v['равный_размер']})})
        R['те же клоны по датам'] = dict(с=first, клоны=sorted(stay))
    if a.labels: R['правило 6'] = labels(a.labels)
    json.dump(R, open(a.out or os.path.join(os.path.dirname(os.path.abspath(a.count)), 'analysis.json'), 'w'), ensure_ascii=False, indent=1)
    if d.get('ошибки'): print('ШАГИ С ОШИБКОЙ', list(d['ошибки']))
    for k in ('правило 1', 'правило 3', 'правило 5, главное', 'медианы', 'целые программы'): print(k, json.dumps(R[k], ensure_ascii=False))


if __name__ == '__main__': main()
