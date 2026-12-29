"""Память: доли химеры к программам по одной во всех четырёх заданиях. python3 -I -B mem.py"""
import json, statistics as st
from pathlib import Path
G = Path("/home/user/Neu/gha_out"); A, B = [], []
for n in ("chimera", "chimera_b", "chimera2", "chimera3"):
    m = json.loads((G / f"onion10_{n}/measure.json").read_text())["память"]; r = {k: [x["всего, КБ"] for x in v] for k, v in m.items()}
    for kind in ("обычная", "закреплённая"):
        o, h = r[kind + ", раздельно"], r[kind + ", химера"]; print(n, kind, round(st.median(h) / st.median(o), 4))
        if kind == "закреплённая": A += o; B += h
print("закреплённые, все замеры вместе:", round(sum(B) / sum(A), 4))
