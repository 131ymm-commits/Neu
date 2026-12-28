"""ONION-10: осмотр отдельной программы (ветвь Р) — что она умеет. По этому осмотру составляются вопросы судье. Без сети. python3 -B look.py КЛОН"""
import json, os, re, subprocess, sys
from pathlib import Path
from talk import Talk, words
OUT, CACHE = (Path(os.environ.get(k, v)) for k, v in (("OUT", "/out"), ("CACHE", "/cache")))
name = sys.argv[1]; app = CACHE / "p" / f"{name}-cli"; home = Path("/tmp/look"); home.mkdir(exist_ok=True); env = {"PATH": os.environ["PATH"], "HOME": str(home), "LANG": "C.UTF-8"}
def say(*a):
    try: p = subprocess.run([app, *a], env=env, cwd=home, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=60); return p.returncode, (p.stdout + p.stderr)
    except subprocess.TimeoutExpired: return -1, "не ответила за минуту"
code, text = say("--version"); found = {"--version": [code, text.strip()[:300]]}; code, top = say("--help"); pages = {"": top}
part = re.search(r"^(?:Commands|Subcommands|COMMANDS)[^\n]*:\n((?:[ \t]+.*\n|\n)+)", top, re.M); subs = re.findall(r"^ {2,4}([a-z][a-z0-9-]+)", part[1], re.M) if part else []
for s in [s for s in dict.fromkeys(subs) if s != "help"][:60]: pages[s] = say(s, "--help")[1]
(OUT / "help.txt").write_text("".join(f"##### {name}-cli {k}\n{v.strip()}\n\n" for k, v in pages.items())); found["подкоманды"] = sorted(k for k in pages if k)
for args in (words(name), ["mcp"]):
    t = Talk([app, *args], env, home)
    if t.hello: break
    t.close()
found["разговор"] = {"слова": args, "ответила": bool(t.hello), "о себе": (t.hello or {}).get("result", {}).get("serverInfo")}
if t.hello: tools = t.tools(); (OUT / "tools.json").write_text(json.dumps(tools, ensure_ascii=False, indent=0) + "\n"); found["инструментов"] = len(tools); t.close()
(OUT / "look.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n"); print(json.dumps(found, ensure_ascii=False)[:600])
