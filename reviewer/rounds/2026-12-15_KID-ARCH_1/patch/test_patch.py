"""Проверка патча reviewer_track.patch на заглушках (KID-ARCH р1). Запуск: PYTHONDONTWRITEBYTECODE=1 python3 test_patch.py"""
import importlib.util, io, json, os, subprocess, sys, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
STUB = os.path.join(HERE, '..', 'stub_track')
spec = importlib.util.spec_from_file_location('rt_patched', os.path.join(HERE, 'reviewer_track_patched.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.ROOT = REPO; m.TRACK = os.path.join(REPO, 'reviewer', 'track.jsonl')
res = []
def check(name, cond): res.append((name, bool(cond))); print(('ok   ' if cond else 'FAIL ') + name)
# 1. «не проверено» больше не закрывает этап молча
rows = m.load(os.path.join(STUB, 't1_ne_provereno.jsonl'))
ok, lines = m.stage_check(rows, 'X', 'регистрация'); check('t1: «не проверено» без флага — не закрыт', not ok)
ok, lines = m.stage_check(rows, 'X', 'регистрация', True); check('t1: с --accept-unchecked — закрыт и список напечатан', ok and any('не проверено' in l for l in lines))
# 2. повтор номера раунда в опыте
rows = m.load(os.path.join(STUB, 't2_round_collision.jsonl'))
ok, lines = m.stage_check(rows, 'Y', 'регистрация'); check('t2: повтор номера раунда — не закрыт', not ok and any('повторяется' in l for l in lines))
# 3. сводка на настоящем списке — как у исходного инструмента, байт в байт
orig = subprocess.run([sys.executable, os.path.join(REPO, 'tools', 'reviewer_track.py')], capture_output=True, text=True).stdout
buf = io.StringIO()
with contextlib.redirect_stdout(buf): m.main([])
check('сводка на reviewer/track.jsonl совпадает с исходной', buf.getvalue() == orig)
for flag in ('--brief', '--open'):
    o = subprocess.run([sys.executable, os.path.join(REPO, 'tools', 'reviewer_track.py'), flag], capture_output=True, text=True).stdout
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): m.main([flag])
    check(f'{flag} совпадает с исходным', buf.getvalue() == o)
# 4. committed_once: поддельный git
real = m._git
def fake(log, status):
    return lambda args: (0, log) if args[0] == 'log' else (0, status)
m._git = fake('a' * 40 + '\n', ''); check('один коммит, копия чистая — нет ошибки', m.committed_once(os.path.join(REPO, 'x', 'predictions.json')) is None)
m._git = fake('a' * 40 + '\n' + 'b' * 40 + '\n', ''); check('два коммита (правка после регистрации) — ошибка', m.committed_once(os.path.join(REPO, 'x', 'predictions.json')))
m._git = fake('', ''); check('файл не в git — ошибка', m.committed_once(os.path.join(REPO, 'x', 'predictions.json')))
m._git = fake('a' * 40 + '\n', ' M x/predictions.json\n'); check('изменён в рабочей копии — ошибка', m.committed_once(os.path.join(REPO, 'x', 'predictions.json')))
m._git = real
# 5. настоящий git (только чтение): файл одного коммита, файл многих коммитов, незакоммиченная заглушка
one = os.path.join(REPO, 'reviewer', 'rounds', '2026-12-15_KID-SYNTH_1', 'findings.md')
check('настоящий git: findings.md KID-SYNTH р1 (один коммит) — нет ошибки', m.committed_once(one) is None)
check('настоящий git: reviewer/track.jsonl (много коммитов) — ошибка', m.committed_once(os.path.join(REPO, 'reviewer', 'track.jsonl')))
check('настоящий git: файл, которого нет в git, — ошибка', m.committed_once(os.path.join(STUB, 'never_committed', 'predictions.json')))
# 6. замок отчёта видит правку предсказаний
rows = [dict(op='round', date='2026-12-16', experiment='W', round=1, stage='регистрация', predictions=1, findings=[],
             dir=os.path.relpath(os.path.join(STUB, 'never_committed'), REPO)),   # папки нет: проверка не зависит от того, закоммичена ли папка раунда
        dict(op='round', date='2026-12-20', experiment='W', round=2, stage='отчёт', predictions=0, findings=[], dir='x'),
        dict(op='outcome', date='2026-12-20', experiment='W', round=1, id='П1', outcome=1)]
ok, lines = m.stage_check(rows, 'W', 'отчёт'); check('отчёт: незакоммиченные предсказания — не закрыт', not ok and any('коммитов' in l for l in lines))
# 7. сводка называет повтор ключа (опыт, раунд)
s, _ = m.summary(m.load(os.path.join(STUB, 't2_round_collision.jsonl')))
check('сводка: повтор ключа назван', s.get('повторы ключа (опыт, раунд)') == ['Y раунд 1'])
print(f'{sum(c for _, c in res)} из {len(res)}')
sys.exit(0 if all(c for _, c in res) else 1)
