"""Опись веток origin, не влитых в main: что в них есть такого, чего нет в main. Слова автора 01.12.2026: «Ветки тоже закрой если нет
ничего интересного… работа только на внешних ресурсах». Считается заданием GitHub Actions (gha_par/branch_inventory.sh) на полной истории.
  python3 tools/branch_inventory.py <папка вывода> [ветка …]      (без списка — все ветки origin, не влитые в origin/main)
Пишет inventory.json и inventory.md. По каждой ветке:
  - коммиты сверх main (число, даты, темы);
  - файлы, изменённые веткой после расхождения с main, которых в main нет или они там другие: число, объём, каталоги;
  - записи журналов, которых нет в main: заголовки ERRORS и DECISIONS, утверждения реестра, выгрузки чата;
  - каталоги опытов, которых нет в main, и начало их README / PREREG / REPORT;
  - строки вида ключей и адресов почты в таких файлах — только счёт, без значений.
Ничего не меняет: только git-чтение."""
import collections, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BASE = 'origin/main'
SECRET = [('ключ вида sk-', r'\bsk-[A-Za-z0-9_-]{16,}'), ('токен GitHub', r'\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{16,}'), ('ключ Kaggle', r'KGAT_[A-Za-z0-9]{8,}'),
          ('токен Modal', r'\b(?:ak|as)-[A-Za-z0-9]{12,}'), ('адрес почты', r'[A-Za-z0-9._%+-]+@(?!anthropic\.com|users\.noreply\.github\.com|example\.)[A-Za-z0-9.-]+\.[a-z]{2,}')]


def git(*a):
    return subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True, errors='replace').stdout


def show(ref, path):
    return git('show', f'{ref}:{path}')


def blob(ref, path):
    return git('rev-parse', '-q', '--verify', f'{ref}:{path}').strip()


def headers(text, pat):
    return [re.sub(r'\s+', ' ', m.group(0))[:170] for m in re.finditer(pat, text, re.M)]


def one(b):
    mb = git('merge-base', b, BASE).strip()
    log = [l.split('|', 2) for l in git('log', '--format=%h|%ad|%s', '--date=format:%Y-%m-%d %H:%M', f'{BASE}..{b}').split('\n') if l]
    R = dict(branch=b, head=git('rev-parse', b).strip(), merge_base=mb, merge_base_date=git('log', '-1', '--format=%ad', '--date=format:%Y-%m-%d', mb).strip() if mb else None,
             ahead=len(log), behind=int(git('rev-list', '--count', f'{b}..{BASE}').strip() or 0),
             first_commit=log[-1][1] if log else None, last_commit=log[0][1] if log else None, commits=[dict(h=h, date=d, subject=s[:150]) for h, d, s in log])
    if not mb: R['note'] = 'общего предка с main нет'; return R
    changed = [l.split('\t') for l in git('diff', '--name-status', '--no-renames', mb, b).split('\n') if l]
    uniq, same, deleted = [], 0, 0
    for st, path in ((c[0], c[-1]) for c in changed):
        if st == 'D': deleted += 1; continue
        hb, hm = blob(b, path), blob(BASE, path)
        if hb and hb == hm: same += 1; continue
        size = int(git('cat-file', '-s', hb).strip() or 0) if hb else 0
        uniq.append(dict(path=path, bytes=size, in_main=bool(hm)))
    R.update(changed=len(changed), same_as_main=same, deleted_by_branch=deleted, unique_files=len(uniq), unique_bytes=sum(u['bytes'] for u in uniq),
             unique_new_files=sum(1 for u in uniq if not u['in_main']), unique_modified_files=sum(1 for u in uniq if u['in_main']))
    top = collections.Counter(); topb = collections.Counter()
    for u in uniq:
        k = '/'.join(u['path'].split('/')[:2]) if '/' in u['path'] else u['path']; top[k] += 1; topb[k] += u['bytes']
    R['dirs'] = [dict(dir=k, files=n, bytes=topb[k]) for k, n in top.most_common(40)]
    R['biggest'] = sorted(uniq, key=lambda u: -u['bytes'])[:12]
    ext = collections.Counter(os.path.splitext(u['path'])[1] or '(без расширения)' for u in uniq); R['by_ext'] = dict(ext.most_common(12))
    # журналы: записи, которых нет в main
    J = {}
    for path, pat in (('journal/ERRORS.md', r'^## .*$'), ('journal/DECISIONS.md', r'^## .*$')):
        hb, hm = headers(show(b, path), pat), set(headers(show(BASE, path), pat)); J[path] = [h for h in hb if h not in hm]
    eb = show(b, 'journal/ERRORS.md'); em = show(BASE, 'journal/ERRORS.md')
    J['ERRORS: строк в ветке / в main'] = [len(eb.split('\n')), len(em.split('\n'))]
    main_claims = {json.loads(l)['text'] for l in show(BASE, 'claims.jsonl').split('\n') if l.strip() and json.loads(l)['op'] == 'add'}
    J['claims'] = [f"{json.loads(l)['id']} [{json.loads(l)['status']}] {json.loads(l)['text'][:170]}" for l in show(b, 'claims.jsonl').split('\n')
                   if l.strip() and json.loads(l)['op'] == 'add' and json.loads(l)['text'] not in main_claims]
    J['chat'] = [u['path'] for u in uniq if u['path'].startswith('journal/CHAT_') and not u['in_main']]
    J['council'] = [u['path'] for u in uniq if u['path'].startswith('docs/council/') and not u['in_main']]
    R['journals'] = J
    # каталоги опытов и документы, которых нет в main
    exp = sorted({'/'.join(u['path'].split('/')[:2]) for u in uniq if u['path'].startswith('experiments/') and not u['in_main']})
    main_dirs = set(git('ls-tree', '-d', '--name-only', BASE, 'experiments/').split('\n'))
    R['experiment_dirs_new'] = [d for d in exp if d not in main_dirs]; R['experiment_dirs_changed'] = [d for d in exp if d in main_dirs]
    docs = [u for u in uniq if not u['in_main'] and u['path'].endswith('.md') and not u['path'].startswith(('journal/CHAT_', 'docs/council/', 'gha_out/'))]
    key = lambda u: (0 if re.search(r'(README|REPORT[^/]*|PREREG[^/]*|HYPOTHESIS|PLAN|RULES[^/]*)\.md$', u['path']) else 1, -u['bytes'])
    docs = [u['path'] for u in sorted(docs, key=key)]      # сначала README / REPORT / PREREG, затем прочие по убыванию размера
    R['doc_heads'] = [dict(path=p, head=re.sub(r'\n{2,}', '\n', show(b, p))[:700]) for p in docs[:24]]
    R['docs_new_total'] = len(docs)
    # строки вида ключей и адреса почты — только счёт
    sec = collections.Counter()
    for u in uniq:
        if u['bytes'] > 3_000_000 or not re.search(r'\.(md|py|json|jsonl|txt|log|sh|yml|yaml|lua|js|html|cfg|ini|csv)$', u['path']): continue
        t = show(b, u['path'])
        for name, pat in SECRET:
            n = len(re.findall(pat, t))
            if n: sec[name] += n
    R['secret_like'] = dict(sec)
    return R


def render(all_):
    mb = lambda x: f'{x / 1e6:.2f} МБ'.replace('.', ',')
    L = ['# Опись веток, не влитых в main', '', f"main = {git('rev-parse', BASE).strip()[:8]}; веток {len(all_)}.", '']
    for R in all_:
        L += [f"## {R['branch']}", f"- голова {R['head']}; сверх main {R['ahead']} коммитов ({R['first_commit']} … {R['last_commit']}); отстаёт на {R['behind']}; расходится с main с {R.get('merge_base_date')} ({(R.get('merge_base') or '')[:8]});"]
        if 'note' in R: L += [f"- {R['note']}", '']; continue
        L += [f"- файлов изменено {R['changed']}: таких же, как в main, {R['same_as_main']}; удалено веткой {R['deleted_by_branch']}; **отличных от main {R['unique_files']}** ({mb(R['unique_bytes'])}): новых {R['unique_new_files']}, изменённых {R['unique_modified_files']};",
              f"- по расширениям: {R['by_ext']};", f"- строки вида ключей и адреса почты (счёт): {R['secret_like'] or 'нет'};",
              '- каталоги: ' + '; '.join(f"{d['dir']} — {d['files']} ф., {mb(d['bytes'])}" for d in R['dirs'][:25]),
              '- самые большие файлы: ' + '; '.join(f"{u['path']} ({mb(u['bytes'])})" for u in R['biggest'][:8]),
              f"- новые каталоги опытов: {R['experiment_dirs_new'] or 'нет'}; изменённые: {R['experiment_dirs_changed'] or 'нет'};"]
        J = R['journals']
        L += [f"- ERRORS, заголовки, которых нет в main ({len(J['journal/ERRORS.md'])}): " + ' ¦ '.join(J['journal/ERRORS.md'][:30]),
              f"- DECISIONS, заголовки, которых нет в main ({len(J['journal/DECISIONS.md'])}): " + ' ¦ '.join(J['journal/DECISIONS.md'][:30]),
              f"- утверждения реестра, которых нет в main ({len(J['claims'])}): " + ' ¦ '.join(J['claims'][:12]),
              f"- выгрузки чата: {J['chat'] or 'нет'}; стенограммы совета: {J['council'] or 'нет'};", '- коммиты (от последнего):']
        cs = R['commits']; show_ = cs if len(cs) <= 40 else cs[:20] + [dict(h='…', date='', subject=f'… ещё {len(cs) - 40} …')] + cs[-20:]
        L += [f"  - {c['h']} {c['date']} {c['subject']}" for c in show_]
        L += [f"- документов, которых нет в main: {R['docs_new_total']}; начало первых {len(R['doc_heads'])}:"]
        for d in R['doc_heads']:
            L += [f"  - `{d['path']}`:", '    > ' + d['head'].replace('\n', '\n    > ')]
        L.append('')
    return '\n'.join(L) + '\n'


def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    names = sys.argv[2:] or [b for b in git('branch', '-r', '--format=%(refname:short)').split()
                             if '/' in b and not b.endswith('/HEAD') and b != BASE and subprocess.run(['git', '-C', ROOT, 'merge-base', '--is-ancestor', b, BASE]).returncode != 0]
    all_ = [one(b) for b in names]
    json.dump(all_, open(os.path.join(out, 'inventory.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(os.path.join(out, 'inventory.md'), 'w', encoding='utf-8').write(render(all_))
    for R in all_: print(f"{R['branch']}: сверх main {R['ahead']} коммитов, отличных от main файлов {R.get('unique_files')}, байт {R.get('unique_bytes')}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
