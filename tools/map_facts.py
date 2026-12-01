"""Факты для пересборки разделов 4–8 карты проекта (docs/PROJECT_MAP.md). Слова автора 01.12.2026: «да пересобери. Но опять же работа
только на внешних ресурсах». Считается заданием GitHub Actions (gha_par/map_facts.sh) на полной истории; в сессии — только сверка и текст.
  python3 tools/map_facts.py <папка вывода> [--check-log файл вывода `ledger.py check`] [--quick]
Пишет facts.json (числа для карты) и digest.md (выжимка для чтения). --quick — проба кода на малой части (первые опыты и записи), не для карты.
Что собирает:
  §4 ошибки   — journal/ERRORS.md: записи по месяцам, доля записей с замком, кто нашёл, какие записи чаще всего названы корнем в более поздних;
  §5 активы   — experiments/* и gha_out/*: файлы данных, число записей, самые большие наборы и имена их полей;
  §6 оценщик  — реестр (статус, вес, текст утверждения) и калибровка ожиданий Claude по линиям;
  §7 слабости — вывод `ledger.py check` по видам, опыты без отчёта, пункты «Слабость» из дополнений карты;
  §8 «вдвое»  — все упоминания критерия в карте и реестре."""
import collections, glob, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
ID = r'[A-ZА-ЯЁ][A-ZА-ЯЁ0-9]*(?:-[A-ZА-ЯЁ0-9]+)*-\d+[A-Z]?'
rd = lambda p: open(os.path.join(ROOT, p), encoding='utf-8', errors='replace').read()


def sh(*a):
    return subprocess.run(a, capture_output=True, text=True, cwd=ROOT).stdout


# ---------- §4: журнал ошибок ----------
HDR = re.compile(r'^## №\s*(\d+)\s*(?:\[([^\]]*)\]\s*)?\(([^)]*)\)\s*(.*)$')   # в скобках — дата или промежуток дат («30.09–01.10.2026»)
DATE = re.compile(r'(\d{2})\.(\d{2})\.(\d{4})')


def errors_facts(quick=False):
    ren = json.loads(rd('journal/renumber_2026-11-30.json'))
    old_n = {int(k): v for k, v in ren['errors'][0]['map'].items()}; old_k = {int(k): v for k, v in ren['errors'][1]['map'].items()}
    late = {}                                              # ветки, влитые 01.12.2026: {ветка: {прежний номер: новый}}
    if os.path.exists(os.path.join(ROOT, 'journal', 'renumber_2026-12-01.json')):
        late = {x['branch']: {int(k): v for k, v in x['map'].items()} for x in json.loads(rd('journal/renumber_2026-12-01.json'))['errors']}
    block, entries, cur = 'до слияния', [], None
    for line in rd('journal/ERRORS.md').split('\n'):
        m2 = re.match(r'^> \*\*Слияние ветки `([^`]+)`', line)
        if m2: block = m2.group(1); cur = None; continue   # блок одной ветки, влитой 01.12.2026
        if line.startswith('> **Слияние веток'):
            block = 'cool-noether' if 'cool-noether-5t2y40' in line and 'Отсюда' in line else ('eloquent-knuth' if 'eloquent-knuth' in line else 'после слияния'); cur = None; continue
        m = HDR.match(line); d = DATE.search(m.group(3)) if m else None
        if m and d:
            note = m.group(2) or ''
            blk = 'после слияния' if (block in late and not note.startswith('до слияния')) else block     # в блоке влитой ветки — только её записи (с пометкой в заголовке)
            cur = dict(n=int(m.group(1)), note=note, date=f'{d.group(3)}-{d.group(2)}-{d.group(1)}', title=m.group(4).strip(), block=blk, body=[])
            entries.append(cur)
        elif line.startswith('## '): cur = None
        elif cur is not None: cur['body'].append(line)
    if quick: entries = entries[:30]
    for e in entries:
        body = '\n'.join(e['body']); e['chars'] = len(body); e['points'] = len(re.findall(r'^\d+\. ', body, re.M))
        e['lock'] = bool(re.search(r'[Зз]амок|[Зз]амки|[Зз]амком', body))
        e['found_by_council'] = bool(re.search(r'наш[ёе]л[аи]? совет|совет \d+ (?:наш[ёе]л|заметил)|наш[ёе]л[аи]? (?:три )?линз', e['title'] + ' ' + body))
        e['found_by_author'] = bool(re.search(r'автор (?:заметил|указал|спросил|напомнил|поправил)|— автор:|по слову автора', e['title'] + ' ' + body))
        refs = set()
        for m in re.finditer(r'(Z |K )?№\s?(\d{1,3})(?:\s?[–-]\s?(\d{1,3}))?', body):
            a = int(m.group(2)); b = int(m.group(3)) if m.group(3) and 0 < int(m.group(3)) - a <= 10 else a
            for x in range(a, b + 1):
                if not m.group(1):                                   # ссылки внутри блока ветки стоят в её прежних номерах
                    if e['block'] == 'cool-noether': x = old_n.get(x, x)
                    if e['block'] == 'eloquent-knuth': x = old_k.get(x, x)
                    if e['block'] in late: x = late[e['block']].get(x, x)
                if x != e['n']: refs.add(x)
        e['refs'] = sorted(refs); del e['body']
    known = {e['n'] for e in entries}; cited = collections.Counter()
    for e in entries:
        for x in e['refs']:
            if x < e['n'] or x in known: cited[x] += 1
    title = {e['n']: e['title'] for e in entries}
    by_month = collections.Counter(e['date'][:7] for e in entries)
    first = min(e['n'] for e in entries)
    return dict(
        entries_with_header=len(entries), first_header_number=first, last_number=max(e['n'] for e in entries),
        early_note=f'записи № 1–{first - 1} идут списками по сессиям, без заголовка с номером; в разбор по заголовкам они не входят',
        by_month=dict(sorted(by_month.items())), by_block=dict(collections.Counter(e['block'] for e in entries)),
        with_lock=sum(e['lock'] for e in entries), found_by_council=sum(e['found_by_council'] for e in entries), found_by_author=sum(e['found_by_author'] for e in entries),
        citing_earlier=sum(1 for e in entries if any(x < e['n'] for x in e['refs'])),
        chars_total=sum(e['chars'] for e in entries), points_total=sum(e['points'] for e in entries),
        lock_by_month={k: [sum(1 for e in entries if e['date'][:7] == k and e['lock']), v] for k, v in sorted(by_month.items())},
        most_cited=[dict(n=n, cited_by=c, title=title.get(n, '(запись старого формата, № 1–%d)' % (first - 1))[:160]) for n, c in cited.most_common(15)],
        entries=[{k: e[k] for k in ('n', 'date', 'block', 'lock', 'points', 'chars', 'refs')} | dict(title=e['title'][:140]) for e in entries])


# ---------- §5: активы ----------
TRUTH = {'truth', 'true', 'correct', 'is_correct', 'gold', 'label', 'target', 'expected', 'ok', 'right', 'exact', 't', 'T', 't_ind', 'T_ind', 'true_y', 'verdict', 'held'}


def data_file(p):
    """→ (число записей, имена полей первой записи). Записи: строки jsonl; длина списка json; для словаря — длина самого длинного списка внутри или число ключей."""
    try:
        if p.endswith('.jsonl'):
            n, keys = 0, []
            with open(p, encoding='utf-8', errors='replace') as f:
                for line in f:
                    if line.strip():
                        if n == 0:
                            try: j = json.loads(line); keys = list(j)[:14] if isinstance(j, dict) else []
                            except Exception: pass
                        n += 1
            return n, keys
        if os.path.getsize(p) > 60_000_000: return 0, ['(файл больше 60 МБ — не читался)']
        j = json.load(open(p, encoding='utf-8', errors='replace'))
        if isinstance(j, list): return len(j), (list(j[0])[:14] if j and isinstance(j[0], dict) else [])
        if isinstance(j, dict):
            lists = [(k, v) for k, v in j.items() if isinstance(v, list)]
            if lists:
                k, v = max(lists, key=lambda kv: len(kv[1])); return len(v), [f'{k}[]'] + (list(v[0])[:12] if v and isinstance(v[0], dict) else [])
            return len(j), list(j)[:14]
    except Exception as e:
        return 0, [f'(не прочитан: {type(e).__name__})']
    return 0, []


def line_of(name):
    m = re.search(ID, name.upper().replace('_', '-'))
    if m: return re.sub(r'-\d+[A-Z]?$', '', m.group(0))
    m = re.match(r'([A-Za-zА-Яа-я]+)', name)
    return (m.group(1).upper() if m else name.upper())


def assets_facts(quick=False):
    dirs = sorted(glob.glob(os.path.join(ROOT, 'experiments', '*'))) + sorted(glob.glob(os.path.join(ROOT, 'gha_out', '*')))
    dirs = [d for d in dirs if os.path.isdir(d)]
    if quick: dirs = dirs[:4] + dirs[-3:]
    out = []
    for d in dirs:
        rel = os.path.relpath(d, ROOT); top = rel.split(os.sep)[0]; name = os.path.basename(d)
        nf = by = nd = rec = 0; big = []
        for base, _, files in os.walk(d):
            if '__pycache__' in base: continue
            for f in files:
                p = os.path.join(base, f); s = os.path.getsize(p); nf += 1; by += s
                if f.endswith(('.json', '.jsonl')):
                    n, keys = data_file(p); nd += 1; rec += n; big.append((n, s, os.path.relpath(p, ROOT), keys))
        big.sort(reverse=True)
        out.append(dict(dir=rel, top=top, line=line_of(re.sub(r'^\d{4}-\d{2}-\d{2}_', '', name)), files=nf, bytes=by, data_files=nd, records=rec,
                        has_report=bool(glob.glob(os.path.join(d, 'REPORT*.md'))), has_prereg=bool(glob.glob(os.path.join(d, 'PREREG*.md'))),
                        biggest=[dict(records=n, bytes=s, path=p, keys=k, truth_keys=sorted(set(x.rstrip('[]') for x in k) & TRUTH)) for n, s, p, k in big[:3]]))
    lines = collections.OrderedDict()
    for a in out:
        L = lines.setdefault(a['line'], dict(dirs_experiments=0, dirs_gha_out=0, files=0, bytes=0, data_files=0, records=0))
        L['dirs_' + a['top']] = L.get('dirs_' + a['top'], 0) + 1
        for k in ('files', 'bytes', 'data_files', 'records'): L[k] += a[k]
    return dict(dirs=out, by_line=lines, total=dict(dirs=len(out), files=sum(a['files'] for a in out), bytes=sum(a['bytes'] for a in out),
                                                    data_files=sum(a['data_files'] for a in out), records=sum(a['records'] for a in out)))


# ---------- §6: реестр и калибровка ----------
def registry_facts():
    cl = collections.OrderedDict()
    for l in rd('claims.jsonl').split('\n'):
        if not l.strip(): continue
        e = json.loads(l); c = cl.setdefault(e['id'], dict(id=e['id'], text='', status='', why='', updated='', sets=0))
        if e['op'] == 'add': c.update(text=e['text'], status=e['status'], updated=e['ts'])
        else: c.update(status=e['status'], why=e.get('why', ''), updated=e['ts']); c['sets'] += 1
    w = {m.group(1): float(m.group(2)) for m in re.finditer(r'^\| (C-\d+) \| ([+-]?\d+(?:\.\d+)?) \|', sh(sys.executable, 'tools/support_bits.py'), re.M)}
    for c in cl.values():
        m = re.search(ID, c['text'][:60]); c['line'] = re.sub(r'-\d+[A-Z]?$', '', m.group(0)) if m else '—'; c['bits'] = w.get(c['id'])
    return dict(n=len(cl), by_status=dict(collections.Counter(c['status'] for c in cl.values())), with_bits=len(w),
                claims=[dict(id=c['id'], line=c['line'], status=c['status'], bits=c['bits'], sets=c['sets'], updated=c['updated'],
                             text=re.sub(r'\s+', ' ', c['text'])[:420], why=re.sub(r'\s+', ' ', c['why'])[:300]) for c in cl.values()])


def calibration_facts():
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import self_calibration as sc
    rows = [r for r in sc.expand() if r[5] is not None]
    def stat(v):
        n = len(v); return dict(n=n, brier=round(sum((p - t) ** 2 for p, t in v) / n, 4), mean_p=round(sum(p for p, _ in v) / n, 3), hit=round(sum(t for _, t in v) / n, 3)) if n else dict(n=0)
    by = collections.OrderedDict()
    for r in rows: by.setdefault(line_of(r[0]), []).append((r[4], r[5]))
    after = [(r[4], r[5]) for r in rows if str(r[6]).startswith('(после пилота)')]
    return dict(all=stat([(r[4], r[5]) for r in rows]), excluding_after_pilot=stat([(r[4], r[5]) for r in rows if not str(r[6]).startswith('(после пилота)')]),
                after_pilot=stat(after), pending=sum(1 for r in sc.expand() if r[5] is None),
                by_line={k: stat(v) for k, v in sorted(by.items(), key=lambda kv: -len(kv[1]))})


# ---------- §7: слабости ----------
KINDS = (('хеш предрегистрации не подтверждён историей', 'не подтверждён историей'), ('числа отчёта не найдены в данных папки', 'не найдены в файлах данных'),
         ('код изменён после прогона без DEVIATIONS.md', 'DEVIATIONS'), ('результаты после отчёта без новой предрегистрации', 'после отчёта'),
         ('коммит предрегистрации не запушен', 'не запушен'), ('PREREG ссылается на совет, стенограммы нет', 'стенограммы'),
         ('прогон или отчёт без предрегистрации', 'без предрегистрации'), ('нет строки «кто раньше»', 'кто раньше'),
         ('есть отчёт, но нет утверждения в реестре', 'нет утверждения'), ('статус без опоры или против опоры', 'статус'))


def check_facts(path):
    if not path or not os.path.exists(path): return dict(note='вывод ledger.py check не передан')
    L = [l.strip() for l in open(path, encoding='utf-8', errors='replace')]
    bad = [l for l in L if '✗' in l]; warn = [l for l in L if '⚠' in l]
    def kind(l):
        for k, pat in KINDS:
            if pat in l: return k
        return 'прочее'
    return dict(violations=len(bad), warnings=len(warn), by_kind=dict(collections.Counter(map(kind, bad)).most_common()),
                shallow=any('история обрезана' in l for l in L), lines=[l[:260] for l in bad], warn_by_exp=len({l.split(':')[0] for l in warn}))


def map_facts():
    cur, secs, weak, twice = None, [], [], []
    for line in rd('docs/PROJECT_MAP.md').split('\n'):
        m = re.match(r'^## (\d+)\. (.*)$', line)
        if m: cur = int(m.group(1)); secs.append(dict(n=cur, title=m.group(2)[:150])); continue
        if cur and cur >= 9 and re.search(r'\*\*Слабост[ьи]', line): weak.append(dict(section=cur, text=re.sub(r'\s+', ' ', line.strip())[:420]))
        if cur and 'вдвое' in line: twice.append(dict(section=cur, text=re.sub(r'\s+', ' ', line.strip())[:360]))
    return dict(sections=len(secs), last_section=secs[-1] if secs else None, weaknesses=weak, twice=twice, titles=secs)


def general_facts():
    exps = [d for d in sorted(glob.glob(os.path.join(ROOT, 'experiments', '2*'))) if os.path.isdir(d)]
    no_rep = [os.path.basename(d) for d in exps if not glob.glob(os.path.join(d, 'REPORT*.md'))]
    return dict(experiment_dirs=len(exps), with_report=len(exps) - len(no_rep), without_report=no_rep,
                prereg_files=len(glob.glob(os.path.join(ROOT, 'experiments', '*', 'PREREG*.md'))),
                council_transcripts=len(glob.glob(os.path.join(ROOT, 'docs', 'council', '*_session*.md'))),
                chat_exports=len(glob.glob(os.path.join(ROOT, 'journal', 'CHAT_*.md'))), tools=len(glob.glob(os.path.join(ROOT, 'tools', '*.py'))),
                gha_par_jobs=len(glob.glob(os.path.join(ROOT, 'gha_par', '*.sh'))), gha_out_dirs=len([d for d in glob.glob(os.path.join(ROOT, 'gha_out', '*')) if os.path.isdir(d)]),
                tracked_files=len(sh('git', 'ls-files').split('\n')) - 1, commits=int(sh('git', 'rev-list', '--count', 'HEAD').strip() or 0),
                shallow=sh('git', 'rev-parse', '--is-shallow-repository').strip(), head=sh('git', 'rev-parse', 'HEAD').strip())


def digest(F):
    mb = lambda b: f'{b / 1e6:.1f} МБ'.replace('.', ',')
    e, a, r, c, k, m, g = F['errors'], F['assets'], F['registry'], F['calibration'], F['check'], F['map'], F['general']
    L = ['# Выжимка фактов для разделов 4–8 карты', '', f"Коммит {g['head'][:8]}; коммитов в истории {g['commits']}; история обрезана: {g['shallow']}.", '',
         '## §4. Журнал ошибок', f"- записей с заголовком: {e['entries_with_header']} (№ {e['first_header_number']}–{e['last_number']}); {e['early_note']};",
         f"- по месяцам: {e['by_month']}; по блокам: {e['by_block']};", f"- с замком: {e['with_lock']}; по месяцам [с замком, всего]: {e['lock_by_month']};",
         f"- в заголовке или тексте «нашёл совет / линзы»: {e['found_by_council']}; «автор заметил / указал…»: {e['found_by_author']}; ссылаются на более раннюю запись: {e['citing_earlier']};",
         '- чаще всего названы в более поздних записях:'] + [f"  - № {x['n']} — в {x['cited_by']} записях: {x['title']}" for x in e['most_cited']]
    L += ['', '## §5. Активы', f"- каталогов {a['total']['dirs']}, файлов {a['total']['files']}, {mb(a['total']['bytes'])}; файлов данных {a['total']['data_files']}, записей {a['total']['records']};", '',
          '| линия | каталогов опытов | каталогов вывода | файлов | объём | файлов данных | записей |', '|---|---|---|---|---|---|---|']
    for name, v in sorted(a['by_line'].items(), key=lambda kv: -kv[1]['records'])[:45]:
        L.append(f"| {name} | {v.get('dirs_experiments', 0)} | {v.get('dirs_gha_out', 0)} | {v['files']} | {mb(v['bytes'])} | {v['data_files']} | {v['records']} |")
    L += ['', 'Самые большие наборы (по числу записей):']
    top = sorted((b | dict(dir=d['dir']) for d in a['dirs'] for b in d['biggest']), key=lambda b: -b['records'])[:40]
    L += [f"- {b['records']} записей, {mb(b['bytes'])}: `{b['path']}` — поля {b['keys'][:10]}" + (f"; поля правды: {b['truth_keys']}" if b['truth_keys'] else '') for b in top]
    L += ['', '## §6. Реестр и калибровка', f"- утверждений {r['n']}: {r['by_status']}; с весом {r['with_bits']};",
          f"- калибровка: все с исходом {c['all']}; без записанных после пилота {c['excluding_after_pilot']}; после пилота {c['after_pilot']}; ждут исхода {c['pending']};", '',
          '| линия | n | Брайер | средняя уверенность | доля сбывшихся |', '|---|---|---|---|---|']
    L += [f"| {name} | {v['n']} | {v['brier']} | {v['mean_p']} | {v['hit']} |" for name, v in c['by_line'].items()]
    L += ['', 'Утверждения (статус, вес, начало текста, последняя причина смены статуса):']
    L += [f"- {x['id']} [{x['line']}] {x['status']}" + (f", {x['bits']:+.1f} бит" if x['bits'] is not None else '') + f": {x['text'][:300]}" + (f" ⟶ {x['why'][:200]}" if x['why'] else '') for x in r['claims']]
    L += ['', '## §7. Слабости', f"- `ledger.py check`: нарушений {k.get('violations')}, предупреждений {k.get('warnings')}; история обрезана: {k.get('shallow')}; по видам: {k.get('by_kind')};",
          f"- каталогов опытов {g['experiment_dirs']}, с отчётом {g['with_report']}, без отчёта {len(g['without_report'])}: {', '.join(g['without_report'])};",
          f"- файлов PREREG {g['prereg_files']}, стенограмм совета {g['council_transcripts']}, выгрузок чата {g['chat_exports']}, инструментов {g['tools']}, заданий gha_par {g['gha_par_jobs']}, каталогов gha_out {g['gha_out_dirs']}, файлов в репозитории {g['tracked_files']};",
          '', 'Пункты «Слабость» из дополнений карты:'] + [f"- §{x['section']}: {x['text']}" for x in m['weaknesses']]
    L += ['', 'Нарушения `ledger.py check`:'] + [f'- {x}' for x in k.get('lines', [])]
    L += ['', '## §8. «Вдвое»'] + [f"- §{x['section']}: {x['text']}" for x in m['twice']]
    L += [f"- реестр {x['id']} [{x['status']}]: {x['text'][:300]}" for x in r['claims'] if 'вдвое' in x['text']]
    return '\n'.join(L) + '\n'


def main():
    out = sys.argv[1]; quick = '--quick' in sys.argv
    chk = sys.argv[sys.argv.index('--check-log') + 1] if '--check-log' in sys.argv else None
    os.makedirs(out, exist_ok=True)
    F = dict(quick=quick, general=general_facts(), errors=errors_facts(quick), assets=assets_facts(quick), registry=registry_facts(),
             calibration=calibration_facts(), check=check_facts(chk), map=map_facts())
    json.dump(F, open(os.path.join(out, 'facts.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(os.path.join(out, 'digest.md'), 'w', encoding='utf-8').write(digest(F))
    print(f"факты собраны: записей ERRORS {F['errors']['entries_with_header']}, каталогов {F['assets']['total']['dirs']}, записей данных {F['assets']['total']['records']}, "
          f"утверждений {F['registry']['n']}, нарушений проверки {F['check'].get('violations')}, пунктов «Слабость» {len(F['map']['weaknesses'])}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
