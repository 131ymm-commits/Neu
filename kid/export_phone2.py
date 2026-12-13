"""Мозг мира 2 (рекуррентная сеть kid/kid2.py) -> json для приложения телефона. python3 kid/export_phone2.py <state> <out.json>"""
import base64, json, sys, numpy as np
st, out = sys.argv[1:3]; z = np.load(f"{st}/state.npz"); meta = json.load(open(f"{st}/meta.json"))
KEYS = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo") if "kid.Wz" in z.files else ("Wx", "Wh", "bh", "Wo", "bo")
w = {k: {"s": list(z[f"kid.{k}"].shape), "d": base64.b64encode(z[f"kid.{k}"].astype("<f4").tobytes()).decode()} for k in KEYS}
json.dump({"world": 2, "day": meta["day"], "stage": meta["stage"], "w": w}, open(out, "w")); print("мозг мира 2, день", meta["day"])
