"""Зонд блока main pilot.py (строки 220–238: DRY из --dry, res["dry"], печать итога части, код выхода) — ERRORS № 442.
Исходник pilot.py из ARGV[1] исполняется с «if __name__ == "__main__":» → «def _main():»; build и части p1…p4 подменены
заготовками, которые читают глобальный DRY модуля. Сценарии: (часть, флаг --dry, passed, truth). Печатает json:
по сценарию — хвост строки итога (после «→»), код выхода, поле dry в json части.
python3 mainprobe.py FMM_DIR"""
import io, json, os, sys, tempfile, contextlib
FMM = os.path.abspath(sys.argv[1]); sys.path.insert(0, FMM)
src = open(os.path.join(FMM, 'pilot.py')).read(); assert src.count('if __name__ == "__main__":') == 1
src = src.replace('if __name__ == "__main__":', 'def _main():\n    global DRY')
SC = [("p1", False, True, True), ("p1", False, False, True), ("p2", False, None, True), ("p1", True, "dry", True),
      ("p3b", False, False, False), ("p4", False, True, True), ("p3a", True, "dry", True)]
out = {}
for part, dry, passed, truth in SC:
    ns = {'__name__': 'pilot_probe', '__file__': os.path.join(FMM, 'pilot.py')}
    exec(compile(src, 'pilot.py', 'exec'), ns)
    def canned(*a, **k):
        p = (None if ns['DRY'] else True) if passed == "dry" else passed
        return {"runs": [], "criterion": {"rule": "R", "truth": truth, "passed": p}}
    for f in ('p1', 'p2', 'p3a', 'p3b', 'p4'): ns[f] = canned
    ns['build'] = lambda tmp: {}
    od = tempfile.mkdtemp(prefix='mp_'); argv = ['pilot.py', part, od] + (['--formats', '444'] if part in ('p2', 'p3b') else []) + (['--dry'] if dry else [])
    sys.argv = argv; buf = io.StringIO(); code = None
    with contextlib.redirect_stdout(buf):
        try: ns['_main']()
        except SystemExit as e: code = e.code
    line = [l for l in buf.getvalue().split('\n') if 'критерий' in l]
    jd = json.load(open(os.path.join(od, part + '.json'))).get('dry') if os.path.exists(os.path.join(od, part + '.json')) else 'нет json'
    out[f"{part}|dry={dry}|passed={passed}|truth={truth}"] = {'label': line[0].split('→')[-1].strip() if line else None, 'exit': code, 'json_dry': jd}
print(json.dumps(out, ensure_ascii=False, sort_keys=True))
