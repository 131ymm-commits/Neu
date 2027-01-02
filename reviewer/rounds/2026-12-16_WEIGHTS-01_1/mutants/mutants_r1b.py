"""Второй заход проверяющего — против своего же дополнения test_wdiary_r1.py (и самопроверок автора): места, которые P1–P18 не трогали."""
M = [
("X01", "wdiary.py", '"m10": m10(s["kid"]["p"], s["twin"]["p"], perm, sign, IN)', '"m10": m10(s["kid"]["p"], s["twin"]["p"], perm, -sign, IN)', "run: М10 со знаками наоборот"),
("X02", "wdiary.py", "b = sorted({0, *[h for h in chainH if h <= H], H})", "b = sorted({0, *[h for h in chainH], H})", "блоки роста и за пределами H"),
("X03", "wdiary.py", '"has_F": "F" in s["kid"]', '"has_F": "F" in s["twin"]', "запись цепочки: has_F близнеца"),
("X04", "wdiary.py", '"sv_head": [float(x) for x in s[:5]]', '"sv_head": [float(x) for x in s[1:6]]', "голова σ со второго"),
("X05", "wdiary.py", '"ident_abs_rho_by_block": {f"{lo}-{hi - 1}": quant(np.abs(C[idx[lo:hi], idx[lo:hi]]))', '"ident_abs_rho_by_block": {f"{lo}-{hi - 1}": quant(C[idx[lo:hi], idx[lo:hi]])', "|ρ| тождественной пары без модуля"),
("X06", "wdiary.py", '"cka_all": cka(hA, Y), "cka_common"', '"cka_all": cka(hA, hB), "cka_common"', "М8: CKA контроля = CKA следующего дня"),
]
