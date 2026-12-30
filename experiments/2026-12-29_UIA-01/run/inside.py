"""УИА-01, внутри контейнера без сети: всё, что умеет inner.py из ONION-13, и ещё «дело» — запустить программу и дождаться ответов на несколько просьб подряд."""
import json, sys, time
sys.path.insert(0, "/e/2026-12-29_ONION-13/run")
import inner

def work(q):
    """Время меряется от запуска: до приветствия и до ответа на последнюю просьбу. Просьба без ответа обрывает дело."""
    inner.fresh(); began = time.perf_counter(); t = inner.cli(q["path"], q["words"]); found = {"ответила раз": 0}
    if t.hello:
        found["ответ, с"] = time.perf_counter() - began
        for name in q["asks"]:
            if t.ask("tools/call", {"name": name, "arguments": {}}, 60) is None: break
            found["ответила раз"] += 1; found["последний ответ, с"] = time.perf_counter() - began
    inner.stop(t.p); return found
DO = {"launch": inner.launch, "gather": inner.gather, "scatter": inner.scatter, "work": work}
if __name__ == "__main__":
    for line in sys.stdin:
        q = json.loads(line)
        try: r = DO[q["do"]](q)
        except Exception as e: r = {"сбой": f"{type(e).__name__}: {e}"[:300]}
        print(json.dumps(r, ensure_ascii=False), flush=True)
