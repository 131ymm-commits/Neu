"""Сводка учебного дня школы Ноя (docs/school/README.md). Разработка, не опыт с вердиктом; числа — для журнала школы и ворот телефона.
python3 kid/school_read.py <состояние в начале дня> <состояние в конце дня> <журнал дня log.jsonl> [--json out.json] [--ref опора] [--prev сводка]
--ref — состояние мозга на телефоне (опора ворот второй редакции, README §8.1; по умолчанию — начало дня);
--prev — сводка прошлого учебного дня (для правила застоя, README §8.2).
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
Ворота телефона Г1–Г4 — правило школы, записанное до первого дня (README, §4); Г5 (сверка JS) и Г6 (раунд проверяющего) — вне сводки.
Вторая редакция ворот (README §8.1; поле gate_phone): опора — мозг на телефоне, худшая задача, угадывание по длинам, прежние предметы.
Смена предмета (README §8.2; поле switch) и причины открытия уроков (поле unlocks) — по тем же наборам и журналу дня."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import noah, subjects
K = noah.K
OLD, MM = list(range(24)), list(range(24, 29))
SUBJ_CODES = {k: list(range(subjects.first_code(k), subjects.first_code(k) + len(subjects.SUBJECTS[k - 1][1]))) for k in range(1, noah.SUBJ + 1)}
GATE = {"old10_drop": .02, "mm47_drop": .02, "self_max": .01, "new_over_guess": .2}  # README §4
GATE2 = {"old10_drop": .02, "old10_task_drop": .1, "mm47_drop": .02, "mm47_task_drop": .1, "self_max": .01, "cur_over_len": .2,
         "cur_task_over_len": .05, "prev_subj_drop": .02}  # README §8.1
SWITCH = {"mastery_min": .2, "stall_delta": .01}  # README §8.2


def sets(seed=16122026):
    """Свои наборы на каждую задачу: [(X, Y) по длинам 1–7], [(X, Y) по длинам 4–7], (X, Y) на 10 цифрах."""
    r = np.random.default_rng(seed); out = []
    for f in range(K.F):
        out.append(([K.batch(r, [f] * 100, nd=d) for d in range(1, 8)], [K.batch(r, [f] * 200, nd=d) for d in range(4, 8)], K.batch(r, [f] * 300, nd=10)))
    return out


def major(ys): ys = np.concatenate(ys); return float(np.bincount(ys, minlength=K.C).max() / len(ys))


def major_len(ys):
    """Угадывание по длинам (README §8.1): среднее по длинам доли самого частого ответа при этой длине."""
    return float(np.mean([np.bincount(y, minlength=K.C).max() / len(y) for y in ys]))


def per_task(net, S):
    res = []
    for s17, s47, (X10, Y10) in S:
        ok = conf = n = 0
        for X, Y in s17: _, P = net.fwd(X); ok += int((P.argmax(1) == Y).sum()); conf += float(P.max(1).sum()); n += len(Y)
        a17 = ok / n; ok47 = sum(int((net.fwd(X)[1].argmax(1) == Y).sum()) for X, Y in s47); n47 = sum(len(Y) for _, Y in s47)
        res.append({"acc17": a17, "self17": max(0., conf / n - a17), "acc47": ok47 / n47, "guess47": major([Y for _, Y in s47]),
                    "acc10": float((net.fwd(X10)[1].argmax(1) == Y10).mean()), "guess10": major([Y10]),
                    "self17s": conf / n - a17, "guess47_len": major_len([Y for _, Y in s47])})  # README §8.1: знаковый самообман, угадывание по длинам
    return res


def groups(per, stage):
    mean = lambda fs, key: float(np.mean([per[f][key] for f in fs]))
    g = {"old": {k: mean(OLD, k) for k in ("acc17", "acc10", "guess10", "self17")},
         "mm": {k: mean(MM, k) for k in ("acc47", "guess47", "acc10")}, "mm_no11": mean(MM[:-1], "acc47"),
         "self_open": mean(range(min(stage, K.F - 1) + 1), "self17")}
    g["self_open_s"] = mean(range(min(stage, K.F - 1) + 1), "self17s")
    for k, fs in SUBJ_CODES.items():
        g[f"subj{k}"] = {kk: mean(fs, kk) for kk in ("acc17", "acc47", "guess47", "acc10", "guess10")}
        g[f"subj{k}"]["over_guess47"] = float(np.mean([per[f]["acc47"] - per[f]["guess47"] for f in fs]))
        ov = [per[f]["acc47"] - per[f]["guess47_len"] for f in fs]
        g[f"subj{k}"]["over_len"] = float(np.mean(ov)); g[f"subj{k}"]["min_over_len"] = float(min(ov))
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


def gate_phone(r, b):
    """Вторая редакция ворот (README §8.1): r — опора (мозг на телефоне), b — конец дня. Средние, худшая задача, угадывание по длинам."""
    pr, pb = r["kid"]["per"], b["kid"]["per"]; gr, gb = r["kid"]["groups"], b["kid"]["groups"]; cur = max(SUBJ_CODES) if SUBJ_CODES else None
    wo = max(pr[f]["acc10"] - pb[f]["acc10"] for f in OLD); wm = max(pr[f]["acc47"] - pb[f]["acc47"] for f in MM)
    g = {"Г1 прежние 24 на 10 цифрах: среднее не ниже опоры больше чем на 0,02, ни одна задача — больше чем на 0,1":
             gb["old"]["acc10"] >= gr["old"]["acc10"] - GATE2["old10_drop"] and wo <= GATE2["old10_task_drop"],
         "Г2 матрицы на длинах 4–7: среднее не ниже опоры больше чем на 0,02, ни одна задача — больше чем на 0,1":
             gb["mm"]["acc47"] >= gr["mm"]["acc47"] - GATE2["mm47_drop"] and wm <= GATE2["mm47_task_drop"],
         "Г3 самообман на открытых задачах не больше 0,01": gb["self_open"] <= GATE2["self_max"],
         "Г4 текущий предмет: точность 4–7 выше угадывания по длинам — в среднем на 0,2, у каждой задачи на 0,05":
             cur is not None and gb[f"subj{cur}"]["over_len"] >= GATE2["cur_over_len"] and gb[f"subj{cur}"]["min_over_len"] >= GATE2["cur_task_over_len"],
         "Г4п прежние предметы школы: не ниже опоры больше чем на 0,02":
             all(gb[f"subj{k}"]["over_len"] >= gr[f"subj{k}"]["over_len"] - GATE2["prev_subj_drop"] for k in SUBJ_CODES if k != cur)}
    return {"checks": g, "pass": all(g.values()), "rule": GATE2, "worst_old10_drop": wo, "worst_mm47_drop": wm,
            "worst_old10_task": OLD[int(np.argmax([pr[f]["acc10"] - pb[f]["acc10"] for f in OLD]))], "self_open_signed": gb["self_open_s"]}


def switch(a, b, prev=None):
    """Смена предмета (README §8.2): освоение — минимум по задачам «точность 4–7 минус угадывание по длинам» ≥ 0,2; застой — рост среднего
    за день меньше 0,01 два учебных дня подряд (прошлый день — из сводки --prev того же предмета)."""
    if not SUBJ_CODES: return None
    cur = max(SUBJ_CODES); sa, sb = a["kid"]["groups"][f"subj{cur}"], b["kid"]["groups"][f"subj{cur}"]; d = sb["over_len"] - sa["over_len"]
    ps = (prev or {}).get("switch") or {}; stall_prev = ps.get("stall_today") if ps.get("subject") == cur else None
    mastery = sb["min_over_len"] >= SWITCH["mastery_min"]; stall = d < SWITCH["stall_delta"]
    return {"subject": cur, "min_over_len": sb["min_over_len"], "mean_over_len": sb["over_len"], "delta": d, "mastery": bool(mastery),
            "stall_today": bool(stall), "stall_prev": stall_prev, "switch": bool(mastery or (stall and stall_prev is True)), "rule": SWITCH}


def unlocks(log):
    """Открытия уроков за день с причиной: «освоение» (проверка учителя ≥ 0,9) или «срок» (15 дней на ступени)."""
    return [{"day": r["day"], "name": r["unlocked"], "from_stage": r["stage"], "acc": r["kid"]["per"][r["stage"]]["acc"], "days_on_stage": r["teacher"]["days"],
             "reason": "освоение" if r["kid"]["per"][r["stage"]]["acc"] >= K.MASTER else "срок"} for r in log if "unlocked" in r]


def summary(start, end, logp, ref=None, prev=None):
    S = sets(); a = measure(start, S); b = measure(end, S); r = measure(ref, S) if ref and ref != start else a
    log = [json.loads(x) for x in open(logp)]; codes = SUBJ_CODES[max(SUBJ_CODES)] if SUBJ_CODES else MM
    last = [r_["day"] for r_ in log if r_["stage"] == K.F - 1]
    return {"start": a, "end": b, "names": [n for n, _ in K.FAM], "subj_codes": {str(k): v for k, v in SUBJ_CODES.items()},
            "grows_today": [dict(day=r_["day"], **r_["grow_more"]) for r_ in log if "grow_more" in r_],
            "unlocked": [[r_["day"], r_["unlocked"]] for r_ in log if "unlocked" in r_], "days": [log[0]["day"], log[-1]["day"]] if log else None,
            "forgetting_last": {"kid": log[-1]["kid"]["forgetting"], "twin": log[-1]["twin"]["forgetting"]} if log else None,
            "curve": curve(log, codes), "gate": gate(a, b),
            "ref": {"path": ref or start, "day": r["day"], "H": r["H"]} if r is not a else {"path": start, "day": a["day"], "H": a["H"], "is_start": True},
            "ref_measure": r if r is not a else None, "gate_phone": gate_phone(r, b), "switch": switch(a, b, prev), "unlocks": unlocks(log),
            "last_stage": {"first_day": last[0] if last else None, "days": len(last)}}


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
    for u in o["unlocks"]: print(f"Открыт урок «{u['name']}» в день {u['day']}: {u['reason']} (проверка учителя {u['acc']:.3f}, дней на ступени {u['days_on_stage']})")
    ls = o["last_stage"]; print(f"Последняя ступень: с дня {ls['first_day']}, дней на ней {ls['days']}")
    sw = o["switch"]
    if sw: print(f"Смена предмета {sw['subject']} (README §8.2): минимум по задачам {sw['min_over_len']:.4f}, среднее {sw['mean_over_len']:.4f} (за день {sw['delta']:+.4f});"
                 f" освоение — {'да' if sw['mastery'] else 'нет'}, застой сегодня — {'да' if sw['stall_today'] else 'нет'}, вчера — {sw['stall_prev']}; менять — {'да' if sw['switch'] else 'нет'}")
    g2 = o["gate_phone"]; print(f"Ворота телефона, вторая редакция (README §8.1; опора — день {o['ref']['day']}, H {o['ref']['H']}):", "ПРОЙДЕНЫ" if g2["pass"] else "НЕ ПРОЙДЕНЫ")
    for k, v in g2["checks"].items(): print(f"  {'да ' if v else 'нет'} {k}")
    print(f"  худшая прежняя задача на 10 цифрах — «{N[g2['worst_old10_task']]}», потеря {g2['worst_old10_drop']:+.4f}; худшая матрица — потеря {g2['worst_mm47_drop']:+.4f};"
          f" самообман со знаком (без обрезки) {g2['self_open_signed']:+.4f}")


if __name__ == "__main__":
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    pv = arg("--prev"); o = summary(sys.argv[1], sys.argv[2], sys.argv[3], ref=arg("--ref"), prev=json.load(open(pv)) if pv else None)
    if arg("--json"): json.dump(o, open(arg("--json"), "w"), ensure_ascii=False, indent=1)  # json до печати: падение печати не теряет сводку (р1 № 15)
    show(o)
