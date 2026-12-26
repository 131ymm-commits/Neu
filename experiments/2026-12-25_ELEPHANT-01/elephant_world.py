#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: мир «площадки». Задача — папка служебных записок (английский текст) о шести площадках; ценность площадки —
сумма всех сумм, которые в силе. Правда считается здесь же, из структуры, а не из текста (вторая проверка — elephant_check.py,
она читает только текст).

Связи (один документ меняет смысл другого) трёх видов:
  rule  — правило о подписи: все суммы автора удвоить / уменьшить вдвое / не считать;
  event — условие «если X, площадка получит/потеряет a» и отдельная записка, случилось ли X;
  fix   — поправка суммы в записке с данным номером.
Каждую сумму меняет не больше одной связи, поэтому порядок применения не важен.

Два разреза одних и тех же записок на четыре равные части:
  link  («по папкам») — по отделам; автор, его правило, условие со своим событием и поправка со своей запиской лежат в одном отделе;
  order («по порядку») — подряд по номеру записки (номера перемешаны), связи режутся как придётся.

Длинный вариант (fill > 1) — те же записки о тех же площадках среди посторонних: о площадках не из списка и общих. Посторонние
записки подписаны теми же авторами и устроены так же.

  python3 elephant_world.py show --seed 1 [--fill 1] [--cut order|link] [--part 0]
  python3 elephant_world.py stats --seeds 1-200            — свойства мира без вызовов голов
  python3 elephant_world.py mutants --seeds 1-200          — читатели, не замечающие один вид связей: как часто ошибаются
  python3 elephant_world.py cues --seeds 1-1000            — есть ли у лучшей площадки посторонняя примета
  python3 elephant_world.py cuts --seeds 1-1000            — одинаковы ли два разреза во всём, кроме связей
"""
import argparse
import json
import random
import statistics as st

PARTS = 4
K = 6
DEPTS = ['Engineering', 'Finance', 'Logistics', 'Legal']
SITES = ['Alder', 'Aspen', 'Beech', 'Birch', 'Bramble', 'Cedar', 'Clover', 'Dogwood', 'Elder', 'Elm', 'Fennel', 'Fern', 'Fir', 'Gorse',
         'Hazel', 'Heather', 'Holly', 'Ivy', 'Juniper', 'Larch', 'Laurel', 'Lilac', 'Linden', 'Maple', 'Myrtle', 'Oak', 'Olive', 'Pine',
         'Poplar', 'Quince', 'Rowan', 'Rush', 'Sedge', 'Sorrel', 'Spruce', 'Sumac', 'Thistle', 'Walnut', 'Willow', 'Yarrow', 'Yew', 'Bracken',
         'Hawthorn', 'Hemlock', 'Hornbeam', 'Mallow', 'Nettle', 'Privet', 'Saffron', 'Tansy', 'Teasel', 'Vetch']
SURNAMES = ['Abbott', 'Barlow', 'Carver', 'Dalton', 'Ellery', 'Forsyth', 'Garrick', 'Hollis', 'Ingram', 'Jessop', 'Kendrick', 'Lockhart',
            'Merrick', 'Norwood', 'Ormond', 'Pickett', 'Quimby', 'Radcliffe', 'Selwyn', 'Thackery', 'Underhill', 'Vickers', 'Wexford',
            'Yardley', 'Ashcroft', 'Blackwood', 'Crowther', 'Draycott', 'Everard', 'Fairfax', 'Goodwin', 'Haviland']
EVENTS = ['the northern rail spur is approved', 'the harbour deepening goes ahead', 'the regional fuel subsidy is renewed',
          'the new customs post opens', 'the river bridge is rebuilt', 'the port union signs the wage deal',
          'the wind farm connects to the grid', 'the ring road is completed', 'the glass works reopens', 'the airport cargo wing is built',
          'the canal lock is repaired', 'the timber quota is lifted', 'the military range is closed', 'the cold store licence is granted',
          'the quarry lease is extended', 'the ferry line is restored', 'the gas pipeline is rerouted', 'the free trade zone is declared',
          'the freight tariff is frozen', 'the water board merger is cleared', 'the grain terminal is sold', 'the tram depot is moved',
          'the salt mine is flooded', 'the export permit is issued', 'the dam inspection is passed', 'the bus factory is relocated',
          'the paper mill is modernised', 'the coastal road is widened', 'the fibre cable is laid', 'the flood wall is finished',
          'the steel tender is reopened', 'the power station is retired', 'the marina concession is awarded', 'the heavy truck ban is adopted',
          'the refinery upgrade is funded', 'the border crossing is widened']
GAIN = ['Letting the spare yard at {s} will bring in {a}.', 'The municipal grant for {s} is worth {a} to us.',
        'Selling surplus power from {s} adds {a}.', 'The tax holiday at {s} saves {a}.', 'A long-term tenant at {s} pays {a}.',
        'Scrap metal already lying at {s} can be sold for {a}.', 'The shorter haul from {s} saves {a}.',
        'Sharing the weighbridge at {s} with a neighbour earns {a}.', 'The insurer cuts the premium for {s}, which saves {a}.',
        'The existing crane at {s} spares us a purchase of {a}.', 'The parking area at {s} can be rented out for {a}.',
        'Local suppliers near {s} give a discount worth {a}.', 'The old boiler house at {s} qualifies for a refund of {a}.',
        'Rail access at {s} saves {a}.']
COST = ['Drainage work at {s} will cost {a}.', 'Clearing the contaminated soil at {s} will cost {a}.',
        'The roof at {s} has to be replaced for {a}.', 'Guarding {s} at night costs {a}.', 'The access road to {s} needs repairs for {a}.',
        'The neighbours of {s} must be compensated with {a}.', 'Connecting {s} to the water main costs {a}.',
        'Extra fire doors at {s} cost {a}.', 'The archaeological survey at {s} will cost {a}.', 'Moving the pylons at {s} will cost {a}.',
        'Noise screens at {s} cost {a}.', 'The lease on the strip beside {s} costs {a}.', 'Staff transport to {s} costs {a}.',
        'Strengthening the floor at {s} will cost {a}.']
COND_GAIN = ['If {e}, {s} gains {a}; if not, this memo changes nothing.', 'Should it happen that {e}, {s} is better off by {a}; otherwise there is no effect.']
COND_COST = ['If {e}, {s} loses {a}; if not, this memo changes nothing.', 'Should it happen that {e}, {s} is worse off by {a}; otherwise there is no effect.']
EV_YES = ['It is now certain: {e}.', 'Confirmed in writing: {e}.']
EV_NO = ['It is now ruled out that {e}.', 'Confirmed in writing: it will not happen that {e}.']
RULE = {2.0: ['{w} reported all amounts for half a year. Double every amount in every memo signed by {w}.',
              'Audit finding: {w} entered only half of each sum. Every amount in memos signed by {w} must be doubled.'],
        0.5: ['{w} counted every sum twice. Halve every amount in every memo signed by {w}.',
              'Audit finding: {w} entered each sum two times over. Every amount in memos signed by {w} must be halved.'],
        0.0: ['{w} was looking at outdated files. Ignore every amount in every memo signed by {w}.',
              'Audit finding: the memos signed by {w} describe a cancelled plan. Count none of their amounts.']}
FIX = ['Correction: the amount in memo {n} is wrong. It should read {b}, not {a}.', 'Typing error found: memo {n} says {a}, the right amount is {b}.']
CHAT = ['The figures were checked against the contract.', 'The contractor has been informed.', 'No further action is needed from this office.',
        'A copy went to the archive.', 'Photographs are attached to the paper original.', 'The regional office agrees.', 'Please file with the site papers.',
        'This replaces a phone call from last week.', 'The deadline was met.', 'Questions go to the front desk.', 'The surveyor visited in person.',
        'The matter was discussed at the weekly meeting.', 'The supplier sent the papers by courier.', 'We expect no change before summer.', '', '', '', '']
GENERAL = ['The coffee machine on the second floor is out of order again.', 'The car pool will be closed for inspection next week.',
           'Please return borrowed site helmets to the store room.', 'The holiday rota for the summer is now on the notice board.',
           'A visitor badge was found near the lift.', 'The new telephone list replaces the one from spring.',
           'The archive room will be painted; plan your visits accordingly.', 'The fire drill went well and needs no repeat.']
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June']


def _amount(rng, even=False):
    a = rng.randrange(12, 99)
    return a + (a % 2) if even else a


def make(seed, per_site=20, n_rules=4, n_events=6, n_fixes=6, fill=1, authors_per_dept=3, margin=(5, 40)):
    """Задача по зерну. per_site — записок с суммой о каждой из K площадок (обычные + условные + поправленные);
    n_rules, n_events, n_fixes — число связей каждого вида, кратное PARTS поровну по отделам, остаток — по кругу;
    fill — во сколько раз всего записок больше, чем в коротком варианте. Короткий и длинный вариант одного зерна содержат
    одни и те же записки о шести площадках с теми же суммами; номера и соседство — свои.
    margin — границы отрыва лучшей площадки от второй. 5–40 — близкие варианты: десятая часть размаха в среднем; до пилота 2 было 15–100."""
    for attempt in range(1000):
        t = _make(seed, attempt, per_site, n_rules, n_events, n_fixes, fill, authors_per_dept)
        v = sorted(t['truth'].values(), reverse=True)
        if margin[0] <= v[0] - v[1] <= margin[1]:                         # отбор задач — только по правде: близкие варианты
            t['attempt'] = attempt
            t['params']['margin'] = list(margin)
            return t
    raise RuntimeError('нет задачи с нужным отрывом')


def _spread(n, rng):
    """n предметов по PARTS отделам: поровну, остаток — случайным отделам."""
    out = [i % PARTS for i in range(n - n % PARTS)] + rng.sample(range(PARTS), n % PARTS)
    rng.shuffle(out)
    return out


def _make(seed, attempt, per_site, n_rules, n_events, n_fixes, fill, apd):
    rng = random.Random(f'elephant|{seed}|{attempt}')
    sites = rng.sample(SITES, len(SITES))
    cand, other = sorted(sites[:K]), sites[K:]
    names = rng.sample(SURNAMES, PARTS * apd + PARTS)
    authors = {d: names[d * apd:(d + 1) * apd] for d in range(PARTS)}
    clerks = {d: names[PARTS * apd + d] for d in range(PARTS)}          # подписывают правила, события, поправки
    events = rng.sample(EVENTS, n_events)
    memos = []

    def add(dept, author, kind, text, **kw):
        memos.append(dict(dept=dept, author=author, kind=kind, text=text, **kw))

    # правила: у каждого отдела свои авторы под правилом; остальные авторы отдела «чистые»
    ruled = {}
    for d in _spread(n_rules, rng):
        free = [a for a in authors[d] if a not in ruled]
        if len(free) <= 1:
            continue
        ruled[rng.choice(free)] = (rng.choice([2.0, 0.5, 0.0]), d)
    clean = {d: [a for a in authors[d] if a not in ruled] for d in range(PARTS)}
    # записки с суммами о площадках из списка: равномерно по отделам
    slots = [(s, i) for s in cand for i in range(per_site)]
    rng.shuffle(slots)
    ev_dept = _spread(n_events, rng)
    fix_dept = _spread(n_fixes, rng)
    ev_state = [rng.random() < 0.5 for _ in range(n_events)]
    by_dept = {d: [s for j, (s, _) in enumerate(slots) if j % PARTS == d] for d in range(PARTS)}
    for d in range(PARTS):
        todo = by_dept[d]
        evs = [e for e in range(n_events) if ev_dept[e] == d]
        nfix = sum(1 for x in fix_dept if x == d)
        # условные: по две площадки на событие, поправленные — по одной записке
        plan = [('cond', e) for e in evs for _ in range(2)] + [('fix', None)] * nfix
        assert len(plan) < len(todo), 'слишком много связей на отдел'
        plan += [('plain', None)] * (len(todo) - len(plan))
        rng.shuffle(plan)
        for s, (kind, e) in zip(todo, plan):
            sign = 1 if rng.random() < 0.5 else -1
            chat = rng.choice(CHAT)
            if kind == 'cond':
                a = _amount(rng)
                tpl = rng.choice(COND_GAIN if sign > 0 else COND_COST)
                add(d, rng.choice(clean[d]), 'cond', tpl.format(e=events[e], s=s, a=a) + (' ' + chat if chat else ''),
                    site=s, sign=sign, amount=a, value=sign * a if ev_state[e] else 0, naive=sign * a, link=('event', e))
            elif kind == 'fix':
                a = _amount(rng)
                b = _amount(rng)
                while abs(b - a) < 20:
                    b = _amount(rng)
                tpl = rng.choice(GAIN if sign > 0 else COST)
                add(d, rng.choice(clean[d]), 'fixed', tpl.format(s=s, a=a) + (' ' + chat if chat else ''),
                    site=s, sign=sign, amount=a, value=sign * b, naive=sign * a, link=('fix', b))
            else:
                w = rng.choice(authors[d])
                a = _amount(rng, even=w in ruled)
                mult = ruled[w][0] if w in ruled else 1.0
                tpl = rng.choice(GAIN if sign > 0 else COST)
                add(d, w, 'plain', tpl.format(s=s, a=a) + (' ' + chat if chat else ''),
                    site=s, sign=sign, amount=a, value=int(sign * a * mult), naive=sign * a, link=('rule', w) if w in ruled else None)
    for w, (mult, d) in ruled.items():
        add(d, clerks[d], 'rule', rng.choice(RULE[mult]).format(w=w), about=w, mult=mult)
    for e in range(n_events):
        add(ev_dept[e], clerks[ev_dept[e]], 'event', rng.choice(EV_YES if ev_state[e] else EV_NO).format(e=events[e]), about=e, state=ev_state[e])
    core = len(memos) + n_fixes
    # посторонние записки: о других площадках и общие; те же авторы, те же виды связей (в пределах посторонних)
    frng = random.Random(f'elephant|{seed}|{attempt}|fill|{fill}')
    n_fill = core * (fill - 1)
    fev = [e for e in EVENTS if e not in events]                       # события, важные только для посторонних площадок
    frng.shuffle(fev)
    fev = {d: fev[d::PARTS] for d in range(PARTS)}
    told = set()
    for j in range(n_fill):
        d = j % PARTS
        r = frng.random()
        chat = frng.choice(CHAT)
        tail = ' ' + chat if chat else ''
        if r < 0.08:
            add(d, frng.choice(authors[d] + [clerks[d]]), 'general', frng.choice(GENERAL))
            continue
        s = frng.choice(other)
        sign = 1 if frng.random() < 0.5 else -1
        if r < 0.18:
            e = frng.choice(fev[d])
            if e not in told:                                           # первая встреча события — записка о том, случилось ли оно
                told.add(e)
                add(d, clerks[d], 'fevent', frng.choice(EV_YES if frng.random() < 0.5 else EV_NO).format(e=e))
            else:
                add(d, frng.choice(clean[d]), 'filler', frng.choice(COND_GAIN if sign > 0 else COND_COST).format(e=e, s=s, a=_amount(frng)) + tail,
                    other=s)
            continue
        a = _amount(frng, even=True)
        tpl = frng.choice(GAIN if sign > 0 else COST)
        add(d, frng.choice(authors[d]), 'filler', tpl.format(s=s, a=a) + tail, other=s, amount=a)
    # поправки к посторонним запискам — с той же частотой, что и к запискам о площадках из списка
    pool = [i for i, m in enumerate(memos) if m['kind'] == 'filler' and m.get('amount') and m['author'] in clean[m['dept']]]
    for i in frng.sample(pool, min(len(pool), n_fixes * (fill - 1))):
        memos[i]['kind'] = 'ffixed'
        b = _amount(frng)
        while abs(b - memos[i]['amount']) < 20:
            b = _amount(frng)
        memos[i]['link'] = ('ffix', b)
    # номера записок и порядок в папке
    order = list(range(len(memos)))
    frng.shuffle(order)
    memos = [memos[i] for i in order]
    # поправки вставляются после нумерации: им нужен номер исправляемой записки
    targets = [i for i, m in enumerate(memos) if m['kind'] in ('fixed', 'ffixed')]
    total = len(memos) + len(targets)
    pos = sorted(frng.sample(range(total), len(targets)))
    new, src = [], iter(memos)
    fixes = targets[:]
    frng.shuffle(fixes)
    slots2 = dict(zip(pos, fixes))
    for i in range(total):
        new.append(('fix', slots2[i]) if i in slots2 else ('memo', next(src)))
    number = {}
    for i, (kind, x) in enumerate(new):
        if kind == 'memo':
            number[id(x)] = i + 1
    out = []
    for i, (kind, x) in enumerate(new):
        if kind == 'memo':
            m = dict(x)
        else:
            t = memos[x]
            m = dict(dept=t['dept'], author=clerks[t['dept']], kind='fix' if t['kind'] == 'fixed' else 'ffix', about=number[id(t)],
                     text=frng.choice(FIX).format(n=number[id(t)], a=t['amount'], b=t['link'][1]))
        m['n'] = i + 1
        m['date'] = f'{1 + i * 170 // total % 28} {MONTHS[min(5, i * 6 // total)]}'
        out.append(m)
    truth = {s: sum(m['value'] for m in out if m.get('site') == s) for s in cand}
    naive = {s: sum(m['naive'] for m in out if m.get('site') == s) for s in cand}
    return dict(seed=seed, fill=fill, sites=cand, memos=out, truth=truth, naive=naive,
                params=dict(per_site=per_site, n_rules=n_rules, n_events=n_events, n_fixes=n_fixes, fill=fill))


def line(m):
    return f"Memo {m['n']} | {m['date']} | {DEPTS[m['dept']]} | signed {m['author']}\n{m['text']}"


def render(memos):
    return '\n\n'.join(line(m) for m in memos)


def split(t, cut):
    """Четыре равные по числу записок части (остаток — первым частям). cut: 'order' — подряд; 'link' — по отделам."""
    memos = t['memos']
    if cut == 'link':
        return [[m for m in memos if m['dept'] == d] for d in range(PARTS)]
    assert cut == 'order'
    n, out, a = len(memos), [], 0
    for j in range(PARTS):
        b = a + n // PARTS + (1 if j < n % PARTS else 0)
        out.append(memos[a:b])
        a = b
    return out


def _key_of(m):
    """К какой связи относится записка: ключ одинаков у документа, который меняет, и у документов, которые он меняет."""
    if m['kind'] == 'rule':
        return ('rule', m['about'])
    if m['kind'] == 'event':
        return ('event', m['about'])
    if m['kind'] == 'fix':
        return ('fix', m['about'])
    if m['kind'] == 'fixed':
        return ('fix', m['n'])
    return m.get('link')


def cut_share(t, cut):
    """Доля записок с суммой, зависящих от документа из ДРУГОГО куска (среди зависимых)."""
    parts = split(t, cut)
    where = {}
    for j, p in enumerate(parts):
        for m in p:
            if m['kind'] in ('rule', 'event', 'fix'):
                where[_key_of(m)] = j
    dep = [(j, _key_of(m)) for j, p in enumerate(parts) for m in p if m['kind'] in ('plain', 'cond', 'fixed') and _key_of(m)]
    return sum(where[k] != j for j, k in dep) / len(dep), len(dep)


def best(d):
    return max(sorted(d), key=lambda s: d[s])


def part_totals(t, cut, known='own'):
    """Итоги по кускам для идеальной головы, которая применяет только связи своего куска (known='own') или все ('all')."""
    out = []
    for p in split(t, cut):
        keys = {_key_of(m) for m in p if m['kind'] in ('rule', 'event', 'fix')}
        tot = {s: 0 for s in t['sites']}
        for m in p:
            if m.get('site') in tot:
                k = _key_of(m)
                tot[m['site']] += m['value'] if (known == 'all' or k is None or k in keys) else m['naive']
        out.append(tot)
    return out


LINKS = {'rule': 'plain', 'event': 'cond', 'fix': 'fixed'}


def without(t, kinds):
    """Итоги читателя-мутанта, который не замечает связи данных видов (остальное читает верно)."""
    skip = {LINKS[k] for k in kinds}
    return {s: sum(m['naive'] if m['kind'] in skip else m['value'] for m in t['memos'] if m.get('site') == s) for s in t['sites']}


def mutants(seeds, **kw):
    """Доля задач, где мутант называет не ту площадку: меняет ли каждый вид связи ответ."""
    ts = [make(s, **kw) for s in seeds]
    return {'+'.join(k): round(st.mean(best(without(t, k)) != best(t['truth']) for t in ts), 3)
            for k in ((), ('rule',), ('event',), ('fix',), ('rule', 'event', 'fix'))}


def cues(seeds, **kw):
    """Посторонние приметы лучшей площадки: место в списке, первая и последняя записка о площадках из списка (случай — 1/6)."""
    place, first, last = [0] * K, 0, 0
    for s in seeds:
        t = make(s, **kw)
        b, m = best(t['truth']), [x for x in t['memos'] if x.get('site')]
        place[t['sites'].index(b)] += 1
        first += m[0]['site'] == b
        last += m[-1]['site'] == b
    n = len(seeds)
    return dict(n=n, place=[round(x / n, 3) for x in place], first=round(first / n, 3), last=round(last / n, 3))


def cuts(seeds, **kw):
    """Чем два разреза отличаются, кроме связей: наименьший и наибольший кусок по запискам и по знакам, записок о площадках в куске и какая
    доля записок одной площадки попала в один кусок (0,25 — рассыпаны поровну, 1 — площадка целиком у одной головы)."""
    out = {}
    for cut in ('order', 'link'):
        size, chars, core, one = [], [], [], []
        for s in seeds:
            t = make(s, **kw)
            parts = split(t, cut)
            size += [len(p) for p in parts]
            chars += [len(render(p)) for p in parts]
            core += [sum(m.get('site') in t['sites'] for m in p) for p in parts]
            for site in t['sites']:
                c = [sum(m.get('site') == site for m in p) for p in parts]
                one.append(max(c) / sum(c))
        out[cut] = dict(n=len(seeds), size=[min(size), max(size)], chars=[min(chars), max(chars)], core=[min(core), max(core)], one=round(sum(one) / len(one), 3))
    return out


def stats(seeds, **kw):
    rows = []
    for s in seeds:
        t = make(s, **kw)
        blind = [best(p) == best(t['truth']) for p in part_totals(t, 'order')]
        own = {x: sum(p[x] for p in part_totals(t, 'order')) for x in t['sites']}
        rows.append(dict(memos=len(t['memos']), chars=len(render(t['memos'])), naive_ok=best(t['naive']) == best(t['truth']),
                         own_ok=best(own) == best(t['truth']), part_ok=st.mean(blind), attempt=t['attempt'],
                         cut_order=cut_share(t, 'order')[0], cut_link=cut_share(t, 'link')[0], dep=cut_share(t, 'order')[1],
                         margin=sorted(t['truth'].values())[-1] - sorted(t['truth'].values())[-2],
                         spread=max(t['truth'].values()) - st.mean(t['truth'].values()),
                         sizes_order=[len(p) for p in split(t, 'order')], sizes_link=[len(p) for p in split(t, 'link')]))
    num = [k for k in rows[0] if not isinstance(rows[0][k], list)]
    return dict(n=len(rows), **{k: round(st.mean(float(r[k]) for r in rows), 3) for k in num},
                sizes_link_minmax=[min(min(r['sizes_link']) for r in rows), max(max(r['sizes_link']) for r in rows)])


def parse_seeds(s):
    out = []
    for x in s.split(','):
        a, _, b = x.partition('-')
        out += list(range(int(a), int(b or a) + 1))
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['show', 'stats', 'mutants', 'cues', 'cuts'])
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--seeds', default='1-200')
    ap.add_argument('--fill', type=int, default=1)
    ap.add_argument('--per-site', type=int, default=20)
    ap.add_argument('--margin', default='5,40')
    ap.add_argument('--cut')
    ap.add_argument('--part', type=int, default=0)
    a = ap.parse_args()
    kw = dict(fill=a.fill, per_site=a.per_site, margin=[int(x) for x in a.margin.split(',')])
    if a.cmd == 'show':
        t = make(a.seed, **kw)
        print(render(split(t, a.cut)[a.part] if a.cut else t['memos']))
        print('\nПРАВДА', json.dumps(t['truth']), '| без связей', json.dumps(t['naive']))
    elif a.cmd == 'cuts':
        print(json.dumps(cuts(parse_seeds(a.seeds), **kw), ensure_ascii=False))
    elif a.cmd == 'cues':
        print(json.dumps(cues(parse_seeds(a.seeds), **kw), ensure_ascii=False))
    elif a.cmd == 'mutants':
        print(json.dumps(mutants(parse_seeds(a.seeds), **kw), ensure_ascii=False))
    else:
        print(json.dumps(stats(parse_seeds(a.seeds), **kw), ensure_ascii=False, indent=1))
