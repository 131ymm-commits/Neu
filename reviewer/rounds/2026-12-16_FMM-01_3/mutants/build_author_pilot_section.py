"""Собирает author_pilot_section.py — раздел pilot.py самопроверки автора fmm/test_fmm_r2.py (f5a74aa8) без раздела C:
строки 1–40 (заголовок: импорты, CODE из argv, check, safe, TMP), строка 86 (STRASSEN) и строки 192–341 (pilot.py, Q0–Q19, итог).
Раздел C (сборка и прогоны flip.c/pool.c) pilot.py не импортирует, поэтому для мутантов pilot.py вердикт полного файла = вердикт
этого раздела (сверено полным прогоном на части мутантов — run_mutants.py, «full_check»)."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, '..', '_tmp', 'fmmcode', 'fmm', 'test_fmm_r2.py')).read().split('\n')
assert src[85].startswith('STRASSEN = '), src[85][:40]
assert src[191].startswith('# ======================= pilot.py'), src[191][:40]
assert src[340].startswith('sys.exit(1 if FAIL else 0)'), src[340]
out = src[:40] + [src[85]] + src[191:341]
open(os.path.join(HERE, 'author_pilot_section.py'), 'w').write('\n'.join(out) + '\n')
print('строк', len(out))
