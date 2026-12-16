"""REG32-01 р3, проверяющий: точечные вызовы table() снимка d4d2247e на построенных сводках (мимо summary), где README §5 и код могут расходиться.
python3 table_cases_r3.py <корень снимка с kid/>"""
import os, sys
ROOT = sys.argv[1]; sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
def mkS(sol=(), pairs=None):
    arms = {a: {"solves": a in sol, "seeds": list(range(90, 100)), "first090": [None] * 10, "still_growing": 0} for a in RD.ARMS}
    pr = {f"{x}−{y}": {"M1_only_first": 0, "M1_only_second": 0, "M2": [0., -.1, .1]} for x, y in RD.PAIRS}
    for k, v in (pairs or {}).items(): pr[k] = dict(pr[k], **v)
    return {"steps": 1000000, "arms": arms, "pairs": pr}
up = {"M2": [.05, .01, .09]}
cases = {
 "k и c без h: regshuf − base и reg − regshuf помогают, reg − base — нет (README: ни 2о, ни 2, ни 3, ни 2н)": dict(pairs={"regshuf−base": up, "reg−regshuf": up}),
 "λ: строка 4 при λ 0,3 и строка 2 при λ 1; reg1 − base3 сильнее reg − base по М1": dict(pairs={"regb−reg": up, "reg1−base3": {"M1_only_first": 4}, "reg1−regshuf1": up}),
 "строка 1 (base решает) и сильная добавка reg − base 5:0 по М1": dict(sol={"base"}, pairs={"reg−base": {"M1_only_first": 5}, "reg−regshuf": up}),
 "строка 1 при base3 и regb − reg помогает": dict(sol={"base3"}, pairs={"regb−reg": up}),
 "reg − base 4:1 по М1 и М2 ниже порога (было «помогает» до р2)": dict(pairs={"reg−base": {"M1_only_first": 4, "M1_only_second": 1}}),
 "строка 11: base2 − base, интервал М2 выше 0": dict(pairs={"base2−base": up}),
}
for nm, kw in cases.items():
    t = RD.table(mkS(**kw)); print(f"{nm}:\n   строки {t['rows']}; λ {t['lam']}; задания {t['jobs']}; машины {t['machines']}")
