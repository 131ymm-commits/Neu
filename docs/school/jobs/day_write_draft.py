"""Журнал (итог дня 9, без «Что видно» и плана дня 10) и исходы Ш9 в калибровку — числа из summary.json дня 9.
Аргументы: DAYDIR OUT_JOURNAL CAL_PATH (на заглушке — копии)."""
import json, subprocess, sys, re
D, OUTJ, P = sys.argv[1], sys.argv[2], sys.argv[3]
T = subprocess.run(["date", "-u", "+%H:%M"], capture_output=True, text=True).stdout.strip()
s = json.load(open(f"{D}/summary.json")); E_, S_ = s["end"], s["start"]; per, per0, tw = E_["kid"]["per"], S_["kid"]["per"], E_["twin"]["per"]; nm = s["names"]
per = {int(k): v for k, v in per.items()} if isinstance(per, dict) else per
per0 = {int(k): v for k, v in per0.items()} if isinstance(per0, dict) else per0
tw = {int(k): v for k, v in tw.items()} if isinstance(tw, dict) else tw
nm = {int(k): v for k, v in nm.items()} if isinstance(nm, dict) else nm
f = lambda x: f"{x:.4f}".replace(".", ",").replace("-", "−")
G = lambda X, gr, k, who="kid": X[who]["groups"][gr][k]
g = s["gate_phone"]; sw = s["switch"]; cv = s["curve"]; em = E_["kid_ema"]["groups"]; fr = g["fresh_over_len"]; ch = g["checks"]
def gate(p):
    ks = [k for k in ch if k.startswith(p + " ")]; assert len(ks) == 1, (p, list(ch)); return bool(ch[ks[0]])
yn = lambda b: "да" if b else "нет"
ov = lambda t, P_=per: P_[t]["acc47"] - P_[t]["guess47_len"]
days_txt = open(f"{D}/days.txt", encoding="utf-8").read().strip()
m = re.match(r"дней жизни (\d+) из (\d+)", days_txt); nd, nmax = int(m.group(1)), int(m.group(2))
un = s["unlocks"]; grows = s["grows_today"]
so_e, so_s = E_["kid"]["groups"]["self_open"], S_["kid"]["groups"]["self_open"]
assert gate("Г3") == (so_e <= 0.01), (gate("Г3"), so_e)
J = f"""
### Итог дня 9 (разобран 17.12.2026, {T} UTC по date)

Числа — `{D}/summary.json` (выписаны скриптом из json); ход дня — поле `curve` той же сводки.

- {days_txt} (`days.txt`); дни жизни {s['days'][0]}–{s['days'][1]}.
- Рост сегодня: {'нет' if not grows else '; '.join(f"день {x['day']}, H {x['kid']['H']}" for x in grows)}.
- Уроки: {'; '.join(f"день {u['day']} — после урока {u['from_stage']} ({u['reason']}, проверка учителя {f(u['acc'])}, {u['days_on_stage']} дн.)" for u in un) if un else 'новых уроков нет'}.

| Малыш | Начало дня 9 | Конец дня 9 | Угадывание |
|---|---|---|---|
| Предмет 3, длины 4–7, среднее 5 задач | {f(G(S_,'subj3','acc47'))} | {f(G(E_,'subj3','acc47'))} | {f(G(E_,'subj3','guess47'))} (слитое) |
| Предмет 3, выше угадывания по длинам, среднее / минимум | {f(G(S_,'subj3','over_len'))} / {f(G(S_,'subj3','min_over_len'))} | {f(G(E_,'subj3','over_len'))} / {f(G(E_,'subj3','min_over_len'))} | — |
| Предмет 1, выше угадывания по длинам, среднее | {f(G(S_,'subj1','over_len'))} | {f(G(E_,'subj1','over_len'))} | — |
| Предмет 2, выше угадывания по длинам, среднее | {f(G(S_,'subj2','over_len'))} | {f(G(E_,'subj2','over_len'))} | — |
| Прежние 24, 10 цифр | {f(G(S_,'old','acc10'))} | {f(G(E_,'old','acc10'))} | {f(G(E_,'old','guess10'))} |
| Матрицы, длины 4–7 | {f(G(S_,'mm','acc47'))} | {f(G(E_,'mm','acc47'))} | {f(G(E_,'mm','guess47'))} |
| Самообман на открытых задачах | {f(so_s)} | {f(so_e)} | — |

Предмет 3 по задачам, конец дня: выше угадывания по длинам 4–7 (малыш / близнец); 10 цифр / угадывание; самообман на 1–7.
""" + "".join(f"- {t} «{nm[t]}»: {f(ov(t))} / {f(ov(t, tw))}; {f(per[t]['acc10'])} / {f(per[t]['guess10'])}; {f(per[t]['self17'])}.\n" for t in range(41, 46)) + f"""- Свежие наборы, выше угадывания по длинам: среднее {f(fr['mean'])}, худшая {f(fr['min'])}.

Ход дня по проверке учителя (длины 1–7; точки {', '.join(str(c['day']) for c in cv)}):
""" + "".join(f"- {nm[41 + j]}: {' → '.join(f(c['new_acc17'][j]) for c in cv)};\n" for j in range(5)) + f"""- прежние 24 на 10 цифрах: {' → '.join(f(c['old_ood10']) for c in cv)}; незнание: {' → '.join(f(c['ignorance']) for c in cv)}; самообман: {' → '.join(f(c['self_deception']) for c in cv)}.

**Ворота второй редакции** (§8.1; опора — мозг дня 4, H 210) — {'пройдены' if g['pass'] else 'не пройдены'}:
- Г1 — {yn(gate('Г1'))}: худшая потеря задачи против опоры — «{nm[g['worst_old10_task']]}», {f(g['worst_old10_drop'])} (предел 0,1).
- Г2 — {yn(gate('Г2'))}: худшая потеря {f(g['worst_mm47_drop'])} (предел 0,1); матрицы на 4–7 по задачам {', '.join(f"{f(per0[t]['acc47'])} → {f(per[t]['acc47'])}" for t in range(24, 29))}.
- Г3 — {yn(gate('Г3'))}: {f(so_e)} (предел 0,01); со знаком {f(g['self_open_signed'])}.
- Г4 — {yn(gate('Г4'))}: минимум над угадыванием {f(sw['min_over_len'])} (на свежих {f(sw['fresh_min_over_len'])}; порог 0,05).
- Г4п — {yn(gate('Г4п'))}: худшая задача предмета 1 потеряла {f(g['prev_subj_task_drop']['1'])}, предмета 2 — {f(g['prev_subj_task_drop']['2'])} (предел 0,1).

**Смена предмета (§8.2): {'да' if sw['switch'] else 'нет'}.** Среднее над угадыванием за день {'+' if sw['delta'] >= 0 else ''}{f(sw['delta'])} (порог застоя {f(sw['stall_threshold'])}); застой сегодня — {yn(sw['stall_today'])}, вчера — {sw['stall_prev']}; освоение — {yn(sw['mastery'])} (минимум {f(sw['min_over_len'])}, порог 0,2).

**Близнец** (контроль без эмоций и сна, описательно): предмет 3 над угадыванием {f(G(S_,'subj3','over_len','twin'))} → {f(G(E_,'subj3','over_len','twin'))}; прежние 24 на 10 цифрах {f(G(S_,'old','acc10','twin'))} → {f(G(E_,'old','acc10','twin'))}; матрицы 4–7 {f(G(S_,'mm','acc47','twin'))} → {f(G(E_,'mm','acc47','twin'))}.

**Тень весов** (EMA 0,999; описательно): прежние 24 на 10 цифрах {f(em['old']['acc10'])} (сырые {f(G(E_,'old','acc10'))}), матрицы 4–7 {f(em['mm']['acc47'])} ({f(G(E_,'mm','acc47'))}), самообман {f(em['self_open'])} ({f(so_e)}), предмет 3 над угадыванием {f(em['subj3']['over_len'])} ({f(G(E_,'subj3','over_len'))}).
"""
O = {1: (int(gate("Г4")), f"Г4 — {yn(gate('Г4'))}: минимум {f(sw['min_over_len'])}"),
     2: (int(G(E_, 'subj3', 'over_len') >= .55), f"end.kid.groups.subj3.over_len {f(G(E_,'subj3','over_len'))}"),
     3: (int(ov(44) >= .05), f"per[44]: {f(ov(44))}"),
     4: (int(ov(45) >= .05), f"per[45]: {f(ov(45))}"),
     5: (int(gate("Г1")), f"Г1 — {yn(gate('Г1'))}: худшая потеря {f(g['worst_old10_drop'])}"),
     6: (int(gate("Г2")), f"Г2 — {yn(gate('Г2'))}: худшая потеря {f(g['worst_mm47_drop'])}"),
     7: (int(so_e <= .01), f"самообман на открытых {f(so_e)}"),
     8: (int(gate("Г4п")), f"Г4п — {yn(gate('Г4п'))}: {f(g['prev_subj_task_drop']['1'])} / {f(g['prev_subj_task_drop']['2'])}"),
     9: (int(bool(sw["stall_today"])), f"switch.stall_today — {yn(sw['stall_today'])}"),
     10: (int(nd == nmax == 450), f"days.txt: {nd} из {nmax}"),
     11: (int(G(E_, 'mm', 'acc47') >= G(S_, 'mm', 'acc47')), f"mm.acc47 {f(G(S_,'mm','acc47'))} → {f(G(E_,'mm','acc47'))}"),
     12: (int(G(E_, 'subj3', 'over_len', 'twin') < G(E_, 'subj3', 'over_len')), f"близнец {f(G(E_,'subj3','over_len','twin'))}, малыш {f(G(E_,'subj3','over_len'))}")}
L = open(P, encoding="utf-8").read().split("\n")
probs = {}
for k, (o, note) in O.items():
    idx = [i for i, l in enumerate(L) if f"'Ш9-{k} школа" in l]; assert len(idx) == 1, k
    l = L[idx[0]]; assert l.endswith("None, ''),"), l[-30:]; L[idx[0]] = l[: -len("None, ''),")] + f"{o}, '{note}'),"
    probs[k] = float(re.search(r"'вероятность', ([0-9.]+), ", l).group(1))
hit = [k for k in O if O[k][0] == 1]; br = sum((probs[k] - O[k][0]) ** 2 for k in O) / len(O)
J += f"\n**Ожидания Ш9: сбылись {len(hit)} из 12** ({', '.join(f'Ш9-{k}' for k in hit)}). Брайер дня {br:.4f}".replace(".", ",") + f", средняя вероятность {sum(probs.values()) / 12:.3f}".replace(".", ",") + f" при доле сбывшихся {len(hit) / 12:.3f}".replace(".", ",") + ".\n"
open(OUTJ, "a", encoding="utf-8").write(J)
open(P, "w", encoding="utf-8").write("\n".join(L)); print("время", T, "сбылись", hit, "Брайер", round(br, 4))
for k in O: print(k, O[k])
