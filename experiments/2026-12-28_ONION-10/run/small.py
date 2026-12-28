"""ONION-10: запуск и сжатие одной программы в трёх видах — Р (своя папка, свой список версий), О (из общей базы, отдельным файлом), Х (химера). python3 -B small.py КЛОН → /out/small.json
Повод: в первом замере (measure.py) запуск был округлён ожиданием Python до ступеней, а архив «раздельных» сделан из О, хотя по плану «раздельно» — это Р."""
import json, os, shutil, statistics, subprocess, sys
from pathlib import Path
from measure import CACHE, OUT, WORK, packed, timed
ALSO, ROUNDS = Path(os.environ.get("ALSO", "/also")), int(os.environ.get("ROUNDS", 41)); name = sys.argv[1]; app = f"{name}-cli"
files = {"Р": ALSO / "p" / app, "О": CACHE / "x/обычная" / app, "Х": CACHE / "x/обычная/chimera"}; spot = WORK / "small"; shutil.rmtree(spot, ignore_errors=True)
for k, f in files.items(): (spot / k).mkdir(parents=True); shutil.copy2(f, spot / k / app)          # химера — под именем программы
os.sync(); took = {k: [] for k in files}
for _ in range(ROUNDS):
    for k in files: ms, code = timed(spot / k / app, "--version"); took[k].append(ms); assert code == 0, (k, code)
said = {k: subprocess.run([spot / k / app, "--version"], capture_output=True, text=True).stdout for k in files}; assert len(set(said.values())) == 1 and said["Р"].strip(), said
quart = lambda v: {"медиана": round(statistics.median(v), 2), "четверти": [round(x, 2) for x in statistics.quantiles(v, n=4)[::2]]}
answer = {"программа": name, "запуск, мс": {k: quart(v[1:]) for k, v in took.items()}, "байт": {k: f.stat().st_size for k, f in files.items()}, "xz -9, байт": {k: packed([files[k]], "xz", "-9", "-T4", "-c") for k in "РО"}}
(OUT / "small.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n"); print(json.dumps(answer, ensure_ascii=False))
