#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Послужной список Независимого проверяющего (reviewer/track.jsonl): раунды, находки, вердикты, предсказания, его калибровка.
Слова автора 15.12.2026: «Мне нравится независимый проверяющий. Сделай его постоянно живущей сущностью.»,
«Правило про мутантов запиши. И вообще мне нравится этот подход. Его нужно реализовывать постоянно.»
и (вечер) «Сделать независимого проверяющего постоянно действующим участником каждого эксперимента, а не приглашённым аудитором.»

Строки (только дописываются):
  op=round   — пишет проверяющий: находки с его уверенностью p (что находка верна); этап опыта `stage`;
               на регистрации — число его предсказаний `predictions`, сами они — в <dir>/predictions.json;
               `after_pilot` — предсказания написаны после пилота (сравнивать с моими строками «(после пилота)», KID-ARCH р1, № 18);
               раунды до правила (коммит 8b9007f9) поля `stage` не имеют, и замок их не проверяет;
  op=verdict — пишет автор кода после проверки находки: верно | частично | неверно | не проверено;
  op=outcome — пишет автор кода после итогов: исход предсказания проверяющего (1 — критерий выполнен, 0 — нет);
  раунд с полем kind="математика" — вторая функция (с 02.01.2027): находки — его параллели и леммы; сводка считает их отдельно;
  op=history — раунды до 15.12.2026, собранные из отчётов; уверенности p там нет, вердикт — как записан в отчёте.
Брайер находок: верно = 1, частично = 0,5, неверно = 0; «не проверено» и находки без вердикта не считаются.
Брайер предсказаний — отдельно, только по предсказаниям с исходом. Предсказания без исхода не печатаются:
автор кода их не открывает до итогов (CLAUDE.md, «Работа с собой»).

  python3 tools/reviewer_track.py                     сводка
  python3 tools/reviewer_track.py --brief             одна строка (хук начала сессии)
  python3 tools/reviewer_track.py --open              находки без вердикта
  python3 tools/reviewer_track.py --stage ОПЫТ ЭТАП   замок этапа: закрыт (код 0) или нет (код 1) и чего не хватает
  --accept-unchecked                                  к --stage: закрыть этап и при вердиктах «не проверено» (они печатаются)
  python3 tools/reviewer_track.py --json F            сводка в json (числа отчёта — из json)
  --track F                                           другой файл списка (для проверки на заглушках)
Самопроверка — tools/test_reviewer_track.py; замок «регистрация» вызывает и крюк .githooks/pre-commit при добавлении PREREG."""
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TRACK = os.path.join(ROOT, 'reviewer', 'track.jsonl')
DOCS = os.path.join(ROOT, 'docs')  # записки арбитров docs/*_arbiter_N.json (поле population)
SCORE = {'верно': 1.0, 'частично': 0.5, 'неверно': 0.0}
VERDICTS = ('верно', 'частично', 'неверно', 'не проверено')
MATH = 'математика'  # поле kind: вторая функция проверяющего (слова автора 02.01.2027); его калибровка — отдельно
STAGES = ('замысел', 'пилот', 'регистрация', 'итог', 'отчёт', 'разбор', 'обход')


def load(path=TRACK):
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]


def key(exp, rnd, fid):
    return (str(exp), str(rnd), str(fid))


def build(rows):
    """Раунды и находки; вердикт находки — последняя строка op=verdict с тем же (опыт, раунд, id), у history — свой."""
    rounds = [r for r in rows if r.get('op') in ('round', 'history')]
    ver = {}
    for r in rows:
        if r.get('op') == 'verdict':
            assert r.get('verdict') in VERDICTS, f"вердикт {r.get('verdict')!r} не из {VERDICTS}"
            ver[key(r.get('experiment'), r.get('round'), r.get('id'))] = r
    finds = []
    for r in rounds:
        for f in r.get('findings') or []:
            v = ver.get(key(r.get('experiment'), r.get('round'), f.get('id')))
            verdict = v['verdict'] if v else (f.get('verdict') if r.get('op') == 'history' else None)
            finds.append(dict(op=r['op'], experiment=r.get('experiment'), round=r.get('round'), id=f.get('id'),
                              p=f.get('p'), short=f.get('short', ''), verdict=verdict,
                              harm=(v or {}).get('harm', f.get('harm'))))
    return rounds, finds


def split(rows):
    """(строки проверяющего, строки математика). Раунд математика — kind="математика"; вердикты и исходы идут за раундом."""
    k = lambda r: (str(r.get('experiment')), str(r.get('round')))
    mine = {k(r) for r in rows if r.get('op') in ('round', 'history') and r.get('kind') == MATH}
    return [r for r in rows if k(r) not in mine], [r for r in rows if k(r) in mine]


def read_predictions(r):
    """Предсказания раунда из <dir>/predictions.json: список {id, prediction, criterion, p}. Id без пробелов по краям:
    исход ищется по точному id (обход 1, № 1, мутант T28).
    Возвращает (список, ошибка). Текст предсказаний в ошибку не попадает."""
    d = r.get('dir')
    if not d:
        return [], 'у раунда нет dir'
    path = os.path.join(ROOT, d, 'predictions.json')
    name = os.path.relpath(path, ROOT)
    if not os.path.exists(path):
        return [], f'нет файла {name}'
    try:
        preds = json.load(open(path, encoding='utf-8'))
    except ValueError:
        return [], f'{name}: не json'
    if isinstance(preds, dict):          # список внутри словаря с пояснениями (JUDGE-01, 02.01.2027)
        preds = preds.get('predictions')
    if not isinstance(preds, list) or not preds:
        return [], f'{name}: не список или пусто'
    ids = []
    for i, p in enumerate(preds):
        ok = (isinstance(p, dict) and str(p.get('id', '')).strip() and str(p.get('id')) == str(p.get('id')).strip()
              and str(p.get('prediction', '')).strip()
              and str(p.get('criterion', '')).strip() and isinstance(p.get('p'), (int, float))
              and not isinstance(p.get('p'), bool) and 0 <= p['p'] <= 1)
        if not ok:
            return [], f'{name}: запись {i + 1} не по формату (id без пробелов по краям, prediction, criterion, p от 0 до 1)'
        ids.append(str(p['id']))
    if len(set(ids)) != len(ids):
        return [], f'{name}: повторяются id'
    return preds, None


def _git(args):
    """Только читающие команды git, без необязательных замков (код, вывод)."""
    try:
        r = subprocess.run(['git', '--no-optional-locks', '-C', ROOT] + args, capture_output=True, text=True)
    except OSError as e:
        return 1, str(e)
    return r.returncode, r.stdout


def committed_once(path, exp=None):
    """Файл предсказаний не менялся после регистрации и в рабочей копии не менялся; иначе — строка ошибки.
    Замок против правки предсказаний после итогов: автор коммитит папку проверяющего, не читая её (находка KID-ARCH р1).
    Коммит регистрации — тот, что добавил experiments/*/PREREG-<exp>.md. Если он один, промежуточные коммиты папки раунда
    до него допустимы (обход 15.12.2026: черновик, закоммиченный посреди раунда, иначе навсегда закрывал бы итог).
    Без такого коммита (регистрации в docs/*.md) — прежнее правило: ровно один коммит с файлом."""
    rel = os.path.relpath(path, ROOT)
    code, out = _git(['log', '--format=%H', '--', rel])
    if code:
        return f'{rel}: git log не прошёл'
    commits = [h for h in out.split() if h]
    if len(commits) > 1 and exp is not None:
        code, out = _git(['log', '--diff-filter=AR', '--format=%H', '--', f'experiments/*/PREREG-{exp}.md'])
        reg = [h for h in out.split() if h] if not code else []
        if len(reg) == 1:
            code_a, after = _git(['log', '--format=%H', f'{reg[0]}..HEAD', '--', rel])
            code_c, at_reg = _git(['ls-tree', '--name-only', reg[0], '--', rel])
            if code_a:
                return f'{rel}: git log после регистрации не прошёл'
            if after.split():
                return f'{rel}: менялся после коммита регистрации {reg[0][:8]} ({len(after.split())} коммитов)'
            if code_c or not at_reg.strip():
                return f'{rel}: в коммите регистрации {reg[0][:8]} файла нет'
            commits = [reg[0]]
    if len(commits) != 1:
        return f'{rel}: коммитов с этим файлом {len(commits)}, нужен ровно 1 (добавлен при регистрации и не менялся)'
    code, out = _git(['status', '--porcelain', '--', rel])
    if code or out.strip():
        return f'{rel}: в рабочей копии отличается от закоммиченного'
    return None


def outcomes(rows):
    out = {}
    for r in rows:
        if r.get('op') == 'outcome':
            assert r.get('outcome') in (0, 1) and not isinstance(r.get('outcome'), bool), \
                f"исход {r.get('outcome')!r}: нужен 0 или 1"
            out[key(r.get('experiment'), r.get('round'), r.get('id'))] = r['outcome']
    return out


def predictions(rows):
    """Все предсказания раундов op=round с полем predictions > 0; исход — последняя строка op=outcome."""
    oc = outcomes(rows)
    res, errors = [], []
    for r in rows:
        if r.get('op') != 'round' or not r.get('predictions'):
            continue
        preds, err = read_predictions(r)
        if err:
            errors.append(f"{r.get('experiment')} раунд {r.get('round')}: {err}")
            continue
        if len(preds) != int(r['predictions']):
            errors.append(f"{r.get('experiment')} раунд {r.get('round')}: в строке раунда {r['predictions']}, в файле {len(preds)}")
        for p in preds:
            res.append(dict(experiment=r.get('experiment'), round=r.get('round'), id=str(p['id']), p=float(p['p']),
                            outcome=oc.get(key(r.get('experiment'), r.get('round'), p['id']))))
    return res, errors


def arbiter_gap(rows, docs=None):
    """Раунды проверяющего после последнего захода арбитра (каденция — каждые 3 раунда; ERRORS № 459: пропуск на 7 раундов).
    Совокупности заходов — поле population в docs/*_arbiter_N.json; раунд покрыт, если его (опыт, раунд) есть хоть в одной.
    Считаются живые раунды (op=round) после последнего покрытого по порядку списка. (номер последнего захода, раундов после)."""
    import glob
    import re
    covered, last = set(), None
    for path in glob.glob(os.path.join(docs or DOCS, '*_arbiter_*.json')):
        n = int(re.search(r'_arbiter_(\d+)\.json$', path).group(1))
        pop = json.load(open(path, encoding='utf-8')).get('population') or []
        covered |= {(str(e), str(r)) for e, r, *_ in pop}
        last = n if last is None or n > last else last
    live = [r for r in rows if r.get('op') == 'round']
    pos = max((i for i, r in enumerate(live) if (str(r.get('experiment')), str(r.get('round'))) in covered), default=-1)
    return last, len(live) - 1 - pos


def summary(rows):
    rounds, finds = build(rows)
    judged = [f for f in finds if f['verdict'] in SCORE]
    scored = [f for f in judged if isinstance(f['p'], (int, float))]
    out = {
        'раундов': len(rounds),
        'из них живых (с 15.12.2026)': sum(1 for r in rounds if r['op'] == 'round'),
        'мутантов': sum(int(r.get('mutants') or 0) for r in rounds),
        'живых мутантов на самопроверке автора': sum(int(r.get('alive_on_author') or 0) for r in rounds),
        'находок': len(finds),
        'вердикты': {v: sum(1 for f in finds if f['verdict'] == v) for v in VERDICTS},
        'без вердикта': sum(1 for f in finds if f['verdict'] is None),
        'доля верных среди проверенных': round(sum(SCORE[f['verdict']] == 1.0 for f in judged) / len(judged), 4) if judged else None,
    }
    if scored:
        out['Брайер уверенности'] = round(sum((f['p'] - SCORE[f['verdict']]) ** 2 for f in scored) / len(scored), 4)
        out['находок с уверенностью и вердиктом'] = len(scored)
        out['средняя уверенность'] = round(sum(f['p'] for f in scored) / len(scored), 4)
        out['средний исход'] = round(sum(SCORE[f['verdict']] for f in scored) / len(scored), 4)
    keys = [(str(r.get('experiment')), str(r.get('round'))) for r in rounds]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:   # вердикт и исход ищутся по (опыт, раунд, id): у повторов они смешиваются (находка KID-ARCH р1)
        out['повторы ключа (опыт, раунд)'] = [f'{e} раунд {n}' for e, n in dup]
    out['последний арбитр'], out['раундов после последнего арбитра'] = arbiter_gap(rows)
    preds, errors = predictions(rows)
    if preds or errors:
        done = [p for p in preds if p['outcome'] is not None]
        out['предсказаний'] = len(preds)
        out['предсказаний с исходом'] = len(done)
        if done:
            out['Брайер предсказаний'] = round(sum((p['p'] - p['outcome']) ** 2 for p in done) / len(done), 4)
            out['средняя уверенность предсказаний'] = round(sum(p['p'] for p in done) / len(done), 4)
            out['доля сбывшихся'] = round(sum(p['outcome'] for p in done) / len(done), 4)
        if errors:
            out['ошибки файлов предсказаний'] = errors
    return out, finds


def stage_check(rows, exp, stage, accept_unchecked=False):
    """Замок этапа (CLAUDE.md, «Работа с собой»): есть раунд этапа и вердикты по всем его находкам;
    на регистрации — его предсказания по формату; на отчёте — исход у каждого предсказания опыта.
    Возвращает (закрыт ли, строки отчёта). Текст предсказаний не печатается."""
    assert stage in STAGES, f'этап {stage!r} не из {STAGES}'
    rounds, finds = build(rows)
    mine = [r for r in rounds if r.get('op') == 'round' and str(r.get('experiment')) == str(exp) and r.get('stage') == stage]
    if not mine:
        old = [r for r in rounds if r.get('op') == 'round' and str(r.get('experiment')) == str(exp) and 'stage' not in r]
        note = ([f'  раунды до правила (коммит 8b9007f9, без поля stage): {len(old)} — замок к ним не применяется, этап — по полю kind; '
                 'поле задним числом не дописывается (KID-ARCH р1, № 22)'] if old else [])
        return False, [f'{exp}, этап «{stage}»: нет раунда проверяющего (op=round, stage="{stage}")'] + note + ['  НЕ закрыт']
    lines, ok = [f"{exp}, этап «{stage}»: раунды {', '.join(str(r.get('round')) for r in mine)}"], True
    keys = {(str(r.get('experiment')), str(r.get('round'))) for r in mine}
    # ключ вердикта и исхода — (опыт, раунд, id): номер раунда должен быть один на опыт по всем этапам (находка KID-ARCH р1)
    same = [r for r in rounds if (str(r.get('experiment')), str(r.get('round'))) in keys]
    if len(same) != len(mine):
        lines.append(f"  номер раунда повторяется в опыте {exp}: вердикты и исходы другого раунда легли бы на этот")
        ok = False
    own = [f for f in finds if (str(f['experiment']), str(f['round'])) in keys]
    nover = [f for f in own if f['verdict'] is None]
    lines.append(f'  находок {len(own)}, без вердикта {len(nover)}')
    lines.extend(f"    раунд {f['round']} № {f['id']}: {f['short']}" for f in nover)
    ok &= not nover
    unchecked = [f for f in own if f['verdict'] == 'не проверено']
    if unchecked:
        lines.append(f"  «не проверено»: {len(unchecked)}" + (' (приняты флагом --accept-unchecked)' if accept_unchecked else ' — этап не закрыт без --accept-unchecked'))
        lines.extend(f"    раунд {f['round']} № {f['id']}: {f['short']}" for f in unchecked)
        ok &= accept_unchecked
    if stage == 'регистрация':
        n = 0
        for r in mine:
            if not r.get('predictions'):
                continue
            preds, err = read_predictions(r)
            if err:
                lines.append(f"  раунд {r.get('round')}: {err}")
                ok = False
            elif len(preds) != int(r['predictions']):
                lines.append(f"  раунд {r.get('round')}: в строке раунда {r['predictions']}, в файле {len(preds)}")
                ok = False
            n += len(preds)
        lines.append(f'  предсказаний проверяющего: {n} (текст не открывается до итогов)')
        if not n:
            lines.append('  нет предсказаний: на регистрации он пишет predictions.json и их число в строке раунда')
            ok = False
    if stage == 'отчёт':
        preds, errors = predictions(rows)
        mine_p = [p for p in preds if str(p['experiment']) == str(exp)]
        miss = [p for p in mine_p if p['outcome'] is None]
        lines.append(f'  предсказаний опыта {len(mine_p)}, без исхода {len(miss)}')
        lines.extend(f"    раунд {p['round']} {p['id']}: нет строки op=outcome" for p in miss)
        errs = [e for e in errors if e.startswith(f'{exp} раунд ')]
        lines.extend(f'  {e}' for e in errs)
        ok &= not miss and not errs
    if stage in ('итог', 'отчёт'):
        for r in rows:
            if r.get('op') == 'round' and str(r.get('experiment')) == str(exp) and r.get('predictions') and r.get('dir'):
                err = committed_once(os.path.join(ROOT, r['dir'], 'predictions.json'), exp)
                if err:
                    lines.append(f"  раунд {r.get('round')}: {err}")
                    ok = False
    lines.append('  закрыт' if ok else '  НЕ закрыт')
    return ok, lines


def main(argv):
    path = TRACK
    if '--track' in argv:
        i = argv.index('--track')
        path = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    rows = load(path)
    acc = '--accept-unchecked' in argv
    argv = [a for a in argv if a != '--accept-unchecked']
    if '--stage' in argv:
        i = argv.index('--stage')
        ok, lines = stage_check(rows, argv[i + 1], argv[i + 2], acc)
        print('\n'.join(lines))
        sys.exit(0 if ok else 1)
    rows, math = split(rows)
    s, finds = summary(rows)
    sm, fm = summary(math) if math else (None, [])
    if '--brief' in argv:
        if not rows:
            print('  проверяющий: послужной список пуст (reviewer/track.jsonl)')
            return
        b = f", Брайер {s['Брайер уверенности']} на {s['находок с уверенностью и вердиктом']}" if 'Брайер уверенности' in s else ''
        if 'предсказаний' in s:
            b += f", предсказаний {s['предсказаний']} (с исходом {s['предсказаний с исходом']}"
            b += f", Брайер {s['Брайер предсказаний']})" if 'Брайер предсказаний' in s else ')'
        print(f"  проверяющий: раундов {s['раундов']}, находок {s['находок']}, верно {s['вердикты']['верно']}, "
              f"неверно {s['вердикты']['неверно']}, без вердикта {s['без вердикта']}{b} (reviewer/track.jsonl)")
        g = s['раундов после последнего арбитра']
        print(f"  арбитр: последний заход {s['последний арбитр']}, раундов после него {g} (каденция — 3)"
              + (" — АРБИТР ПРОСРОЧЕН (ERRORS № 459)" if g >= 3 else ""))
        if sm:
            v = sm['вердикты']
            print(f"  математик: раундов {sm['раундов']}, параллелей и находок {sm['находок']}, верно {v['верно']}, частично {v['частично']}, "
                  f"неверно {v['неверно']}, без вердикта {sm['без вердикта']}" + (f", Брайер {sm['Брайер уверенности']}" if 'Брайер уверенности' in sm else ''))
        return
    if '--open' in argv:
        for f in finds + fm:
            if f['verdict'] is None:
                print(f"{f['experiment']} раунд {f['round']} № {f['id']}: {f['short']} (p {f['p']})")
        return
    if sm:
        s['математик'] = {k: v for k, v in sm.items() if 'арбитр' not in k and 'мутант' not in k}
    if '--json' in argv:
        json.dump(s, open(argv[argv.index('--json') + 1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(sys.argv[1:])
