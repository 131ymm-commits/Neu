import json, re, tomllib
from collections import Counter, defaultdict
from pathlib import Path
B = Path("/home/user/Neu/gha_out")
P = "photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
rd = lambda j, f: json.loads((B / f"onion10_{j}" / f"{f}.json").read_text())
clean = lambda t: {k: v for k, v in t.items() if k.strip()}
own = {p: clean(rd(f"one_{p}", "pieces")) for p in P}; base = {j: clean(rd(j, "pieces")) for j in ("chimera", "chimera2", "chimera3")}
def line(v):
    n = [int(x) for x in re.findall(r"\d+", v.split("+")[0].split("-")[0])[:3]] + [0, 0, 0]
    return (n[0],) if n[0] else (0, n[1]) if n[1] else (0, 0, n[2])
asked = defaultdict(set); known = set()
for t in own.values():
    for k, s in t.items(): asked[k] |= set(s); known.add(k)
for j, t in base.items():
    print(j, "пакетов", len(t), "соединительных", sum(k.startswith(("one-", "chimera ")) for k in t), "минус:", len(t) - sum(k.startswith(("one-", "chimera ")) for k in t))
    have = defaultdict(dict)
    for k, s in t.items(): n, v = k.rsplit(" ", 1); have[n, line(v)][k] = set(s)
    pairs = other = nobodyver = extra = extrasame = miss = 0
    for p, o in own.items():
        for k, s in o.items():
            n, v = k.rsplit(" ", 1); now = have.get((n, line(v)))
            if not now: miss += 1; continue
            pairs += 1; o_ = k not in now; other += o_; nobodyver += o_ and not (known & now.keys())
            got = now[k] if k in now else set.union(*now.values()); e = not got <= set(s); extra += e; extrasame += e and k in now
    print("   пар", pairs, "другая версия", other, "версии нет ни у кого", nobodyver, "лишние переключатели", extra, "при той же версии", extrasame, "| не нашёл пары", miss)
    ex = {k: sorted(set(s) - asked[k]) for k, s in t.items() if k in asked and set(s) - asked[k]}
    print("   чего не просил никто: пакетов", len(ex), "из", sum(k in asked for k in t), {k: v[:6] for k, v in ex.items()})
print("craft 0.1.0 просят:", {p: [s for s in o.get("craft 0.1.0", []) if s in ("ui", "text", "default")] for p, o in own.items() if "craft 0.1.0" in o})
print("craft-text 0.1.0 просят:", {p: o["craft-text 0.1.0"] for p, o in own.items() if "craft-text 0.1.0" in o}); print("в базе:", {j: t.get("craft-text 0.1.0") for j, t in base.items()})
print("просят zlib-rs у flate2:", [p for p, o in own.items() for k, s in o.items() if k.startswith("flate2 ") and "zlib-rs" in s], "у кого flate2:", len([p for p, o in own.items() if any(k.startswith("flate2 ") for k in o)]))
print("просят hash у ruzstd:", {p: s for p, o in own.items() for k, s in o.items() if k.startswith("ruzstd ") and "hash" in s})
print("craft-audio запись:", {p: [x for x in s if "encode" in x] for p, o in own.items() for k, s in o.items() if k.startswith("craft-audio ")})
# спорные подмены
for j in ("chimera", "chimera2", "chimera3"):
    dis = rd(j, "many")["химера"]["спорные подмены"]; lock = tomllib.loads((B / f"onion10_{j}" / "chimera.lock").read_text())["package"]
    for name, how in dis.items():
        inlock = [(p["version"], p.get("source", "ПАПКА")[:60]) for p in lock if p["name"] == name]; users = {p: [k for k in o if k.rsplit(" ", 1)[0] == name] for p, o in own.items()}; users = {p: v for p, v in users.items() if v}
        print(j, name, "в списке химеры:", inlock, "| кому нужен сам по себе:", users)
cfg = tomllib.loads((B / "onion10_chimera3" / "chimera.toml").read_text()); print("подмены в chimera.toml:", {n: {k: v for k, v in t.items() if k in ("egui-wgpu", "wgpu-hal", "egui-phosphor")} for n, t in cfg.get("patch", {}).items()})
