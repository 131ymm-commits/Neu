# Перенесено автором кода (Claude) из reviewer/rounds/2026-12-15_TOUR_1/test_track_traps.py без правок кода (обход 1 проверяющего, находка 1;
# sha256 исходника 91db517c3805f49d…). Запуск из корня: python3 tools/test_reviewer_track_traps.py .
# -*- coding: utf-8 -*-
"""Мои входы-ловушки замку tools/reviewer_track.py (обход 15.12.2026). Дополняют tools/test_reviewer_track.py автора.
python3 test_track_traps.py СТЕНД   (СТЕНД/tools/reviewer_track.py — проверяемый код, СТЕНД/reviewer/track.jsonl — настоящий список)
Код 0 — все прошли. Ожидания — из текста CLAUDE.md и строки документации модуля, а не из кода.
Числа сводки настоящего списка считаются здесь независимо (свой разбор строк), а не функцией модуля."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile

STAND = os.path.abspath(sys.argv[1])
TOOL = os.path.join(STAND, 'tools', 'reviewer_track.py')
spec = importlib.util.spec_from_file_location('rt_traps', TOOL)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
res = []


def chk(name, fn):
    try:
        ok = bool(fn())
    except Exception as e:  # падение — провал проверки
        ok = False
        name += f' [исключение {type(e).__name__}: {e}]'
    res.append((name, ok))
    print(('ok   ' if ok else 'FAIL ') + name)


def raises(fn):
    try:
        fn()
    except Exception:
        return True
    return False


def gitrepo(d):
    for a in (['init', '-q'], ['config', 'user.email', 'x@x'], ['config', 'user.name', 'x'], ['config', 'core.hooksPath', '/dev/null']):
        subprocess.run(['git', '-C', d] + a, check=True)


def commit(d, msg):
    subprocess.run(['git', '-C', d, 'add', '-A'], check=True)
    subprocess.run(['git', '-C', d, 'commit', '-qm', msg], check=True)


P3 = [dict(id='П1', prediction='a', criterion='c', p=0.8), dict(id='П2', prediction='b', criterion='c', p=0.3),
      dict(id='П3', prediction='d', criterion='c', p=0.5)]


def life(exp, d, preds_n=3):
    """Опыт настоящей формы: замысел р1, пилот р2, регистрация р3 (предсказания), итог р4, отчёт р5; все вердикты."""
    rows = []
    for rnd, st in ((1, 'замысел'), (2, 'пилот'), (3, 'регистрация'), (4, 'итог'), (5, 'отчёт')):
        r = dict(op='round', experiment=exp, round=rnd, stage=st, dir=d if st == 'регистрация' else d + f'_{rnd}',
                 findings=[dict(id='1', p=0.7, short=f'{st}-1'), dict(id='2', p=0.6, short=f'{st}-2')])
        if st == 'регистрация':
            r['predictions'] = preds_n
        rows.append(r)
        rows += [dict(op='verdict', experiment=exp, round=rnd, id=i, verdict='верно') for i in ('1', '2')]
    return rows


def main():
    with tempfile.TemporaryDirectory() as G:
        gitrepo(G)
        os.makedirs(os.path.join(G, 'reviewer', 'rounds', 'R3'))
        os.makedirs(os.path.join(G, 'reviewer', 'rounds', 'Rbad'))
        os.makedirs(os.path.join(G, 'reviewer', 'rounds', 'R3b'))
        json.dump(P3, open(os.path.join(G, 'reviewer', 'rounds', 'R3', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump(P3, open(os.path.join(G, 'reviewer', 'rounds', 'R3b', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        open(os.path.join(G, 'reviewer', 'rounds', 'Rbad', 'predictions.json'), 'w', encoding='utf-8').write('{не json')
        commit(G, 'регистрация')
        m.ROOT = G
        d = os.path.join('reviewer', 'rounds', 'R3')
        L = life('E-7', d)
        out3 = [dict(op='outcome', experiment='E-7', round=3, id=i, outcome=o) for i, o in (('П1', 1), ('П2', 0), ('П3', 1))]

        # А. Опыт настоящей формы: регистрация — раунд 3, не 1 (мутант «исход в раунде 1»)
        chk('А1 отчёт: исходы раунда 3 найдены — закрыт', lambda: m.stage_check(L + out3, 'E-7', 'отчёт')[0])
        chk('А2 Брайер предсказаний раунда 3', lambda: m.summary(L + out3)[0].get('Брайер предсказаний') == round(((0.8 - 1) ** 2 + 0.3 ** 2 + 0.5 ** 2) / 3, 4))
        chk('А3 итог: файл в одном коммите (настоящий git) — закрыт', lambda: m.stage_check(L, 'E-7', 'итог')[0])
        for st in ('замысел', 'пилот', 'регистрация', 'итог'):
            chk(f'А4 этап {st} настоящей формы — закрыт', lambda st=st: m.stage_check(L, 'E-7', st)[0])
        # Б. Правка предсказаний после регистрации — на итоге (CLAUDE.md: «На итоге и отчёте замок требует ... ровно в одном коммите»)
        db = os.path.join('reviewer', 'rounds', 'R3b')
        Lb3 = life('E-5', db)
        outb = [dict(op='outcome', experiment='E-5', round=3, id=i, outcome=1) for i in ('П1', 'П2', 'П3')]
        chk('Б0 итог: чистый файл в одном коммите — закрыт', lambda: m.stage_check(Lb3, 'E-5', 'итог')[0])
        json.dump(P3[:2] + [dict(P3[2], p=0.99)], open(os.path.join(G, db, 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        chk('Б1 итог: файл изменён в рабочей копии — не закрыт', lambda: not m.stage_check(Lb3, 'E-5', 'итог')[0])
        commit(G, 'правка после регистрации')
        chk('Б2 итог: файл во втором коммите — не закрыт', lambda: not m.stage_check(Lb3, 'E-5', 'итог')[0])
        chk('Б3 отчёт: файл во втором коммите — не закрыт', lambda: not m.stage_check(Lb3 + outb, 'E-5', 'отчёт')[0])
        chk('Б4 после правки чужого файла E-7 по-прежнему закрыт', lambda: m.stage_check(L + out3, 'E-7', 'отчёт')[0])
        # В. Вердикты
        base = [dict(op='round', experiment='V', round=2, stage='пилот', findings=[dict(id='1', p=0.9, short='v1')])]
        chk('В1 вердикт вне списка («верн») — ошибка, а не «закрыт»',
            lambda: raises(lambda: m.stage_check(base + [dict(op='verdict', experiment='V', round=2, id='1', verdict='верн')], 'V', 'пилот')))
        self_v = [dict(op='round', experiment='V', round=2, stage='пилот', findings=[dict(id='1', p=0.9, short='v1', verdict='верно')])]
        chk('В2 вердикт в строке раунда проверяющего не закрывает этап', lambda: not m.stage_check(self_v, 'V', 'пилот')[0])
        two = base + [dict(op='verdict', experiment='V', round=2, id='1', verdict='не проверено'),
                      dict(op='verdict', experiment='V', round=2, id='1', verdict='верно')]
        chk('В3 последний вердикт побеждает («не проверено» → «верно») — закрыт без флага', lambda: m.stage_check(two, 'V', 'пилот')[0])
        mixed = base + [dict(op='verdict', experiment='V', round='2', id=1, verdict='верно')]
        chk('В4 id и раунд разных типов (1 и "1") — одна находка, закрыт', lambda: m.stage_check(mixed, 'V', 'пилот')[0])
        # Г. Имена опытов с общим началом; находки других раундов; чужой опыт на отчёте
        pref = [dict(op='round', experiment='SOCIAL-3', round=1, stage='регистрация', predictions=3, dir=d, findings=[])]
        chk('Г1 замок SOCIAL не видит раунд SOCIAL-3', lambda: not m.stage_check(pref, 'SOCIAL', 'регистрация')[0])
        other = [dict(op='round', experiment='X', round=1, stage='замысел', findings=[dict(id='1', p=0.5, short='x')]),
                 dict(op='round', experiment='X', round=2, stage='пилот', findings=[dict(id='1', p=0.5, short='y')]),
                 dict(op='verdict', experiment='X', round=2, id='1', verdict='верно')]
        chk('Г2 пилот закрыт, хотя у замысла есть находка без вердикта', lambda: m.stage_check(other, 'X', 'пилот')[0])
        foreign = L + out3 + [dict(op='round', experiment='E-8', round=3, stage='регистрация', predictions=3, dir=d, findings=[])]
        chk('Г3 отчёт E-7 закрыт, хотя у E-8 нет исходов', lambda: m.stage_check(foreign, 'E-7', 'отчёт')[0])
        tour = [dict(op='round', experiment='X', round=9, stage='обход', findings=[])]
        chk('Г4 раунд «обход» не закрывает регистрацию', lambda: not m.stage_check(tour, 'X', 'регистрация')[0])
        chk('Г5 этап «обход» допустим', lambda: m.stage_check(tour, 'X', 'обход')[0])
        chk('Г4б раунд «обход» не закрывает пилот', lambda: not m.stage_check(tour, 'X', 'пилот')[0])
        e10 = L + out3 + [dict(op='round', experiment='E-70', round=1, stage='регистрация', predictions=1, dir='reviewer/rounds/нет', findings=[])]
        chk('Г6 отчёт E-7 не видит ошибок файла E-70', lambda: m.stage_check(e10, 'E-7', 'отчёт')[0])
        # Д. Регистрация: два раунда, число в строке
        rb = 'reviewer/rounds/Rbad'
        reg2 = [dict(op='round', experiment='R', round=3, stage='регистрация', predictions=3, dir=d, findings=[]),
                dict(op='round', experiment='R', round=4, stage='регистрация', predictions=2, dir=rb, findings=[])]
        chk('Д1 второй раунд регистрации с плохим файлом — не закрыт', lambda: not m.stage_check(reg2, 'R', 'регистрация')[0])
        reg0 = [dict(op='round', experiment='R', round=3, stage='регистрация', predictions=3, dir=d, findings=[]),
                dict(op='round', experiment='R', round=4, stage='регистрация', predictions=0, dir='reviewer/rounds/нет', findings=[])]
        chk('Д2 раунд регистрации с predictions 0 рядом с полным — закрыт', lambda: m.stage_check(reg0, 'R', 'регистрация')[0])
        more = [dict(op='round', experiment='R', round=3, stage='регистрация', predictions=5, dir=d, findings=[])]
        chk('Д3 в строке 5, в файле 3 — не закрыт', lambda: not m.stage_check(more, 'R', 'регистрация')[0])
        chk('Д4 сводка называет расхождение 5 и 3', lambda: any('в строке раунда 5, в файле 3' in e for e in m.summary(more)[0].get('ошибки файлов предсказаний', [])))
        Lm = life('E-9', d, preds_n=5)
        out9 = [dict(op='outcome', experiment='E-9', round=3, id=i, outcome=1) for i in ('П1', 'П2', 'П3')]
        chk('Д5 отчёт: в строке 5, в файле 3 — не закрыт', lambda: not m.stage_check(Lm + out9, 'E-9', 'отчёт')[0])
        Lb = life('E-6', rb, preds_n=2)
        chk('Д6 отчёт: файл предсказаний не json — не закрыт', lambda: not m.stage_check(Lb, 'E-6', 'отчёт')[0])
        # Е. Формат файла предсказаний
        os.makedirs(os.path.join(G, 'f'), exist_ok=True)

        def fmt(items):
            json.dump(items, open(os.path.join(G, 'f', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            return m.read_predictions(dict(dir='f'))[1]
        chk('Е1 нет текста предсказания — ошибка', lambda: fmt([dict(id='a', prediction=' ', criterion='c', p=0.5)]))
        chk('Е2 нет id — ошибка', lambda: fmt([dict(prediction='x', criterion='c', p=0.5)]))
        chk('Е3 p = 0 допустим', lambda: fmt([dict(id='a', prediction='x', criterion='c', p=0)]) is None)
        chk('Е4 p = 1 допустим', lambda: fmt([dict(id='a', prediction='x', criterion='c', p=1)]) is None)
        chk('Е5 p = −0,1 — ошибка', lambda: fmt([dict(id='a', prediction='x', criterion='c', p=-0.1)]))
        chk('Е6 id 1 и "1" — повтор', lambda: fmt([dict(id=1, prediction='x', criterion='c', p=0.5), dict(id='1', prediction='y', criterion='c', p=0.5)]))
        chk('Е7 не json — ошибка, а не падение', lambda: m.read_predictions(dict(dir=rb))[1])
        # Ж. Сбой git
        real = m._git
        m._git = lambda a: (128, 'a' * 40 + '\n') if a[0] == 'log' else (0, '')
        chk('Ж1 git log с кодом 128 — ошибка', lambda: m.committed_once(os.path.join(G, d, 'predictions.json')))
        m._git = lambda a: (0, 'a' * 40 + '\n') if a[0] == 'log' else (128, '')
        chk('Ж2 git status с кодом 128 — ошибка', lambda: m.committed_once(os.path.join(G, d, 'predictions.json')))
        m._git = real
        with tempfile.TemporaryDirectory() as C:  # настоящий git с испорченным индексом: log работает, status — нет
            gitrepo(C); os.makedirs(os.path.join(C, 'r'))
            json.dump(P3, open(os.path.join(C, 'r', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            commit(C, 'c')
            open(os.path.join(C, '.git', 'index'), 'wb').write(b'DIRC' + b'\x00' * 7 + b'\x02garbage')
            root0 = m.ROOT; m.ROOT = C
            chk('Ж3 настоящий git, испорченный индекс — ошибка', lambda: m.committed_once(os.path.join(C, 'r', 'predictions.json')))
            m.ROOT = root0
        # З. Средняя уверенность предсказаний — по предсказаниям с исходом
        part = L + out3[:1]
        chk('З1 средняя уверенность по одному исходу = 0,8', lambda: m.summary(part)[0].get('средняя уверенность предсказаний') == 0.8)
        # И. Пустая строка в списке
        with tempfile.TemporaryDirectory() as T:
            p = os.path.join(T, 't.jsonl')
            open(p, 'w', encoding='utf-8').write(json.dumps(base[0], ensure_ascii=False) + '\n\n' + json.dumps(base[0], ensure_ascii=False) + '\n')
            chk('И1 пустая строка в списке не роняет чтение', lambda: len(m.load(p)) == 2)
    # К. Настоящий список: числа сводки против моего независимого счёта
    rows = [json.loads(l) for l in open(os.path.join(STAND, 'reviewer', 'track.jsonl'), encoding='utf-8') if l.strip()]
    rnd = [r for r in rows if r['op'] in ('round', 'history')]
    ver = {}
    for r in rows:
        if r['op'] == 'verdict':
            ver[(str(r['experiment']), str(r['round']), str(r['id']))] = r['verdict']
    F = []
    for r in rnd:
        for f in r.get('findings') or []:
            v = ver.get((str(r['experiment']), str(r['round']), str(f['id'])))
            if v is None and r['op'] == 'history':
                v = f.get('verdict')
            F.append((f.get('p'), v))
    sc = {'верно': 1.0, 'частично': 0.5, 'неверно': 0.0}
    jud = [x for x in F if x[1] in sc]
    pw = [x for x in jud if isinstance(x[0], (int, float))]
    mine = {'раундов': len(rnd), 'из них живых (с 15.12.2026)': sum(r['op'] == 'round' for r in rnd),
            'мутантов': sum(int(r.get('mutants') or 0) for r in rnd), 'живых мутантов на самопроверке автора': sum(int(r.get('alive_on_author') or 0) for r in rnd),
            'находок': len(F), 'без вердикта': sum(x[1] is None for x in F),
            'доля верных среди проверенных': round(sum(x[1] == 'верно' for x in jud) / len(jud), 4),
            'Брайер уверенности': round(sum((x[0] - sc[x[1]]) ** 2 for x in pw) / len(pw), 4),
            'средняя уверенность': round(sum(x[0] for x in pw) / len(pw), 4), 'средний исход': round(sum(sc[x[1]] for x in pw) / len(pw), 4)}
    s = m.summary(rows)[0]
    for k, v in mine.items():
        chk(f'К {k} = {v}', lambda k=k, v=v: s.get(k) == v)
    for v in ('верно', 'частично', 'неверно', 'не проверено'):
        n = sum(x[1] == v for x in F)
        chk(f'К вердикт {v} = {n}', lambda v=v, n=n: s['вердикты'][v] == n)
    n_ok = sum(c for _, c in res)
    print(f'{n_ok} из {len(res)}')
    return 0 if n_ok == len(res) else 1


if __name__ == '__main__':
    sys.exit(main())
