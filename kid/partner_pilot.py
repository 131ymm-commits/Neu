"""SOCIAL-3, сводка пилота (сид 12, вне 0–11): динамика детства и новых уроков по ветвям, время шага. Только отладка цепочки:
форму кривой и выбор по одному сиду не выводить (CLAUDE.md, «Пилот и мощность»). python3 kid/partner_pilot.py <папка>"""
import glob, json, os, sys
import numpy as np
m = lambda x: float(np.mean(x))
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*_s12.json"))):
    d = json.load(open(f)); c = d["curve"]; ch = d["child"]; last = c[-1]
    bad = any(not np.isfinite(m(x[k])) for x in c for k in x if isinstance(x[k], list))
    print(f'{d["arm"]:12s} параметров {d["params"]:6d}  всего {last["sec"] / 60:6.1f} мин' + ("  NaN!" if bad else ""))
    if ch: print("  детство, старые 1–7: " + " ".join(f'{m(x["old_in"]):.3f}' for x in ch) + f'  | 10 цифр {m(ch[-1]["old_ood"]):.3f}')
    print("  новые 1–7 по точкам: " + " ".join(f'{m(x["new_in"]):.3f}' for x in c))
    print("  старые 1–7 по точкам: " + " ".join(f'{m(x["old_in"]):.3f}' for x in c))
    print("  последняя точка: " + ", ".join(f"{k} {m(v):.3f}" for k, v in last.items() if isinstance(v, list)))
    print("  по задачам (новые 1–7): " + ", ".join(f"{n} {x:.3f}" for n, x in zip(d["new"], last["new_in"])))
