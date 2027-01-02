"""NUMERO-01, сверка набора теста двумя способами: таблица NIST allascii.txt (CODATA 2022) и scipy.constants.
Пишет targets_test.json (значение, отн. неопределённость, расхождение источников). Статистику опыта не считает."""
import json, sys
from scipy import constants as C
NAMES = {"mup_muN": "proton mag. mom. to nuclear magneton ratio", "mun_muN": "neutron mag. mom. to nuclear magneton ratio",
 "ge_half": "electron g factor", "md_me": "deuteron-electron mass ratio", "mh_me": "helion-electron mass ratio",
 "ma_me": "alpha particle-electron mass ratio", "mt_me": "triton-electron mass ratio",
 "mud_muN": "deuteron mag. mom. to nuclear magneton ratio"}
nist = {}
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    for k, n in NAMES.items():
        if line.startswith(n + " "):
            parts = line[60:].split()
            v = float(line[60:85].replace(" ", "").replace("...", "")); u = line[85:110].replace(" ", "").replace("...", "")
            nist[k] = (v, None if u.startswith("(exact") else float(u))
out, bad = {}, 0
for k, n in NAMES.items():
    sv, _unit, su = C.physical_constants[n]
    nv, nu = nist[k]
    scale = 0.5 if k == "ge_half" else 1.0  # g_e/2; знак у mu_n и g_e — берём модуль
    val = abs(sv) * scale; rel = abs(su / sv)
    diff = abs(abs(nv) - abs(sv)) / abs(sv)
    ok = diff < 1e-12 and rel < 1e-6
    bad += not ok
    out[k] = {"name": n, "value": val, "u_rel": rel, "nist_scipy_rel_diff": diff, "ok": ok}
    print(k, val, rel, diff, "ok" if ok else "НЕ СОШЛОСЬ")
json.dump({"scipy_codata": C.physical_constants.__class__.__name__, "targets": out}, open(sys.argv[2], "w"), indent=1)
sys.exit(bad)
