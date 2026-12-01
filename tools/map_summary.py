"""Сводка линий программы из реестра — для docs/PROJECT_MAP.md (раздел «Сводка после слияния»). Запуск: python3 tools/map_summary.py
Зачем: сводная часть карты (разделы 1–8) написана 27.09.2026, итоги более поздних линий стоят только в дополнениях (слабость, названная
в §50). Таблица ниже собирается из claims.jsonl (статусы) и journal/support_bits.json (веса) кодом: числа руками не набираются.
Линия — буквенная часть номера опыта в начале текста утверждения («CHILD-01 (P1): …» → CHILD). Раздел карты — по номеру опыта в заголовке раздела."""
import collections, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
ST = ['подтверждено', 'опровергнуто', 'разницы нет', 'гипотеза', 'план', 'по памяти', 'чужое']
ID = r'[A-ZА-ЯЁ][A-ZА-ЯЁ0-9]*(?:-[A-ZА-ЯЁ0-9]+)*-\d+[A-Z]?'
EXP = re.compile(r'\s*\[?(' + ID + ')')


def claims():
    cl = {}
    for l in open(os.path.join(ROOT, 'claims.jsonl'), encoding='utf-8'):
        if not l.strip(): continue
        e = json.loads(l)
        c = cl.setdefault(e['id'], dict(id=e['id'], text='', status='', exps=[]))
        if e['op'] == 'add': c.update(text=e['text'], status=e['status'])
        else: c['status'] = e['status']
        for x in re.findall(r'experiments/\d{4}-\d{2}-\d{2}_(' + ID + ')/', e.get('support', '') or ''):   # повторы и контроли приходят сменой статуса с опорой
            if x not in c['exps']: c['exps'].append(x)
    return cl


def bits():
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'support_bits.py')], capture_output=True, text=True).stdout
    return {m.group(1): float(m.group(2)) for m in re.finditer(r'^\| (C-\d+) \| ([+-]?\d+(?:\.\d+)?) \|', r, re.M)}


def sections():
    """head: {опыт: разделы, в заголовке которых он назван}; body: {опыт: первые два раздела с 9-го, где он назван в тексте}"""
    head, body, cur = collections.defaultdict(list), collections.defaultdict(list), None
    for l in open(os.path.join(ROOT, 'docs', 'PROJECT_MAP.md'), encoding='utf-8'):
        m = re.match(r'^## (\d+)\. (.*)$', l)
        if m:
            cur = int(m.group(1))
            for e in set(re.findall(ID, m.group(2))): head[e].append(cur)
        elif cur and cur >= 9:
            for e in set(re.findall(ID, l)):
                if cur not in body[e]: body[e].append(cur)
    return dict(head=dict(head), body={e: v[:2] for e, v in body.items()})


def main():
    cl, w, sec = claims(), bits(), sections()
    lines = collections.OrderedDict(); other = []
    for c in cl.values():
        m = EXP.match(c['text']) or re.search(ID, c['text'][:60])
        if not m: other.append(c); continue
        e = m.group(1) if m.re is EXP else m.group(0); line = re.sub(r'-\d+[A-Z]?$', '', e)
        L = lines.setdefault(line, dict(exps=[], ids=[], st=collections.Counter(), best=None))
        for x in [e] + [x for x in c['exps'] if x.startswith(line + '-')]:
            if x not in L['exps']: L['exps'].append(x)
        L['ids'].append(c['id']); L['st'][c['status']] += 1
        b = w.get(c['id'])
        if b is not None and c['status'] == 'подтверждено' and (L['best'] is None or b > L['best'][1]): L['best'] = (c['id'], b)
    num = lambda i: int(i.split('-')[1])
    def span(ids):
        ids = sorted(ids, key=num); out = []; a = b = ids[0]
        for i in ids[1:]:
            if num(i) == num(b) + 1: b = i
            else: out.append(a if a == b else f'{a}…{b}'); a = b = i
        out.append(a if a == b else f'{a}…{b}'); return ', '.join(out)
    print('| Линия | Опыты (с повторами) | Утверждения | Подтверждено | Опровергнуто | Разницы нет | Гипотеза | Наибольший вес, бит | Разделы карты |')
    print('|---|---|---|---|---|---|---|---|---|')
    tot = collections.Counter()
    for line, L in lines.items():
        ss = sorted({s for e in L['exps'] for s in sec['head'].get(e, [])}); tot.update(L['st'])
        early = min(num(i) for i in L['ids']) < 35      # линии до первой редакции карты (27.09) и её дополнений 28.09–07.10: их дом — разделы 2–3 и 9–10
        if not ss and not early: ss = sorted({s for e in L['exps'] for s in sec['body'].get(e, [])})
        best = f"{L['best'][0]}: {L['best'][1]:+.1f}".replace('.', ',') if L['best'] else '—'
        print(f"| {line} | {', '.join(sorted(L['exps']))} | {span(L['ids'])} | {L['st']['подтверждено'] or '—'} | {L['st']['опровергнуто'] or '—'} | {L['st']['разницы нет'] or '—'} | "
              f"{L['st']['гипотеза'] or '—'} | {best} | {', '.join('§' + str(s) for s in ss) or '§2–3, §9–10'} |")
    o = collections.Counter(c['status'] for c in other); tot.update(o)
    print(f"| без номера опыта | ранние линии и арены | {span([c['id'] for c in other])} | {o['подтверждено'] or '—'} | {o['опровергнуто'] or '—'} | {o['разницы нет'] or '—'} | {o['гипотеза'] or '—'} | — | §2–3, §9–10 |")
    print(f"| **всего** | | {len(cl)} | {tot['подтверждено']} | {tot['опровергнуто']} | {tot['разницы нет']} | {tot['гипотеза']} | | |")
    rest = {k: v for k, v in tot.items() if k not in ('подтверждено', 'опровергнуто', 'разницы нет', 'гипотеза')}
    print(f"\nПрочие статусы: {', '.join(f'{k} {v}' for k, v in rest.items()) or 'нет'}.")
    print('\nОпровергнуто (начало текста утверждения из реестра):')
    for c in sorted((c for c in cl.values() if c['status'] == 'опровергнуто'), key=lambda c: num(c['id'])):
        t = re.sub(r'\s+', ' ', c['text']).replace('|', '/')
        print(f"- {c['id']} — {t[:150].rstrip()}{'…' if len(t) > 150 else ''}")


if __name__ == '__main__':
    main()
