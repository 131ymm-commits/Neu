"""Мозг мира 2 (рекуррентная сеть kid/kid2.py) -> json для приложения телефона. python3 kid/export_phone2.py <state> <out.json> [--ema]
--ema — выгрузить тень весов (KID_EMA, волна 13) вместо самих весов. В json пишутся порядок чтения (order: lsb или msb) и сон (dreamfresh):
телефон обязан читать цифры в том же порядке, в каком рос мозг."""
import base64, json, sys, numpy as np
st, out = sys.argv[1:3]; use_ema = "--ema" in sys.argv[3:]; z = np.load(f"{st}/state.npz"); meta = json.load(open(f"{st}/meta.json"))
KEYS = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo") if "kid.Wz" in z.files else ("Wx", "Wh", "bh", "Wo", "bo")
src = "kid.ema" if use_ema else "kid"
assert f"{src}.Wo" in z.files, "в состоянии нет тени весов (рост без KID_EMA)"
w = {k: {"s": list(z[f"{src}.{k}"].shape), "d": base64.b64encode(z[f"{src}.{k}"].astype("<f4").tobytes()).decode()} for k in KEYS}
info = {"world": 2, "day": meta["day"], "stage": meta["stage"], "w": w}
if meta.get("order", "lsb") != "lsb" or meta.get("dreamfresh") or use_ema:
    info.update(order=meta.get("order", "lsb"), dreamfresh=meta.get("dreamfresh", 0), weights="ema" if use_ema else "raw")
json.dump(info, open(out, "w")); print("мозг мира 2, день", meta["day"], "| порядок", meta.get("order", "lsb"), "| веса", "тень" if use_ema else "сами")
