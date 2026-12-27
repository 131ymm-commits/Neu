"""Крайние случаи для правил чтения: python3 -B run/test_read.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from read import read, verdict
F, names = "f" * 12, ["a", "b", "c", "d"]; plan = {"свежая": F + "0" * 28, "клоны": {n: {} for n in names}}
def it(code, ours=0, lib=0): return {"код": code, "ошибок в клоне": ours, "ошибок в библиотеке": lib, "файлов клона с ошибкой": bool(ours), "примеры": [], "иначе": []}
def part(own, revs, base=0, back=0): return {"своя ревизия": own, "как опубликован": it(base), "ревизии": {own: {"дата": "2026-01-01", "номера": it(back), "полный слой": it(0)}, **{s: {"дата": d, "номера": n, **({"полный слой": f} if f else {})} for s, (d, n, f) in revs.items()}}}
fresh = lambda n, f=None: {F: ("2026-02-01", n, f)}
own = {n: n * 12 for n in names}
everyone = read({n: [part(own[n], fresh(it(0)))] for n in names}, plan); assert len(everyone["numbers"]["на свежей"]) == 4 and everyone["numbers"]["доля на лучшей"] == 1 and everyone["цена на свежей"]["клоны"] == {} and everyone["numbers"]["лучшая"] == F
nobody = read({n: [part(own[n], fresh(it(101, 5), it(101, 3)))] for n in names}, plan); assert nobody["numbers"]["на свежей"] == [] == nobody["layer"]["на свежей"] and len(nobody["numbers"]["на лучшей"]) == 1 and nobody["цена на свежей"]["медиана ошибок у несобравшихся с полным слоем"] == 3
only = read({n: [part(own[n], fresh(it(101, 0, 1), it(0)))] for n in names}, plan); assert only["numbers"]["на свежей"] == [] and len(only["layer"]["на свежей"]) == 4 and only["layer"]["ответ"] == verdict(1) and only["numbers"]["ответ"] == verdict(0.25)
odd = read({"a": [part(own["a"], fresh(it(0)), base=101)], "b": [part(own["b"], fresh(it(0)), back=101)], "c": [], "d": [part(own["d"], fresh(it(-1))), part(own["d"], {}, back=0)]}, plan)
assert set(odd["вне счёта"]) == {"a", "b", "c"} and odd["в счёте"] == ["d"] and odd["numbers"]["на свежей"] == [] and odd["numbers"]["без ответа"] == 3 == odd["layer"]["без ответа"]   # свежая не успела, на ревизиях a и b его не пробовали
second = read({"d": [part(own["d"], fresh(it(0))), part(own["d"], {}, back=101)]}, plan); assert second["вне счёта"]["d"].startswith("замена")
assert [verdict(x) for x in (0.75, 0.74, 0.25, 0.24)] == [verdict(1), verdict(0.5), verdict(0.5), verdict(0)]; print("верно")
