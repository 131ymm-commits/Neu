"""ONION-10: разговор с программой в режиме для агентов (MCP: строки JSON через стандартный ввод и вывод). Общее для осмотра, судьи и замера памяти."""
import json, os, queue, signal, subprocess, threading, time
HEADLESS = "photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft deckcraft effectcraft cadcraft".split()
def words(name): return ["mcp", *(["--headless"] if name in HEADLESS else [])]

class Talk:
    """Один разговор. ask возвращает ответ целиком, None — программа не ответила вовремя или закончилась."""
    def __init__(self, cmd, env=None, cwd=None, wait=60):
        self.p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, cwd=cwd, start_new_session=True); self.q, self.n = queue.Queue(), 0
        threading.Thread(target=self.read, daemon=True).start(); self.hello = self.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "neu", "version": "1"}}, wait)
        if self.hello: self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    def read(self):
        for line in self.p.stdout: self.q.put(line)
        self.q.put(None)
    def send(self, m):
        try: self.p.stdin.write(json.dumps(m).encode() + b"\n"); self.p.stdin.flush()
        except OSError: pass
    def ask(self, method, params=None, wait=20):
        self.n += 1; self.send({"jsonrpc": "2.0", "id": self.n, "method": method, **({"params": params} if params is not None else {})}); end = time.time() + wait
        while (left := end - time.time()) > 0:
            try: line = self.q.get(timeout=left)
            except queue.Empty: break
            if line is None: self.q.put(None); break
            try: m = json.loads(line)
            except ValueError: continue
            if "method" in m and "id" in m: self.send({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "no"}}); continue    # просьбы самой программы: отказ
            if m.get("id") == self.n: return m
        return None
    def tools(self):
        found, cursor = [], None
        for _ in range(64):
            m = self.ask("tools/list", {"cursor": cursor} if cursor else {}, 60); r = (m or {}).get("result", {}); found += r.get("tools", []); cursor = r.get("nextCursor")
            if not cursor: return found
    def alive(self): return self.p.poll() is None
    def close(self):
        try: self.p.stdin.close(); self.p.wait(3)
        except (OSError, subprocess.TimeoutExpired): pass
        try: os.killpg(self.p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        self.p.wait(10)
