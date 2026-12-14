"""Ной-малыш kid6 — новые уроки (умножение матриц) и рост мозга +H новых нейронов: сводка роста. Разработка, не опыт с вердиктом.
python3 kid/kid6_read.py <база: состояние kid5> <состояние kid6> [--json out.json]
Окружение — как у роста: KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul.
1. Рост мозга: день, H, max|ΔP| на зонде (функция сохранена).
2. Дни открытия новых уроков.
3. Прежние 24 задачи: точность на длинах 1–7, самообман, точность на 10 цифрах — база kid5 против конца роста.
4. Новые 5 задач: точность на настоящих длинах 4–7 (у коротких чисел матрицы почти из нулей; по 200 примеров на длину, как real47
   в kid/matmul2_read.py) и рядом — доля самого частого ответа того же набора (урок № 395). Малыш и близнец."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2

OLD, NEW = list(range(24)), list(range(24, 29))


def real47(net, seed=4747):
    r = np.random.default_rng(seed); out = {}
    for f in NEW:
        ok = n = 0; ys = []
        for T in range(4, 8):
            X, Y = kid2.batch(r, [f] * 200, nd=T); _, P = net.fwd(X); ok += int((P.argmax(1) == Y).sum()); n += len(Y); ys += Y.tolist()
        out[kid2.FAM[f][0]] = {"acc": ok / n, "major": int(np.bincount(ys, minlength=kid2.C).max()) / n}
    return out


def measure(path, tests):
    nets, meta = kid2.load(path); res = {"day": meta["day"], "stage": meta["stage"], "H": int(kid2.H)}
    for who in ("kid", "twin"):
        ev = kid2.evaluate(nets[who], tests); m = lambda key, fs: float(np.mean([ev[f][key] for f in fs]))
        res[who] = {"old_acc": m("acc", OLD), "old_self": m("self", OLD), "old_ood10": m("ood", OLD),
                    "new_acc17": [ev[f]["acc"] for f in NEW], "new_ood10": [ev[f]["ood"] for f in NEW], "new47": real47(nets[who])}
    return res


def summary(base, st):
    assert kid2.F == 29, "нужен KID_TASKS=matmul"
    tests = kid2.make_tests(); out = {"база kid5": measure(base, tests), "kid6": measure(st, tests)}
    L = [json.loads(line) for line in open(os.path.join(st, "log.jsonl"))]
    out["grow"] = [dict(day=r["day"], **r["grow"]) for r in L if "grow" in r]
    out["unlocked"] = [[r["day"], r["unlocked"]] for r in L if "unlocked" in r]
    out["last_log"] = {"day": L[-1]["day"], "forgetting_kid": L[-1]["kid"]["forgetting"], "forgetting_twin": L[-1]["twin"]["forgetting"]}
    return out


def show(o):
    b, k = o["база kid5"], o["kid6"]
    print(f"База kid5: день {b['day']}, H {b['H']}. Конец роста kid6: день {k['day']}, урок {k['stage']}, H {k['H']}.")
    print("1. Рост мозга:", "; ".join(f"день {g['day']}: малыш H {g['kid']['H']}, max|ΔP| {g['kid']['maxdP']:.1e}; близнец H {g['twin']['H']}, max|ΔP| {g['twin']['maxdP']:.1e}" for g in o["grow"]) or "не было")
    print("2. Открыты уроки:", "; ".join(f"день {d} — «{n}»" for d, n in o["unlocked"]) or "нет")
    print("3. Прежние 24 задачи (база → конец): точность 1–7, самообман, 10 цифр")
    for who in ("kid", "twin"):
        x, y = b[who], k[who]
        print(f"  {'малыш' if who == 'kid' else 'близнец'}: {x['old_acc']:.3f} → {y['old_acc']:.3f}; {x['old_self']:.3f} → {y['old_self']:.3f}; {x['old_ood10']:.3f} → {y['old_ood10']:.3f}")
    print(f"  забывание в последний день (лучшее − нынешнее, по открытым): малыш {o['last_log']['forgetting_kid']:.3f}, близнец {o['last_log']['forgetting_twin']:.3f}")
    print("4. Новые уроки: точность на настоящих длинах 4–7 (база → конец; в скобках — доля самого частого ответа), 1–7 и 10 цифр в конце")
    for who in ("kid", "twin"):
        print(f"  {'малыш' if who == 'kid' else 'близнец'}:")
        for i, f in enumerate(NEW):
            nm = kid2.FAM[f][0]; x, y = b[who]["new47"][nm], k[who]["new47"][nm]
            print(f"    {nm}: {x['acc']:.3f} → {y['acc']:.3f} ({y['major']:.3f}); 1–7 {k[who]['new_acc17'][i]:.3f}, 10 цифр {k[who]['new_ood10'][i]:.3f}")
        print(f"    среднее по 5 (R): {np.mean([b[who]['new47'][kid2.FAM[f][0]]['acc'] for f in NEW]):.3f} → {np.mean([k[who]['new47'][kid2.FAM[f][0]]['acc'] for f in NEW]):.3f}")


if __name__ == "__main__":
    o = summary(sys.argv[1], sys.argv[2]); show(o)
    if "--json" in sys.argv: json.dump(o, open(sys.argv[sys.argv.index("--json") + 1], "w"), ensure_ascii=False, indent=1)
