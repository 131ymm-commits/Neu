#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Самопроверка tools/reviewer_track.py: замок этапа, предсказания, Брайер, сводка.

Слова автора 15.12.2026 (вечер): «Сделать независимого проверяющего постоянно действующим участником каждого эксперимента,
а не приглашённым аудитором.» Замок — оценщик «закрыт / не закрыт», поэтому у него свои входы-ловушки.
Случаи 1–26 — мои, из проверки коммита 8b9007f9 (тогда они не были закоммичены: KID-ARCH р1, № 20).
Случаи 27–41 — проверяющего, из `reviewer/rounds/2026-12-15_KID-ARCH_1/patch/test_patch.py` (там 15); перенесены сюда
без его заглушек на диске; три сравнения «байт в байт с исходным инструментом» заменены проверками настоящего списка.
Случаи 28а и 42 — мои: флаг из командной строки; раунды до правила без поля stage.
Мутанты замка (7, по одной правке): все убиты этой самопроверкой 15.12.2026 — ERRORS № 428. Но из 63 мутантов проверяющего
(обход 1, reviewer/rounds/2026-12-15_TOUR_1/) эта самопроверка оставила живыми 37, из них 34 меняют поведение (ERRORS № 435).
Поэтому рядом — его ловушки tools/test_reviewer_track_traps.py (55): регистрация в р3, этап «итог» на настоящем git,
вердикт в строке раунда, числа сводки. Гонять обе. Случай 43 — мой: id с пробелом по краю (его мутант T28).

Запуск: python3 tools/test_reviewer_track.py && python3 tools/test_reviewer_track_traps.py .
(код 0 — всё прошло; проверки настоящего git пропускаются в мелком клоне)."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
TOOL = os.path.join(HERE, 'reviewer_track.py')
spec = importlib.util.spec_from_file_location('reviewer_track_under_test', TOOL)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

res, skipped = [], []


def chk(name, cond):
    res.append((name, bool(cond)))
    print(('ok   ' if cond else 'FAIL ') + name)


def run(track, *a):
    p = subprocess.run([sys.executable, TOOL, '--track', track, *a], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def write(track, rows):
    with open(track, 'w', encoding='utf-8') as f:
        f.write(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))


def fake_git(log, status):
    return lambda args: (0, log) if args[0] == 'log' else (0, status)


def main():
    with tempfile.TemporaryDirectory() as S:
        T = os.path.join(S, 'track.jsonl')
        os.makedirs(os.path.join(S, 'r1')); os.makedirs(os.path.join(S, 'r9'))
        preds = [dict(id='П1', prediction='СЕКРЕТ-XYZ один', criterion='КРИТЕРИЙ-XYZ', p=0.8),
                 dict(id='П2', prediction='СЕКРЕТ-XYZ два', criterion='КРИТЕРИЙ-XYZ', p=0.3),
                 dict(id='П3', prediction='СЕКРЕТ-XYZ три', criterion='КРИТЕРИЙ-XYZ', p=0.5)]
        json.dump(preds, open(os.path.join(S, 'r1', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        base = [dict(op='history', experiment='OLD', round=1, kind='до регистрации', findings=[dict(id=1, short='a', verdict='верно')]),
                dict(op='round', experiment='T-1', round=1, stage='регистрация', mutants=5, alive_on_author=2, predictions=3,
                     dir=os.path.join(S, 'r1'), findings=[dict(id=1, p=0.9, short='f1'), dict(id=2, p=0.6, short='f2')])]
        outs = []
        # 1. нет раунда этапа
        write(T, base); rc, o = run(T, '--stage', 'T-1', 'замысел'); outs.append(o)
        chk('1 нет раунда этапа — код 1', rc == 1 and 'нет раунда' in o)
        # 2. находка без вердикта
        write(T, base + [dict(op='verdict', experiment='T-1', round=1, id=1, verdict='верно')])
        rc, o = run(T, '--stage', 'T-1', 'регистрация'); outs.append(o)
        chk('2 находка без вердикта — код 1 и её номер', rc == 1 and 'без вердикта 1' in o and '№ 2' in o)
        # 3. все вердикты — закрыт
        rows = base + [dict(op='verdict', experiment='T-1', round=1, id=1, verdict='верно'),
                       dict(op='verdict', experiment='T-1', round=1, id=2, verdict='неверно')]
        write(T, rows); rc, o = run(T, '--stage', 'T-1', 'регистрация'); outs.append(o)
        chk('3 регистрация закрыта — код 0, предсказаний 3', rc == 0 and 'предсказаний проверяющего: 3' in o)
        # 4. регистрация без предсказаний — не закрыта
        nb = [dict(r) for r in rows]; nb[1].pop('predictions')
        write(T, nb); rc, o = run(T, '--stage', 'T-1', 'регистрация'); outs.append(o)
        chk('4 регистрация без предсказаний — код 1', rc == 1 and 'нет предсказаний' in o)
        # 5. отчёт: исходы 2 из 3 — не закрыт
        rep = rows + [dict(op='round', experiment='T-1', round=2, stage='отчёт', findings=[]),
                      dict(op='outcome', experiment='T-1', round=1, id='П1', outcome=1),
                      dict(op='outcome', experiment='T-1', round=1, id='П2', outcome=1)]
        write(T, rep); rc, o = run(T, '--stage', 'T-1', 'отчёт'); outs.append(o)
        chk('5 отчёт без исхода — код 1, назван П3', rc == 1 and 'П3' in o and 'без исхода 1' in o)
        # 6. все исходы — закрыт (файл предсказаний «в одном коммите»: git подменён, папка заглушки вне репозитория)
        rep2 = rep + [dict(op='outcome', experiment='T-1', round=1, id='П3', outcome=0)]
        real = m._git
        m._git = fake_git('a' * 40 + '\n', '')
        ok, lines = m.stage_check(rep2, 'T-1', 'отчёт'); outs.append('\n'.join(lines))
        m._git = real
        chk('6 отчёт со всеми исходами и чистым файлом предсказаний — закрыт', ok)
        write(T, rep2)
        rc, o = run(T); outs.append(o); s = json.loads(o)
        exp_b = round(((0.8 - 1) ** 2 + (0.3 - 1) ** 2 + (0.5 - 0) ** 2) / 3, 4)
        chk(f'7 Брайер предсказаний {exp_b}', s.get('Брайер предсказаний') == exp_b and s['предсказаний'] == 3 and s['предсказаний с исходом'] == 3)
        chk('8 Брайер находок — только находки с p и вердиктом', s.get('Брайер уверенности') == round(((0.9 - 1) ** 2 + (0.6 - 0) ** 2) / 2, 4))
        rc, o = run(T, '--brief'); outs.append(o)
        chk('9 --brief называет предсказания', 'предсказаний 3 (с исходом 3, Брайер' in o)
        # 10. повтор исхода: побеждает последняя строка
        write(T, rep2 + [dict(op='outcome', experiment='T-1', round=1, id='П3', outcome=1)]); rc, o = run(T); outs.append(o); s = json.loads(o)
        chk('10 последний исход побеждает', s['доля сбывшихся'] == 1.0)
        # 11–20. плохие форматы файла предсказаний
        for name, bad, needle in [('p > 1', [dict(id='a', prediction='СЕКРЕТ-XYZ', criterion='КРИТЕРИЙ-XYZ', p=1.2)], 'не по формату'),
                                  ('p — bool', [dict(id='a', prediction='СЕКРЕТ-XYZ', criterion='КРИТЕРИЙ-XYZ', p=True)], 'не по формату'),
                                  ('нет критерия', [dict(id='a', prediction='СЕКРЕТ-XYZ', criterion=' ', p=0.5)], 'не по формату'),
                                  ('повтор id', [dict(id='a', prediction='СЕКРЕТ-XYZ', criterion='КРИТЕРИЙ-XYZ', p=0.5)] * 2, 'повторяются id'),
                                  ('пусто', [], 'пусто'),
                                  ('id с пробелом по краю (43)', [dict(id='a ', prediction='СЕКРЕТ-XYZ', criterion='КРИТЕРИЙ-XYZ', p=0.5)], 'не по формату')]:
            json.dump(bad, open(os.path.join(S, 'r9', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            write(T, [dict(op='round', experiment='T-9', round=1, stage='регистрация', predictions=1, dir=os.path.join(S, 'r9'), findings=[])])
            rc, o = run(T, '--stage', 'T-9', 'регистрация'); outs.append(o)
            chk(f'формат «{name}» — замок не закрыт', rc == 1 and needle in o)
            rc, o = run(T); outs.append(o)
            chk(f'формат «{name}» — сводка не падает и называет ошибку', rc == 0 and 'ошибки файлов предсказаний' in o)
        # 21. число в строке раунда не совпало с файлом
        json.dump(preds, open(os.path.join(S, 'r9', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        write(T, [dict(op='round', experiment='T-9', round=1, stage='регистрация', predictions=2, dir=os.path.join(S, 'r9'), findings=[])])
        rc, o = run(T, '--stage', 'T-9', 'регистрация'); outs.append(o)
        chk('21 расхождение числа предсказаний — код 1', rc == 1 and 'в строке раунда 2, в файле 3' in o)
        # 21б, 21в. список внутри словаря с пояснениями читается; словарь без списка — ошибка (JUDGE-01, 02.01.2027)
        for name, body, n, err in (('21б словарь со списком', dict(note='СЕКРЕТ-XYZ', predictions=preds), 3, False), ('21в словарь без списка', dict(note='СЕКРЕТ-XYZ'), 0, True)):
            json.dump(body, open(os.path.join(S, 'r9', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
            write(T, [dict(op='round', experiment='T-9', round=1, stage='регистрация', predictions=3, dir=os.path.join(S, 'r9'), findings=[])])
            rc, o = run(T); outs.append(o); s = json.loads(o)
            chk(name, rc == 0 and s['предсказаний'] == n and ('ошибки файлов предсказаний' in s) == err)
        json.dump(preds, open(os.path.join(S, 'r9', 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        # 22–24. исход не 0 и не 1
        for bad in (True, 2, 0.5):
            write(T, rep + [dict(op='outcome', experiment='T-1', round=1, id='П3', outcome=bad)]); rc, o = run(T); outs.append(o)
            chk(f'исход {bad!r} — ошибка', rc != 0 and 'нужен 0 или 1' in o)
        # 25. неизвестный этап
        write(T, rows); rc, o = run(T, '--stage', 'T-1', 'регистр'); outs.append(o)
        chk('25 неизвестный этап — ошибка', rc != 0 and 'не из' in o)
        rc, o = run(T, '--stage', 'T-1', 'сводка'); outs.append(o)
        # 26. текст предсказаний нигде не печатается
        chk('26 текст предсказаний не печатается', not any('СЕКРЕТ-XYZ' in x or 'КРИТЕРИЙ-XYZ' in x for x in outs))

        # 27–28. «не проверено» не закрывает этап без флага (проверяющий, KID-ARCH р1 № 15)
        t1 = [dict(op='round', experiment='X', round=1, stage='замысел', findings=[dict(id='1', p=0.9, short='неудобная находка')]),
              dict(op='verdict', experiment='X', round=1, id='1', verdict='не проверено')]
        ok, lines = m.stage_check(t1, 'X', 'замысел')
        chk('27 «не проверено» без флага — не закрыт', not ok)
        ok, lines = m.stage_check(t1, 'X', 'замысел', True)
        chk('28 «не проверено» с --accept-unchecked — закрыт, список напечатан', ok and any('не проверено' in l for l in lines))
        write(T, t1); rc, o = run(T, '--stage', 'X', 'замысел', '--accept-unchecked')
        chk('28а флаг доходит из командной строки', rc == 0 and 'приняты флагом' in o)
        # 29. повтор номера раунда в опыте (№ 16)
        t2 = [dict(op='round', experiment='Y', round=1, stage='замысел', findings=[dict(id='1', p=0.8, short='з1'), dict(id='2', p=0.7, short='з2')]),
              dict(op='verdict', experiment='Y', round=1, id='1', verdict='верно'),
              dict(op='verdict', experiment='Y', round=1, id='2', verdict='верно'),
              dict(op='round', experiment='Y', round=1, stage='пилот', findings=[dict(id='1', p=0.9, short='п1'), dict(id='2', p=0.9, short='п2')])]
        ok, lines = m.stage_check(t2, 'Y', 'пилот')
        chk('29 повтор номера раунда — не закрыт, назван', not ok and any('повторяется' in l for l in lines))
        s, _ = m.summary(t2)
        chk('30 сводка называет повтор ключа', s.get('повторы ключа (опыт, раунд)') == ['Y раунд 1'])
        # 31–33. настоящий список: повторов нет, --brief и --open работают
        s, _ = m.summary(m.load(m.TRACK))
        chk('31 настоящий список: повторов ключа нет', 'повторы ключа (опыт, раунд)' not in s)
        p = subprocess.run([sys.executable, TOOL, '--brief'], capture_output=True, text=True)
        chk('32 --brief на настоящем списке — код 0', p.returncode == 0 and p.stdout.startswith('  проверяющий:'))
        p = subprocess.run([sys.executable, TOOL, '--open'], capture_output=True, text=True)
        chk('33 --open на настоящем списке — код 0', p.returncode == 0)
        # 34–37. committed_once на поддельном git (№ 17)
        x = os.path.join(ROOT, 'x', 'predictions.json')
        m._git = fake_git('a' * 40 + '\n', ''); chk('34 один коммит, копия чистая — нет ошибки', m.committed_once(x) is None)
        m._git = fake_git('a' * 40 + '\n' + 'b' * 40 + '\n', ''); chk('35 два коммита (правка после регистрации) — ошибка', m.committed_once(x))
        m._git = fake_git('', ''); chk('36 файл не в git — ошибка', m.committed_once(x))
        m._git = fake_git('a' * 40 + '\n', ' M x/predictions.json\n'); chk('37 изменён в рабочей копии — ошибка', m.committed_once(x))
        m._git = real
        # 38–40. настоящий git, только чтение
        shallow = subprocess.run(['git', '--no-optional-locks', '-C', ROOT, 'rev-parse', '--is-shallow-repository'], capture_output=True, text=True).stdout.strip()
        if shallow == 'false':
            one = os.path.join(ROOT, 'reviewer', 'rounds', '2026-12-15_KID-SYNTH_1', 'findings.md')
            chk('38 настоящий git: файл одного коммита — нет ошибки', m.committed_once(one) is None)
            chk('39 настоящий git: reviewer/track.jsonl (много коммитов) — ошибка', m.committed_once(m.TRACK))
            chk('40 настоящий git: файла нет — ошибка', m.committed_once(os.path.join(ROOT, 'reviewer', 'rounds', '__нет__', 'predictions.json')))
        else:
            skipped.append('38–40 (мелкий клон)')
        # 41. отчёт видит незакоммиченные предсказания
        w = [dict(op='round', experiment='W', round=1, stage='регистрация', predictions=1, findings=[],
                  dir=os.path.join('reviewer', 'rounds', '__нет__')),
             dict(op='round', experiment='W', round=2, stage='отчёт', findings=[], dir='x'),
             dict(op='outcome', experiment='W', round=1, id='П1', outcome=1)]
        ok, lines = m.stage_check(w, 'W', 'отчёт')
        chk('41 отчёт: предсказания не в git — не закрыт', not ok and any('коммитов' in l for l in lines))
        # 42. раунды до правила без поля stage (KID-ARCH р1, № 22)
        old = [dict(op='round', experiment='Z', round=1, kind='аудит отчёта', findings=[dict(id='1', p=0.7, short='z')]),
               dict(op='verdict', experiment='Z', round=1, id='1', verdict='верно')]
        ok, lines = m.stage_check(old, 'Z', 'разбор')
        chk('42 раунд до правила: не закрыт, назван «до правила»', not ok and any('до правила' in l for l in lines))
        # 44. раунды после последнего арбитра (ERRORS № 459): заглушка docs с двумя заходами
        with tempfile.TemporaryDirectory() as dd:
            json.dump({'population': [['A', 1, '1'], ['A', 2, '1']]}, open(os.path.join(dd, 'x_arbiter_1.json'), 'w'))
            json.dump({'population': [['B', 1, '1']]}, open(os.path.join(dd, 'x_arbiter_2.json'), 'w'))
            json.dump({'note': 'без совокупности'}, open(os.path.join(dd, 'x_arbiter_3.json'), 'w'))
            rr = [dict(op='round', experiment=e, round=n, findings=[]) for e, n in (('A', 1), ('B', 1), ('A', 2), ('C', 1), ('C', 2), ('D', 1))]
            chk('44 после последнего покрытого раунда (A 2) — три раунда; последний заход — 3', m.arbiter_gap(rr, dd) == (3, 3))
            chk('44а без заходов — все раунды', m.arbiter_gap(rr, os.path.join(dd, 'нет')) == (None, 6))
            chk('44б history не считается', m.arbiter_gap(rr + [dict(op='history', experiment='E', round=1)], dd) == (3, 3))
        # 45. вторая функция проверяющего: раунды математика не смешиваются с его раундами (слова автора 02.01.2027)
        base = [dict(op='round', experiment='Q', round=1, stage='обход', kind='обход', findings=[dict(id='1', p=0.9, short='к')]),
                dict(op='verdict', experiment='Q', round=1, id='1', verdict='верно', harm='малый')]
        math = [dict(op='round', experiment='Q', round=2, stage='обход', kind='математика', findings=[dict(id='М-01', p=0.5, short='п'), dict(id='М-02', p=0.5, short='без вердикта')]),
                dict(op='verdict', experiment='Q', round=2, id='М-01', verdict='неверно', harm='малый')]
        a, b = m.split(base + math)
        chk('45 строки математика отделены, порядок сохранён', a == base and b == math)
        write(T, base + math)
        code, out = run(T, '--brief')
        chk('45а brief: у проверяющего Брайер 0.01 на 1, у математика 0.25', 'Брайер 0.01 на 1' in out and 'математик: раундов 1, параллелей и находок 2' in out and 'неверно 1, без вердикта 1, Брайер 0.25' in out)
        code, out = run(T, '--open')
        chk('45б open: находка математика без вердикта видна', 'Q раунд 2 № М-02' in out and 'М-01' not in out)
        code, out = run(T)
        chk('45в сводка: находок проверяющего 1, блок «математик» отдельно', json.loads(out)['находок'] == 1 and json.loads(out)['математик']['находок'] == 2)
        write(T, base)
        code, out = run(T)
        chk('45г без раундов математика блока нет', code == 0 and 'математик' not in json.loads(out))
        ok, lines = m.stage_check(base + math, 'Q', 'обход')
        chk('45д замок этапа видит и раунд математика: находка без вердикта — не закрыт', not ok)
        # 45е, 45ж — по живым мутантам 02.01.2027: ключ без опыта; номер раунда строкой и числом
        other = [dict(op='round', experiment='W', round=2, stage='обход', kind='обход', findings=[dict(id='1', p=0.9, short='к')])]
        chk('45е чужой опыт с тем же номером раунда остаётся у проверяющего', m.split(base + math + other) == (base + other, math))
        late = [dict(op='verdict', experiment='Q', round='2', id='М-02', verdict='верно', harm='малый')]
        chk('45ж вердикт с номером раунда строкой идёт за своим раундом', m.split(base + math + late) == (base, math + late))
    n_ok = sum(c for _, c in res)
    print(f'{n_ok} из {len(res)}' + (f'; пропущено: {", ".join(skipped)}' if skipped else ''))
    return 0 if n_ok == len(res) else 1


if __name__ == '__main__':
    sys.exit(main())
