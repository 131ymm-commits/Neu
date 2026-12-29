"""Что можно узнать о просьбе lightcraft из готовых ответов: списки негодных, место просьбы в разговоре, что идёт после неё, сколько длились прогоны. python3 -I -B light2.py"""
import json
from pathlib import Path
G = Path("/home/user/Neu/gha_out"); A = json.loads(Path("/home/user/Neu/experiments/2026-12-28_ONION-10/run/ask/lightcraft.json").read_text())
for it in A["разговоры"]:
    for i, (tool, args) in enumerate(it["просьбы"]):
        if "findFilmDefects" in json.dumps(args): print("разговор", it["имя"], "ждать", it.get("ждать"), "просьба", i + 1, "из", len(it["просьбы"]), "| до:", it["просьбы"][max(0, i - 3):i], "| после:", it["просьбы"][i + 1:i + 6], "| сначала:", it.get("сначала"))
for n in ("ask", "judge1", "judge2", "judge3"):
    d = G / f"onion10_{n}_lightcraft"
    for f in sorted(d.glob("judge*.json")):
        j = json.loads(f.read_text()); print("==", n, f.name, {k: v for k, v in j.items() if not isinstance(v, (dict, list))}); print("   негодные:", *j["вопросы"]["негодные"], sep="\n      ")
s = json.loads((G / "onion10_ask_lightcraft/said.json").read_text()); print({k: v[:700] for k, v in s.items() if "findFilmDefects" in k})
