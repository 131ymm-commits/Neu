"""Переносит мозг малыша (веса kid) с сервера в страницу телефона: apps/child_sim/index.html получает веса внутрь.
python3 kid/export_phone.py <state_dir> apps/child_sim/phone_template.html apps/child_sim/index.html"""
import base64, json, sys, numpy as np
st, tpl, out = sys.argv[1:4]
z = np.load(f"{st}/state.npz"); meta = json.load(open(f"{st}/meta.json"))
w = {k: {"s": list(z[f"kid.{k}"].shape), "d": base64.b64encode(z[f"kid.{k}"].astype("<f4").tobytes()).decode()}
     for k in ("W1", "b1", "W2", "b2", "W3", "b3")}
brain = {"day": meta["day"], "stage": meta["stage"], "w": w}
if out.endswith(".json"):
    json.dump(brain, open(out, "w")); print("мозг", meta["day"]); sys.exit()
html = open(tpl).read().replace("/*BRAIN*/null", json.dumps(brain))
open(out, "w").write(html); print("день мозга", meta["day"], "урок", meta["stage"])
