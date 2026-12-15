"""FMM-01 р2 проверяющего, находка 1: стенд «нулевая строка в выводе KM 2023».
Код KM пишет нулевой множитель как «)» (updated_code/mm.cpp, writeMatrix: «(» затирается seekp(-1)), а ранг в stdout считает
строки вместе с нулевыми. Подменный «код KM» (скрипт) отдаёт схему KM 2×3×4 ранга 20 из их solutions и нулевую строку «)*(b11)*(c11)»,
ранг в выводе — 21 (< 24 у школьной: файл становится лучшим). Код KM не запускается.
python3 km_zero_row_stand.py ПАПКА_fmm ПАПКА_solutions_KM
Исходный код (f21b237f): km_loop бросает ValueError — в p3b оно уходит через f.result(), часть падает без json.
С патчем patch_km_zero_rows.diff: ok, best 20 (честный ранг), best_reported 21, zero_rows 1."""
import os, sys, tempfile
CODE, SOLD = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
sys.path.insert(0, CODE)
import pilot as P  # noqa: E402
TMP = tempfile.mkdtemp(prefix="kmz_")
SOL = os.path.join(SOLD, "234-20-mod0.exp")
fake = os.path.join(TMP, "fakezero.py")
open(fake, "w").write("#!/usr/bin/env python3\nimport sys\nseed = sys.argv[10]\n"
                      f"lines = [x for x in open({SOL!r}).read().split('\\n') if x.strip()] + [')*(b11)*(c11)']\n"
                      "name = 'kz%s.exp' % seed\nopen(name, 'w').write('\\n'.join(lines) + '\\n')\nprint('%s,%d' % (name, len(lines)))\n")
os.chmod(fake, 0o755)
try:
    r = P.km_loop(fake, "234", 0.2, 1000, 5, os.path.join(TMP, "w"), os.path.join(TMP, "keep.exp"))
    print({k: r[k] for k in ("ok", "best", "best_reported", "zero_rows") if k in r})
except Exception as e:  # noqa: BLE001
    print("ИСКЛЮЧЕНИЕ", type(e).__name__, str(e)[:90])
