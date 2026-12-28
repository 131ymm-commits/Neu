"""ONION-10: каждое расхождение — много раз, прежде чем искать причину. python3 -B again.py КЛОН СКОЛЬКО [ВИД…]
Какие вопросы повторять — odd.json (клон → вопросы, на которых судья видел расхождение или «то так, то эдак»; «все» — весь список, а в ответ идут только вопросы, где хоть раз ответили иначе). Сеансы с ними спрашиваются СКОЛЬКО раз у Р, О и Х вперемежку.
Ответ: /out/again.json — у каждого вопроса все разные ответы каждой из трёх и сколько раз каждый был. Если спор о файле, сам файл (до 300 КБ, по одному от каждой) ложится в /out/odd/: причину ищут на нём."""
import json, os, shutil, subprocess, sys
from collections import Counter
from pathlib import Path
import judge as J, unpack as U

def spoils(odd, now):
    """После каждого сеанса спорные файлы копируются, пока папка не убрана; now — чья сейчас очередь."""
    whole = J.files
    def files(title, found):
        whole(title, found)
        for place, d in (("папка", J.SPOT / "room"), ("дом", J.SPOT / "home")):
            for f in sorted(d.rglob("*")):
                q = f"{title}: {place}/{J.plain(str(f.relative_to(d)))}"; to = J.OUT / "odd" / now["кто"] / q.replace("/", "_").replace(": ", "_")
                if q in odd and f.is_file() and f.stat().st_size <= 300_000 and not to.exists(): to.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(f, to)
    J.files = files
def main(name, times, *kinds):
    odd = json.loads(Path(os.environ.get("ODD", J.HERE / "odd.json")).read_text())[name]; asked = json.loads((J.ASK / f"{name}.json").read_text()); whole = odd == "все"; titles = {it["имя"] for part in ("разговоры", "файлы") for it in asked.get(part, [])} if whole else {q.split(": ", 1)[0] for q in odd}
    if not J.CLOCK.exists(): subprocess.run(["cc", "-shared", "-fPIC", "-O1", "-o", str(J.CLOCK), str(J.HERE / "clock.c")], check=True)
    kinds = list(kinds) or ["О", "обычная"]; file = lambda k: J.ALSO / "p" / f"{name}-cli" if k == "Р" else J.CACHE / "x/обычная" / f"{name}-cli" if k == "О" else J.CACHE / "x" / k / "chimera"; found = {k: [] for k in ("Р", *kinds)}; now = {}; spoils(set() if whole else set(odd), now)
    for _ in range(times):
        for k in found:
            got = {}; now["кто"] = k
            for part, one in (("разговоры", J.talk), ("файлы", J.make)):
                for it in asked.get(part, []):
                    if it["имя"] in titles: one(it, f"{name}-cli", file(k), got)
            found[k].append(got)
        first = {k: r[0] for k, r in found.items()}; every = {q: {k: Counter(r.get(q, "нет ответа") for r in rounds) for k, rounds in found.items()} for q in (first["Р"] if whole else odd)}
        if whole: every = {q: t for q, t in every.items() if len({a for c in t.values() for a in c}) > 1}; odd = list(every)
        answer = {"программа": name, "раз": len(found["Р"]), "всегда иначе, чем у Р": {k: [q for q in odd if not set(every[q][k]) & set(every[q]["Р"])] for k in kinds}, "у самой Р непостоянны": [q for q in odd if len(every[q]["Р"]) > 1],
                  "только порядок ключей": [q for q in odd if all(J.same(first["Р"].get(q, ""), first[k].get(q, "")) for k in kinds)], "только сжатие": [q for q in odd if all(U.kin(first["Р"].get(q, ""), first[k].get(q, "")) for k in kinds)],
                  "вопросы": {q: {k: [[n, a if len(a) < 20_000 else a[:20_000] + "…"] for a, n in c.most_common(6)] for k, c in t.items()} for q, t in every.items()}}
        (J.OUT / "again.json").write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n")
    shutil.rmtree(J.SPOT, ignore_errors=True); print(json.dumps({"вопросов": len(odd), **{k: v if isinstance(v, (int, str)) else {x: len(y) for x, y in v.items()} if isinstance(v, dict) else len(v) for k, v in answer.items() if k != "вопросы"}}, ensure_ascii=False))
if __name__ == "__main__": main(sys.argv[1], int(sys.argv[2]), *sys.argv[3:])
