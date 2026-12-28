"""ONION-10: черновик вопросов судье — по одной только раздельной программе (ветвь Р), до первой сверки с химерой. Без сети. python3 -B asks.py КЛОН → /out/КЛОН.json
Разговор: каждый инструмент без параметров; каждая команда программы без параметров, по сорок команд на свежий запуск; при каждом запуске сначала открывается новый документ, если программа умеет его создать.
Из hand.json, составленного руками по справке программ: чем открывается новый документ (или с какими словами запускать) и команды, которые создают файлы."""
import json, os, re, sys
from pathlib import Path
from talk import wake
OUT, ALSO = (Path(os.environ.get(k, v)) for k, v in (("OUT", "/out"), ("ALSO", "/also"))); HAND = json.loads(Path(os.environ.get("HAND", Path(__file__).resolve().parent / "hand.json")).read_text())
LISTS, RUNS = r"(?:engine_)?(?:commands?_list|list_commands|commands)", r"(?:engine_)?(?:commands?_run|run_command|execute_command|commands?_execute|execute|command)"
def inside(m):
    """Все JSON-значения ответа инструмента: разобранный текст и структура."""
    r = (m or {}).get("result", {}); found = [r["structuredContent"]] if "structuredContent" in r else []
    for c in r.get("content", []):
        try: found.append(json.loads(c.get("text", "")))
        except ValueError: pass
    return found
def ids(x, key):
    """Номера команд — в том порядке, в каком программа их называет."""
    if isinstance(x, dict):
        if isinstance(x.get(key), str): yield x[key]
        for v in x.values(): yield from ids(v, key)
    elif isinstance(x, list):
        for v in x: yield from ids(v, key)
def lines(m):
    """То же, если список — простой текст (figcraft): строка начинается с номера команды «слово.слово»."""
    return list(dict.fromkeys(x for c in (m or {}).get("result", {}).get("content", []) for x in re.findall(r"^\s*([A-Za-z][\w-]*(?:\.[\w-]+)+)\*?(?=\s)", c.get("text", ""), re.M)))
def first(tools, pattern): return next((t for t in tools if re.fullmatch(pattern, t["name"])), None)
def main(name):
    room = Path("/tmp/asks"); room.mkdir(exist_ok=True); known = HAND.get(name, {})
    t, way = wake(ALSO / "p" / f"{name}-cli", name, {"PATH": os.environ["PATH"], "HOME": str(room), "LANG": "C.UTF-8"}, room, known.get("слова")); tools = t.tools(); every, run, found = first(tools, LISTS), first(tools, RUNS), []
    if every and run:
        m = t.ask("tools/call", {"name": every["name"], "arguments": known.get("список", {})}, 60); said = inside(m); found = next((list(dict.fromkeys(got)) for key in ("id", "command", "name") if (got := [i for x in said for i in ids(x, key)])), []) or lines(m)
        if not found: sys.exit(f"{name}: список команд есть, а прочитать его не удалось")
    t.close(); shape = (run or {}).get("inputSchema", {}); props, must = shape.get("properties", {}), shape.get("required", []); key = next((k for k in ("id", "command", "name", *must) if k in props), "id"); more = {k: {} for k in must if k != key}; start = known.get("новый", [])
    plan = {"разговоры": [{"имя": "инструменты", "слова": way, "просьбы": [[x["name"], {}] for x in tools]}]}
    for i in range(0, len(found), 40): plan["разговоры"].append({"имя": f"команды {i // 40 + 1}", "слова": way, "без": ["список"], **({"сначала": start} if start else {}), "просьбы": [[run["name"], {key: c, **more}] for c in found[i:i + 40]]})
    plan["файлы"] = known.get("файлы", []); (OUT / f"{name}.json").write_text(json.dumps(plan, ensure_ascii=False, indent=0) + "\n"); print(json.dumps({"инструментов": len(tools), "список": every and every["name"], "запуск": run and run["name"], "ключ": key, "ещё": sorted(more), "команд": len(found), "первые": found[:5], "файлы, команд": sum(len(x["команды"]) for x in plan["файлы"])}, ensure_ascii=False))
if __name__ == "__main__": main(sys.argv[1])
