"""Сводка учебного дня школы Ноя (docs/school/README.md). Разработка, не опыт с вердиктом; числа — для журнала школы и ворот телефона.
python3 kid/school_read.py <состояние в начале дня> <состояние в конце дня> <журнал дня log.jsonl> [--json out.json]
Окружение — как у учебного дня (KID_* и NOAH_SUBJ, NOAH_GROWS): набор задач берётся из kid/noah.py.

Меры — на своих свежих наборах (зерно 16122026), не на проверке kid2.make_tests: по ней учитель выбирает задачи дня и открывает уроки
(урок № 393: отбор и мера — разные выборки). Для каждой задачи:
- acc17 и self17 — длины 1–7, по 100 на длину; самообман = средняя уверенность − точность (как kid2.evaluate);
- acc47 и guess47 — настоящие длины 4–7, по 200 на длину (у коротких чисел матрицы и места почти из нулей — урок MATMUL-2), и доля
  самого частого ответа того же набора (урок № 395);
- acc10 и guess10 — 10 цифр, 300 примеров, и доля самого частого ответа.
Группы: прежние 24 (коды 0–23), матрицы (24–28), предметы школы (по kid/subjects.py). Малыш — сырые веса (их получает телефон);
близнец (контроль без эмоций и сна) — для описания.
Ход дня — по журналу: точность задач нового предмета (проверка учителя, длины 1–7) в точках 0, 1/12, 1/4, 1/2 и в конце дня,
и прежние 24 на 10 цифрах там же (правило «смотреть динамику по шагам»).
Ворота телефона Г1–Г4 — правило школы, записанное до первого дня (README, §4); Г5 (сверка JS) и Г6 (раунд проверяющего) — вне сводки."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import noah, subjects
K = noah.K
OLD, MM = list(range(24)), list(range(24, 29))
SUBJ_CODES = {k: list(range(subjects.first_code(k), subjects.first_code(k) + len(subjects.SUBJECTS[k - 1][1]))) for k in range(1, noah.SUBJ + 1)}
GATE = {"old10_drop": .02, "mm47_drop": .02, "self_max": .01, "new_over_guess": .2}  # README §4


def sets(seed=16122026):
    """Свои наборы на каждую задачу: [(X, Y) по длинам 1–7], [(X, Y) по длинам 4–7], (X, Y) на 10 цифрах."""
    r = np.random.default_rng(seed); out = []
    for f in range(K.F):
        out.append(([K.batch(r, [f] * 100, nd=d) for d in range(1, 8)], [K.batch(r, [f] * 200, nd=d) for d in range(4, 8)], K.batch(r, [f] * 300, nd=10)))
    return out


def major(ys): ys = np.concatenate(ys); return float(np.bincount(ys, minlength=K.C).max() / len(ys))


def per_task(net, S):
    res = []
    for s17, s47, (X10, Y10) in S:
        ok = conf = n = 0
        for X, Y in s17: _, P = net.fwd(X); ok += int((P.argmax(1) == Y).sum()); conf += float(P.max(1).sum()); n += len(Y)
        a17 = ok / n; ok47 = sum(int((net.fwd(X)[1].argmax(1) == Y).sum()) for X, Y in s47); n47 = sum(len(Y) for _, Y in s47)
        res.append({"acc17": a17, "self17": max(0., conf / n - a17), "acc47": ok47 / n47, "guess47": major([Y for _, Y in s47]),
                    "acc10": float((net.fwd(X10)[1].argmax(1) == Y10).mean()), "guess10": major([Y10])})
    return res


def groups(per, stage):
    mean = lambda fs, key: float(np.mean([per[f][key] for f in fs]))
    g = {"old": {k: mean(OLD, k) for k in ("acc17", "acc10", "guess10", "self17")},
         "mm": {k: mean(MM, k) for k in ("acc47", "guess47", "acc10")}, "mm_no11": mean(MM[:-1], "acc47"),
         "self_open": mean(range(min(stage, K.F - 1) + 1), "self17")}
    for k, fs in SUBJ_CODES.items():
        g[f"subj{k}"] = {kk: mean(fs, kk) for kk in ("acc17", "acc47", "guess47", "acc10", "guess10")}
        g[f"subj{k}"]["over_guess47"] = float(np.mean([per[f]["acc47"] - per[f]["guess47"] for f in fs]))
    return g


def measure(path, S):
    nets, meta = K.load(path)  # H — из состояния; мерить сразу после загрузки (у начала и конца дня H может быть разным)
    res = {"day": meta["day"], "stage": meta["stage"], "H": int(K.H), "subj": meta.get("subj", 0), "grows": meta.get("grows", {})}
    for who in ("kid", "twin"):
        per = per_task(nets[who], S); res[who] = {"per": per, "groups": groups(per, meta["stage"])}
    return res


def curve(log, codes):
    """Ход дня по журналу (проверка учителя kid2.make_tests): точность задач codes на длинах 1–7 и прежние 24 на 10 цифрах."""
    n = len(log); pts = sorted({0, n // 12, n // 4, n // 2, n - 1}) if n else []
    return [{"day": log[i]["day"], "stage": log[i]["stage"], "new_acc17": [log[i]["kid"]["per"][f]["acc"] if f < len(log[i]["kid"]["per"]) else None for f in codes],
             "old_ood10": float(np.mean([log[i]["kid"]["per"][f]["ood"] for f in OLD])), "ignorance": log[i]["kid"]["ignorance"],
             "self_deception": log[i]["kid"]["self_deception"]} for i in pts]


def gate(a, b):
    """Г1–Г4 по малышу: a — начало дня, b — конец."""
    ga, gb = a["kid"]["groups"], b["kid"]["groups"]; last = max(SUBJ_CODES) if SUBJ_CODES else None
    g = {"Г1 прежние 24 на 10 цифрах не хуже начала больше чем на 0,02": gb["old"]["acc10"] >= ga["old"]["acc10"] - GATE["old10_drop"],
         "Г2 матрицы на длинах 4–7 не хуже начала больше чем на 0,02": gb["mm"]["acc47"] >= ga["mm"]["acc47"] - GATE["mm47_drop"],
         "Г3 самообман на открытых задачах не больше 0,01": gb["self_open"] <= GATE["self_max"],
         "Г4 новый предмет: точность на длинах 4–7 выше угадывания в среднем на 0,2": last is not None and gb[f"subj{last}"]["over_guess47"] >= GATE["new_over_guess"]}
    return {"checks": g, "pass": all(g.values()), "rule": GATE}


def summary(start, end, logp):
    S = sets(); a = measure(start, S); b = measure(end, S); log = [json.loads(x) for x in open(logp)]
    codes = SUBJ_CODES[max(SUBJ_CODES)] if SUBJ_CODES else MM
    return {"start": a, "end": b, "names": [n for n, _ in K.FAM], "subj_codes": {str(k): v for k, v in SUBJ_CODES.items()},
            "grows_today": [dict(day=r["day"], **r["grow_more"]) for r in log if "grow_more" in r],
            "unlocked": [[r["day"], r["unlocked"]] for r in log if "unlocked" in r], "days": [log[0]["day"], log[-1]["day"]] if log else None,
            "forgetting_last": {"kid": log[-1]["kid"]["forgetting"], "twin": log[-1]["twin"]["forgetting"]} if log else None,
            "curve": curve(log, codes), "gate": gate(a, b)}


def show(o):
    a, b = o["start"], o["end"]; N = o["names"]
    print(f"Учебный день: дни жизни {o['days'][0]}–{o['days'][1]}; начало — день {a['day']}, H {a['H']}; конец — день {b['day']}, урок {b['stage']} «{N[b['stage']]}», H {b['H']}.")
    print("Рост сегодня:", "; ".join(f"день {g['day']}: малыш H {g['kid']['H']} (max|ΔP| {g['kid']['maxdP']:.1e}), близнец H {g['twin']['H']}" for g in o["grows_today"]) or "не было")
    print("Открыты уроки:", "; ".join(f"день {d} — «{n}»" for d, n in o["unlocked"]) or "нет")
    for who, nm in (("kid", "Малыш"), ("twin", "Близнец (контроль)")):
        x, y = a[who]["groups"], b[who]["groups"]
        print(f"{nm}: прежние 24 — 1–7 {x['old']['acc17']:.4f} → {y['old']['acc17']:.4f}; 10 цифр {x['old']['acc10']:.4f} → {y['old']['acc10']:.4f} (угадывание {y['old']['guess10']:.4f});"
              f" матрицы 4–7 {x['mm']['acc47']:.4f} → {y['mm']['acc47']:.4f} (угадывание {y['mm']['guess47']:.4f}; без [1][1] {y['mm_no11']:.4f});"
              f" самообман на открытых {x['self_open']:.4f} → {y['self_open']:.4f}")
        for k in o["subj_codes"]:
            s0, s1 = x[f"subj{k}"], y[f"subj{k}"]
            print(f"  предмет {k}: 4–7 {s0['acc47']:.4f} → {s1['acc47']:.4f} (угадывание {s1['guess47']:.4f}; выше угадывания {s1['over_guess47']:.4f}); 10 цифр {s1['acc10']:.4f} (угадывание {s1['guess10']:.4f})")
    for k, fs in o["subj_codes"].items():
        print(f"Предмет {k} по задачам (малыш, конец дня: 4–7 / угадывание; 10 цифр / угадывание; 1–7):")
        for f in fs:
            p = b["kid"]["per"][f]; print(f"  {f} «{N[f]}»: {p['acc47']:.3f} / {p['guess47']:.3f}; {p['acc10']:.3f} / {p['guess10']:.3f}; {p['acc17']:.3f}")
    print("Ход дня (проверка учителя): день — точность задач нового предмета на 1–7; прежние 24 на 10 цифрах; незнание; самообман")
    for c in o["curve"]:
        print(f"  {c['day']}: " + " ".join("—" if v is None else f"{v:.2f}" for v in c["new_acc17"]) + f"; {c['old_ood10']:.4f}; {c['ignorance']:.4f}; {c['self_deception']:.4f}")
    print(f"Забывание в последний день (лучшее − нынешнее; смещено вверх колебаниями): малыш {o['forgetting_last']['kid']:.4f}, близнец {o['forgetting_last']['twin']:.4f}")
    g = o["gate"]; print("Ворота телефона:", "ПРОЙДЕНЫ" if g["pass"] else "НЕ ПРОЙДЕНЫ")
    for k, v in g["checks"].items(): print(f"  {'да ' if v else 'нет'} {k}")


if __name__ == "__main__":
    o = summary(sys.argv[1], sys.argv[2], sys.argv[3]); show(o)
    if "--json" in sys.argv: json.dump(o, open(sys.argv[sys.argv.index("--json") + 1], "w"), ensure_ascii=False, indent=1)
