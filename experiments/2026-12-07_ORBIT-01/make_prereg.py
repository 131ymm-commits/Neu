#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: собирает PREREG-ORBIT-01.md. Текст — отсюда; числа — из json раннеров (пилоты, мощность, сухие прогоны)
и из замороженных файлов теста, чтобы числа предрегистрации не набирались руками.

Запуск: python3 make_prereg.py [--draft]
--draft: раздел о совете помечается «заседание ещё не прошло» (черновик для трёх линз). Без него нужен
council_lenses.json (итог заседания и разбор каждого «нужно»), иначе код выхода 1.
Перед записью скрипт сам сверяет: params_test.json побайтно равен выводу задания разбора пилота Б; конфигурация теста
стоит на сидах теста и на бюджете пилота; суммы frozen.json равны файлам; правило «пол и потолок» выполнено.
"""
import hashlib
import json
import math
import os
import subprocess
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(H))
sys.path.insert(0, H)
import pilot_history  # noqa: E402

DRAFT = "--draft" in sys.argv
STAGE_B = "orbit01_pilotB_g250_an"
DRY_CORE = "orbit01_dry2"
DRY_TEST = "orbit01_dry_test5"
REG_DATE = time.strftime("%d.%m.%Y", time.gmtime())   # день сборки текста регистрации, UTC
DRY_TEST_FAILED = "orbit01_dry_test4"   # не прошёл сверку с архивом: ложное расхождение пересчёта на полушаге округления
FIRST_TEST_SEED = 100000
PARTS = 20


def J(*p):
    return json.load(open(os.path.join(*p), encoding="utf-8"))


def G(*p):
    return J(ROOT, "gha_out", *p)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def n(x, d=3):
    """Число по-русски: запятая, знак минус; хвостовые нули убраны."""
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "да" if x else "нет"
    if isinstance(x, int):
        return str(x).replace("-", "−")
    s = "%.*f" % (d, x)
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s in ("-0", ""):
        s = "0"
    return s.replace(".", ",").replace("-", "−")


def g(x):
    return ("%g" % x).replace(".", ",").replace("-", "−")


def lam_name(lam):
    return {0.0625: "1/16", 0.25: "1/4", 0.5: "1/2", 1.0: "1", 2.0: "2", 4.0: "4", 16.0: "16"}[float(lam)]


CH = J(H, "chosen_pilotA_g250.json")
CFG = J(H, "config_test.json")
PLAN = J(H, "plan_test.json")
PT = J(H, "params_test.json")
FR = J(H, "frozen.json")
BETS = J(H, "bets.json")
THR = G(STAGE_B, "threshold.json")
PB = G(STAGE_B, "pilotB.json")
PW = G(STAGE_B, "power.json")
CORE = G(DRY_CORE, "checks.json")
DA = G(DRY_TEST, "checks_analysis.json")
DC = G(DRY_TEST, "checks_test_chain.json")
HIST = pilot_history.history()
LENS = J(H, "council_lenses.json") if os.path.exists(os.path.join(H, "council_lenses.json")) else None

# ---------- сверки до записи: любое расхождение останавливает сборку
problems = []
if sha(os.path.join(H, "params_test.json")) != sha(os.path.join(ROOT, "gha_out", STAGE_B, "params_test.json")):
    problems.append("params_test.json не равен выводу задания разбора пилота Б")
if PT.get("power_stub") or PW.get("stub"):
    problems.append("мощность посчитана на заглушке")
if PW.get("checks_failed"):
    problems.append("в расчёте мощности не прошли проверки: %s" % PW["checks_failed"])
N = PT["n_seeds"]
if CFG["seeds"] != [FIRST_TEST_SEED, N]:
    problems.append("config_test.json: сиды %s, а по правилу %s" % (CFG["seeds"], [FIRST_TEST_SEED, N]))
if CFG["common"] != CH["common"] or CFG["stage"] != "test":
    problems.append("config_test.json: бюджет или имя этапа не те")
if J(H, "config_pilotB_g250.json")["common"] != CFG["common"]:
    problems.append("бюджет теста не равен бюджету пилота Б")
hp_test = {c["cond"]: (c["hp"][0]["sigma"], c["hp"][0]["alpha"]) for c in CFG["conditions"]}
hp_pilot = {c["cond"]: (c["hp"][0]["sigma"], c["hp"][0]["alpha"]) for c in J(H, "config_pilotB_g250.json")["conditions"]}
if hp_test != hp_pilot:
    problems.append("настройки условий теста не равны настройкам пилота Б")
import make_plan  # noqa: E402
if json.dumps(make_plan.build(CFG), sort_keys=True) != json.dumps(PLAN, sort_keys=True):
    problems.append("plan_test.json не равен плану, построенному из config_test.json")
fc = subprocess.run([sys.executable, os.path.join(H, "make_frozen.py"), os.path.join(H, "frozen.json"), "--check"],
                    cwd=ROOT, capture_output=True, text=True)
if fc.returncode != 0:
    problems.append("frozen.json не совпал с файлами: " + fc.stdout.strip()[:300])
for name, d in (("ядро", CORE), ("разбор", DA), ("обвязка теста", DC)):
    if d["checks_failed"]:
        problems.append("сухой прогон (%s): не прошли %s" % (name, d["checks_failed"]))
cur = HIST[-1]
if not cur["have_b"] or cur["generations"] != CFG["common"]["generations"]:
    problems.append("нет разбора пилота Б на бюджете теста")
elif cur["rule"] != "в пределах":
    problems.append("правило «пол и потолок»: %s — тест не ставится" % cur["rule"])
if THR["T"] != PT["T"]:
    problems.append("порог в params_test.json не равен порогу пилота Б")

# сухой прогон: три шага с кодом 0; сверка с архивом пилота Б — байт в байт; мутанты новых ключей пересчёта — все с кодом 1
dry_steps = open(os.path.join(ROOT, "gha_out", DRY_TEST, "steps.txt"), encoding="utf-8").read().splitlines()
if len(dry_steps) != 3 or not all("код 0" in x for x in dry_steps):
    problems.append("сухой прогон %s: шаги %s" % (DRY_TEST, dry_steps))
arc_log = open(os.path.join(ROOT, "gha_out", DRY_TEST, "archive_check.log"), encoding="utf-8").read()
for f in ("threshold.json", "pilotB.json", "pilotB.md"):
    if (f + ": байт в байт равен архиву") not in arc_log:
        problems.append("сверка с архивом: %s не равен архиву" % f)
if "пересчёт вторым способом на частях пилота Б: код 0" not in arc_log or "пересчёт против разбора со сдвинутым порогом: код 1" not in arc_log:
    problems.append("сверка с архивом: пересчёт на частях пилота Б не сошёлся или не ловит сдвинутый порог")
for line in ("чтение исхода на разборе пилота Б: код 0", "чувствительность к одному сиду на частях пилота Б, без сида 9500: код 0"):
    if line not in arc_log:
        problems.append("сверка с архивом: нет строки «%s»" % line)
ARC_RC = G(DRY_TEST, "recheck_pilotB.json")
if ARC_RC["mismatches"]:
    problems.append("пересчёт на частях пилота Б: расхождения %s" % ARC_RC["mismatches"][:3])
MUT_NEW = DA["recheck"].get("new_keys_mutants", {}) if isinstance(DA["recheck"], dict) else {}
if not MUT_NEW or any(v != 1 for v in MUT_NEW.values()):
    problems.append("мутанты новых ключей пересчёта: %s" % MUT_NEW)
# медиана на полушаге округления (проверка А29): новый допуск согласен, прежний отвечает «нет», сдвиг на два шага пойман
HS = DA["recheck"].get("half_step", {}) if isinstance(DA["recheck"], dict) else {}
_end = [x for x in open(os.path.join(ROOT, "gha_out", DRY_TEST, "machine.txt"), encoding="utf-8").read().splitlines() if x.startswith("конец: ")]
DRY_END = "%s.%s.%s, %s" % (_end[0][15:17], _end[0][12:14], _end[0][7:11], _end[0][18:23]) if len(_end) == 1 else None
if DRY_END is None:
    problems.append("в machine.txt сухого прогона нет строки «конец»")
_head = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%s"], capture_output=True, text=True).stdout.strip()
if not DRAFT and _head != "Прогон GitHub Actions (параллельно): результаты gha_par/%s.sh" % DRY_TEST:
    problems.append("последний коммит ветки — не вывод сухого прогона %s: «%s»" % (DRY_TEST, _head))
if not (HS.get("recheck_exit") == 0 and HS.get("old_tolerance_exit") == 1 and HS.get("old_tolerance_exit_on_base") == 0
        and HS.get("shift_two_steps_exits") == [1, 1] and len(HS.get("old_tolerance_mismatches", [])) == 1):
    problems.append("проверка медианы на полушаге (А29): %s" % HS)
# прошлый сухой прогон: чем он не прошёл — из его же вывода
ARC_RC_FAILED = G(DRY_TEST_FAILED, "recheck_pilotB.json")
FAILED_STEPS = open(os.path.join(ROOT, "gha_out", DRY_TEST_FAILED, "steps.txt"), encoding="utf-8").read().splitlines()
if (len(ARC_RC_FAILED["mismatches"]) != 1 or "diag_l4: медиана сдвига" not in ARC_RC_FAILED["mismatches"][0]
        or [("код 0" in x) for x in FAILED_STEPS] != [True, True, False]):
    problems.append("прошлый сухой прогон %s читается не так, как записано в тексте: %s; %s"
                    % (DRY_TEST_FAILED, FAILED_STEPS, ARC_RC_FAILED["mismatches"][:2]))
if ARC_RC["compared"] != ARC_RC_FAILED["compared"]:
    problems.append("пересчёт на частях пилота Б: сверено ключей %d, в прошлом прогоне %d"
                    % (ARC_RC["compared"], ARC_RC_FAILED["compared"]))

# замок на код разбора: после расчёта мощности в analyze_orbit.py менялся один раздел («меры одного прогона»);
# разделы статистики (функции вердикта), порога и сборки проверок посимвольно те же, что в версии расчёта мощности
AN_REL = "experiments/2026-12-07_ORBIT-01/analyze_orbit.py"
AN_SHA_POWER = None
for line in open(os.path.join(ROOT, "gha_out", STAGE_B, "machine.txt"), encoding="utf-8"):
    if line.strip().endswith(AN_REL):
        AN_SHA_POWER = line.split()[0]
AN_SHA_NOW = sha(os.path.join(H, "analyze_orbit.py"))
an_old = None
for c in subprocess.run(["git", "log", "--format=%H", "--", AN_REL], cwd=ROOT, capture_output=True, text=True).stdout.split():
    blob = subprocess.run(["git", "show", "%s:%s" % (c, AN_REL)], cwd=ROOT, capture_output=True).stdout
    if hashlib.sha256(blob).hexdigest() == AN_SHA_POWER:
        an_old = blob.decode("utf-8")
        break


def code_sections(text):
    parts, name = {}, "шапка"
    for line in text.splitlines(keepends=True):
        if line.startswith("# --- "):
            name = line[6:].strip()
        parts.setdefault(name, []).append(line)
    return {k: "".join(v) for k, v in parts.items()}


AN_CHANGED = None
if an_old is None:
    problems.append("в истории git нет версии analyze_orbit.py с суммой расчёта мощности %s" % AN_SHA_POWER)
else:
    so, sn = code_sections(an_old), code_sections(open(os.path.join(H, "analyze_orbit.py"), encoding="utf-8").read())
    AN_CHANGED = sorted(k for k in set(so) | set(sn) if so.get(k) != sn.get(k))
    if AN_SHA_NOW != AN_SHA_POWER and AN_CHANGED != ["меры одного прогона"]:
        problems.append("analyze_orbit.py отличается от версии расчёта мощности в разделах %s" % AN_CHANGED)
    if not {"статистика", "порог по правилу наибольшего разрыва", "разбор", "меры одного прогона"} <= set(sn):
        problems.append("в analyze_orbit.py не найдены разделы кода: %s" % sorted(sn))
    import difflib
    AN_DIFF = [x for x in difflib.unified_diff(an_old.splitlines(), open(os.path.join(H, "analyze_orbit.py"), encoding="utf-8").read().splitlines(),
                                               lineterm="", n=0) if x[:1] in "+-" and x[:3] not in ("+++", "---")]
    AN_DIFF_MINUS = [x for x in AN_DIFF if x.startswith("-")]
    AN_DIFF_PLUS = [x for x in AN_DIFF if x.startswith("+")]
    if AN_SHA_NOW != AN_SHA_POWER and not (len(AN_DIFF_MINUS) == 1 and "full = [" in AN_DIFF_MINUS[0]
                                             and sum(1 for x in AN_DIFF_PLUS if not x[1:].lstrip().startswith("#")) == 1):
        problems.append("analyze_orbit.py: после расчёта мощности изменено больше одной строки кода: %s" % AN_DIFF)

# поправка 6 к правилам: коммит, в котором она появилась
a6 = subprocess.run(["git", "log", "--format=%h %cd", "--date=format-local:%H:%M", "-S## Поправка 6", "--", "experiments/2026-12-07_ORBIT-01/RULES_BEFORE_DATA.md"],
                    cwd=ROOT, capture_output=True, text=True, env=dict(os.environ, TZ="UTC")).stdout.split("\n")
a6 = [x for x in a6 if x.strip()]
if a6:
    A6 = "%s, %s UTC" % tuple(a6[-1].split())
elif DRAFT:
    A6 = "коммита ещё нет: черновик"
else:
    A6 = None
    problems.append("поправка 6 к правилам не закоммичена")
if not os.path.exists(os.path.join(H, "review_code_A.md")) or not os.path.exists(os.path.join(H, "review_code_B.md")):
    problems.append("нет отчётов независимой проверки кода (review_code_A.md, review_code_B.md)")
if not DRAFT and LENS is None:
    problems.append("нет council_lenses.json (итог трёх линз); для черновика — ключ --draft")
if problems:
    print("PREREG не собран:")
    for p in problems:
        print("  -", p)
    sys.exit(1)

# ---------- величины
T = PT["T"]
LAST_TEST_SEED = FIRST_TEST_SEED + N - 1
GEN = CFG["common"]["generations"]
CONF = PT["confirmatory"]
ALPHA = PT["alpha_family"] / len(CONF)
MARGIN = PT["margin"]
DESC = [c["name"] for c in CONF if c.get("descriptive")]
INTER_VERDICT = PW["interaction_gets_verdict"]
REPS = PW["reps"]
R_ID = PW["r_pilot_identified"]
R_PILOT = PW["r_pilot"]
TWINS = PB.get("twins", [])
TW = {frozenset((t["a"], t["b"])): t for t in TWINS}
tw4, tw025 = TW.get(frozenset(("isoR_l4", "iso_l4"))), TW.get(frozenset(("isoR_l0.25", "iso_l0.25")))
RETUNE_SAME = bool(cur["retune_same"]["iso_l4"]) and bool(cur["retune_same"]["iso_l0.25"])
assert RETUNE_SAME == (tw4 is not None and tw025 is not None), "близнецы по плану и совпадение настроек расходятся"
full_conds = [c for c in CFG["conditions"] if "seeds" not in c]
id_conds = [c for c in CFG["conditions"] if "seeds" in c]
RUNS = len(PLAN["runs"])
assert RUNS == len(full_conds) * N + sum(c["seeds"][1] for c in id_conds)
cs = PB["conditions"]
kp = PB["checks"]["confirmatory"]


def share(c):
    return "%d из %d" % (cs[c]["solved"], cs[c]["n"])


def paired_vals(eff, key, r=0.0):
    return [e[key] for e in PW["paired"] if e["n"] == N and abs(e["r"] - r) < 1e-9 and abs(abs(e["effect"]) - eff) < 1e-9]


def inter_vals(pred, key, r=0.0):
    return [e[key] for e in PW["interaction"] if e["n"] == N and abs(e["r"] - r) < 1e-9 and pred(e["scenario"])]


def alone(e, which):
    """Доля одного ярлыка. В power.json p_differs и p_equivalent оба включают ярлык «различие меньше интересного»;
    четыре ярлыка делят выборки без остатка, поэтому «оба сразу» = p_differs + p_equivalent + p_undetermined − 1."""
    both = max(0.0, e["p_differs"] + e["p_equivalent"] + e["p_undetermined"] - 1.0)
    return max(0.0, (e["p_differs"] if which == "diff" else e["p_equivalent"]) - both)


def paired_rows(eff, r=0.0):
    return [e for e in PW["paired"] if e["n"] == N and abs(e["r"] - r) < 1e-9 and abs(abs(e["effect"]) - eff) < 1e-9]


def inter_rows(pred, r=0.0):
    return [e for e in PW["interaction"] if e["n"] == N and abs(e["r"] - r) < 1e-9 and pred(e)]


POW_DIFF = min(paired_vals(0.15, "p_differs"))            # доля выборок с p ниже уровня: по ней записано правило числа сидов
assert abs(POW_DIFF - PW["min_power_by_n_r0"][str(N)]) < 1e-9, "мощность при выбранном n не сошлась с power.json"


def rows_any_r(eff):
    """Строки расчёта при выбранном числе сидов и данном эффекте — по всем значениям связи r из расчёта."""
    return [e for e in PW["paired"] if e["n"] == N and abs(abs(e["effect"]) - eff) < 1e-9]


# Веса считаются по худшему случаю среди всех значений связи r, для которых шёл расчёт (правка после независимой проверки
# кода: при r пилота доля ложных «эквивалентно» на границе выше, чем при r = 0). Правило числа сидов — при r = 0, как записано.
R_LIST = [float(x) for x in PW["r_list"]]
assert {round(e["r"], 9) for e in PW["paired"]} == {round(x, 9) for x in R_LIST}
POW_DIFF_LABEL = min(alone(e, "diff") for e in rows_any_r(0.15))    # доля одного ярлыка «различие»
POW_DIFF_LABEL_R0 = min(alone(e, "diff") for e in paired_rows(0.15))
FALSE_DIFF_SIM = max(e["p_differs"] for e in rows_any_r(0.0))
FALSE_DIFF_SIM_R0 = max(paired_vals(0.0, "p_differs"))
EQ_LABEL_AT_0 = min(alone(e, "eq") for e in rows_any_r(0.0))        # доля одного ярлыка «эквивалентно»
EQ_AT_EDGE_SIM = max(e["p_equivalent"] for e in rows_any_r(0.15))
EQ_AT_EDGE_SIM_R0 = max(paired_vals(0.15, "p_equivalent"))
WORST_EQ = max(rows_any_r(0.15), key=lambda e: e["p_equivalent"])
WORST_FD = max(rows_any_r(0.0), key=lambda e: e["p_differs"])
EDGE_ALL = [e for e in PW["paired"] if abs(abs(e["effect"]) - MARGIN) < 1e-9]       # вся сетка: все числа сидов и связи
ZERO_ALL = [e for e in PW["paired"] if abs(e["effect"]) < 1e-9]
EDGE_ABOVE = sum(1 for e in EDGE_ALL if e["p_equivalent"] > ALPHA)
EDGE_MAX = max(e["p_equivalent"] for e in EDGE_ALL)
ZERO_ABOVE = sum(1 for e in ZERO_ALL if e["p_differs"] > ALPHA)
ZERO_MAX = max(e["p_differs"] for e in ZERO_ALL)
MC3 = 3.0 * math.sqrt(ALPHA * (1.0 - ALPHA) / REPS)
RULE3 = 3.0 / REPS
FALSE_DIFF = max(ALPHA, FALSE_DIFF_SIM)
FALSE_EQ = max(ALPHA, EQ_AT_EDGE_SIM, RULE3)
W_DIFF = math.log2(POW_DIFF_LABEL / FALSE_DIFF)
W_EQ = math.log2(EQ_LABEL_AT_0 / FALSE_EQ) if EQ_LABEL_AT_0 > 0 else None
W_DIFF_UNION = math.log2(POW_DIFF_LABEL / (2.0 * FALSE_DIFF))       # если бы утверждение было «хотя бы в одной из двух точек»
DIV_B = sum(c["diverged"] for c in PB["conditions"].values())
INT_POW = PW["interaction_min_power_at_n_r0"]
int_edge = inter_rows(lambda e: abs(abs(e["interaction"]) - MARGIN) < 1e-9)
assert INT_POW is None or abs(INT_POW - min(e["p_differs"] for e in int_edge)) < 1e-9, "мощность взаимодействия не сошлась с power.json"
INT_POW_LABEL = min(alone(e, "diff") for e in int_edge) if int_edge else None
INT_FALSE_SIM = max(inter_vals(lambda s: s.startswith("нет взаимодействия"), "p_differs"))
INT_FALSE = max(ALPHA, INT_FALSE_SIM)
W_INT = math.log2(INT_POW_LABEL / INT_FALSE) if INT_POW_LABEL else None

# связь исходов пары: что показал расчёт при r пилота (если он определился и выше нуля)
R_POS = bool(R_ID and R_PILOT > 0)
r_rows = []
if R_POS:
    for k in PW["n_list"]:
        v = [e["p_differs"] for e in PW["paired"] if e["n"] == k and abs(e["r"] - R_PILOT) < 1e-9 and abs(abs(e["effect"]) - MARGIN) < 1e-9]
        r_rows.append((k, PW["min_power_by_n_r0"][str(k)], min(v)))
R_LOWER_AT = [k for k, p0, pr in r_rows if pr < p0]
gate_pw = PW["pilot_gate"]
if not R_ID:
    R_TEXT = ("По контрольной паре пилота Б связь не определяется (ожидаемых несогласных пар при независимости %s при пороге %s); "
              "сценарий «как в пилоте» не считался. Правило числа сидов считается при r = 0. Слова «худший случай» из правил здесь "
              "не проверены: направление не проверялось." % (n(PW["pilot_gate_expected_discordant_if_independent"], 2),
                                                           n(PW["min_expected_discordant_to_identify_r"], 0)))
elif not R_POS:
    R_TEXT = ("В контрольной паре пилота Б (`perm` и `iso_l1`; доли %s и %s, несогласных пар %s при %d сидах) несогласных пар не меньше, "
              "чем при независимых исходах (ожидалось %s): подбор дал r = 0, сценарий «как в пилоте» совпал со сценарием r = 0. "
              "Положительной связи исходов, которая дала бы парам выигрыш в мощности, пилот не показал; для отрицательной связи "
              "расчёта нет: направление не проверялось."
              % (n(gate_pw["share_a"], 3), n(gate_pw["share_b"], 3), n(gate_pw["discordant_share"], 3), gate_pw["n"],
                 n(PW["pilot_gate_expected_discordant_if_independent"] / gate_pw["n"], 3)))
else:
    at_n = [x for x in r_rows if x[0] == N][0]
    R_TEXT = ("По контрольной паре пилота Б (`perm` и `iso_l1`; доли %s и %s, несогласных пар %s при %d сидах) связь оценена подбором: "
              "r = %s (оценка грубая: 40 сидов). Правило числа сидов считается при r = 0, как записано до данных. В расчёте наименьшая "
              "мощность при r пилота %s; при выбранном числе сидов — %s против %s при r = 0. Для отрицательной связи расчёта нет: "
              "направление не проверялось."
              % (n(gate_pw["share_a"], 3), n(gate_pw["share_b"], 3), n(gate_pw["discordant_share"], 3), gate_pw["n"], n(R_PILOT, 4),
                 ("не ниже, чем при r = 0, при каждом числе сидов из списка (таблица выше)" if not R_LOWER_AT else
                  "ниже, чем при r = 0, при числе сидов " + ", ".join(str(k) for k in R_LOWER_AT)),
                 n(at_n[2]), n(at_n[1])))

DISC_IND = 2.0 * gate_pw["share_a"] * (1.0 - gate_pw["share_a"])
SE_PAIR = math.sqrt(DISC_IND / N)
ver_an = open(os.path.join(ROOT, "gha_out", STAGE_B, "versions.txt"), encoding="utf-8").read().split()
ver_part = open(os.path.join(ROOT, "gha_out", "orbit01_pilotB_g250_p00", "versions.txt"), encoding="utf-8").read().split()
PY_VER, NP_VER, SP_VER = ver_part[ver_part.index("python") + 1], ver_part[ver_part.index("numpy") + 1], ver_an[ver_an.index("scipy") + 1]
assert ver_an[ver_an.index("numpy") + 1] == NP_VER

part_secs = []
for i in range(PARTS):
    p = os.path.join(ROOT, "gha_out", "orbit01_pilotB_g250_p%02d" % i, "steps.txt")
    for line in open(p, encoding="utf-8"):
        if "код 0" in line and line.strip().endswith("с"):
            part_secs.append(int(line.strip().split()[-2]))
PILOT_RUNS = PB["input"]["runs"]
SEC_PER_RUN = sum(part_secs) / PILOT_RUNS
EST_PART = SEC_PER_RUN * RUNS / PARTS
# разброс раннеров: секунд на прогон в самой быстрой и самой медленной части пилота Б; прогоны части — по плану пилота
plan_b = J(H, "plan_pilotB_g250.json")
runs_in_part = [sum(1 for it in plan_b["runs"] if it["seed"] % PARTS == i) for i in range(PARTS)]
assert sum(runs_in_part) == PILOT_RUNS and len(part_secs) == PARTS
rate = [t / r for t, r in zip(part_secs, runs_in_part)]
test_part_runs = max(sum(1 for it in PLAN["runs"] if it["seed"] % PARTS == i) for i in range(PARTS))
EST_LO, EST_HI = min(rate) * test_part_runs, max(rate) * test_part_runs
STEP_LIMIT_MIN = 340

tc = CORE["info"]["truth_controls"]
bad = tc["bad_controllers"]
rn = tc["random_nets_min_median_max"]

# ---------- таблицы
def settings_table():
    rows = ["| условие | правило | точка орбиты λ | σ | α | откуда настройки |", "|---|---|---|---|---|---|"]
    arm_name = {"iso": "изотропное", "diag": "покоординатная σ (PGPE)", "smg": "деление на чувствительность (SM-G)",
                "mult": "шаг пропорционален весу", "norm": "шаг пропорционален норме блока"}
    for c in full_conds:
        what = arm_name[c["arm"]] + (", tanh" if c["act"] == "tanh" else "")
        tr = {"none": "", "scale": "", "perm": "; перестановка нейронов", "flip": "; отражение знаков"}[c["transform"]]
        rows.append("| `%s` | %s%s | %s | %s | %s | %s |" % (c["cond"], what, tr, lam_name(c["lam"]), g(c["hp"][0]["sigma"]),
                                                          g(c["hp"][0]["alpha"]), c["hp_from"]))
    return "\n".join(rows)


def pilot_labels_table():
    rows = ["| проверка | пара | доли в пилоте Б | разность | ярлык уровня пилота |", "|---|---|---|---|---|"]
    for c in CONF:
        r = kp[c["name"]]
        if c["kind"] == "paired":
            rows.append("| %s | `%s` − `%s` | %s и %s | %s | %s |" % (c["name"], c["a"], c["b"], share(c["a"]), share(c["b"]),
                                                                    n(r["diff"]), r["verdict"]))
        else:
            rows.append("| %s | (`%s` − `%s`) − (`%s` − `%s`) | — | %s | %s |" % (c["name"], c["a1"], c["b1"], c["a2"], c["b2"],
                                                                               n(r["diff_of_diffs"]), r["verdict"]))
    return "\n".join(rows)


def power_table():
    head = "| число сидов | наименьшая мощность при r = 0 |" + (" при r пилота (%s) |" % n(R_PILOT, 4) if R_POS else "")
    rows = [head, "|---|---|" + ("---|" if R_POS else "")]
    for k in sorted(PW["min_power_by_n_r0"], key=int):
        row = "| %s%s | %s |" % (k, " **(выбрано)**" if int(k) == N else "", n(PW["min_power_by_n_r0"][k]))
        if R_POS:
            row += " %s |" % n([x for x in r_rows if x[0] == int(k)][0][2])
        rows.append(row)
    return "\n".join(rows)


def rng(vals, d=4):
    lo, hi = min(vals), max(vals)
    return n(lo, d) if abs(hi - lo) < 0.5 * 10 ** (-d) else "%s–%s" % (n(lo, d), n(hi, d))


def effect_table():
    rows = ["| истинная разность долей | «различие» (от и до по базам и направлениям) | «эквивалентно» (от и до) |", "|---|---|---|"]
    for eff in PW["effects"]:
        rows.append("| %s | %s | %s |" % (("±" + n(eff, 2)) if eff else "0", rng(paired_vals(eff, "p_differs")), rng(paired_vals(eff, "p_equivalent"))))
    return "\n".join(rows)


def inter_table():
    rows = ["| сценарий | «различие» (от и до по базам) | «эквивалентно» (от и до) |", "|---|---|---|"]
    for sc in sorted({e["scenario"] for e in PW["interaction"]}):
        rows.append("| %s | %s | %s |" % (sc, rng(inter_vals(lambda s: s == sc, "p_differs")), rng(inter_vals(lambda s: s == sc, "p_equivalent"))))
    return "\n".join(rows)


def bets_table():
    rows = ["| № | ставка | вероятность | правило исхода (вид) |", "|---|---|---|---|"]
    for b in BETS["bets"]:
        rows.append("| %s | %s | %s | `%s` |" % (b["id"], b["text"], n(b["p"], 2), b["rule"]["kind"]))
    return "\n".join(rows)


def frozen_table():
    rows = ["| файл | sha256 |", "|---|---|"]
    for k in sorted(FR["sha256"]):
        rows.append("| `%s` | `%s` |" % (k, FR["sha256"][k]))
    return "\n".join(rows)


def keys_word(k):
    """«482 ключа», «484 ключа», «25 ключей»: согласование числа со словом."""
    form = "ключей" if 11 <= k % 100 <= 14 or k % 10 in (0, 5, 6, 7, 8, 9) else "ключ" if k % 10 == 1 else "ключа"
    return "%d %s" % (k, form)


def yes(d):
    return "%d из %d" % (sum(1 for v in d["checks"].values() if v), len(d["checks"]))


def council_section():
    if LENS is None:
        return ("## 11. Три линзы — совет 88\nЗаседание ещё не прошло: это черновик для него. Раздел заполняется после заседания; "
                "каждому «нужно» — вердикт и основание (решение автора 29.11.2026).")
    L = LENS
    out = ["## 11. Три линзы — совет %d" % L["session"], "Стенограмма — `%s`." % L["transcript"],
           "- **Итог: %s**; голоса «за» — %d из %d. %s" % (L["status"], L["votes_for"], L["votes_total"], L["usage"])]
    out += ["- " + s for s in L.get("notes", [])]
    out += ["- По решению автора 29.11.2026 каждое «нужно» — критика, которую проверяют: вердикт, основание, что сделано.", "",
            "| № | «Нужно» совета | Вердикт и основание | Что сделано |", "|---|---|---|---|"]
    for i, r in enumerate(L["needs"], 1):
        out.append("| %s | %s | %s | %s |" % (r.get("no", i), r["need"], r["verdict"], r["done"]))
    return "\n".join(out)


def pilot_a_table():
    rows = ["| условие настройки | σ | α | среднее итога (12 сидов) | медиана | второй по среднему набор | расширений сетки |",
            "|---|---|---|---|---|---|---|"]
    for c in sorted(CH["chosen"]):
        r = CH["chosen"][c]
        rows.append("| `%s` | %s | %s | %s | %s | `%s` (%s) | %d |" % (c, g(r["sigma"]), g(r["alpha"]), n(r["mean_final"], 1), n(r["median_final"], 1),
                                                                 r["second"]["tag"], n(r["second"]["mean_final"], 1), r["extensions_done"]))
    return "\n".join(rows)


# Ожидания после пилотов: записаны до теста, после данных пилота Б на бюджете теста (expectations_after_pilot.json).
# Исход считает make_report.py по test.json и outcome.json; в bets.json (ставки до пилотов) они не входят.
AFTER = [(e["id"], e["text"], e["p"], e["rule_text"]) for e in J(H, "expectations_after_pilot.json")["expectations"]]


def adapt_items(pb):
    order = {"diag λ = 1/16": 0, "diag λ = 1/4": 1, "diag λ = 4": 2, "diag λ = 16": 3}
    return sorted(pb["checks"]["adapt"].items(), key=lambda kv: order.get(kv[0], 9))


def after_table():
    rows = ["| № | ожидание | вероятность | правило исхода |", "|---|---|---|---|"]
    for i, t, pr, rule in AFTER:
        rows.append("| %s | %s | %s | %s |" % (i, t, n(pr, 2), rule))
    return "\n".join(rows)


def speed_table():
    """Сколько прогонов iso дошло до порога своего бюджета в точках 1/4, 1/2, 1, 2 — по трём пилотам Б."""
    pts = [("iso_l0.25", "1/4"), ("iso_l0.5", "1/2"), ("iso_l1", "1"), ("iso_l2", "2")]
    rows = ["| поколений | порог T | " + " | ".join("λ = " + nm for _, nm in pts) + " |", "|---|---|" + "---|" * len(pts)]
    for h in HIST:
        rows.append("| %d | %s | %s |" % (h["generations"], g(h["T"]), " | ".join("%d из %d" % tuple(h["solved"][c]) for c, _ in pts)))
    return "\n".join(rows)


H_LONG = [h for h in HIST if h["generations"] != GEN]
ALL40_LONG = all(h["solved"][c][0] == h["solved"][c][1] for h in H_LONG for c in ("iso_l0.5", "iso_l1", "iso_l2"))
assert ALL40_LONG and len(H_LONG) == 2, "на длинных бюджетах в точках 1/2, 1, 2 дошли не все: текст §7 надо править"
T_BY_GEN = "; ".join("%s (%d поколений)" % (g(h["T"]), h["generations"]) for h in HIST)
ADAPT_TXT = "; ".join("%s — %s" % (k.replace("diag ", ""), n(r["index_median"], 4)) for k, r in adapt_items(PB))
CH_ISO, CH_DIAG = CH["chosen"]["iso_l1"], CH["chosen"]["diag_l1"]

twin_line = ""
if RETUNE_SAME:
    twin_line = (
        "- **Условия-близнецы.** На этом бюджете настройка заново в точках λ = 1/4 и λ = 4 выбрала те же σ %s и α %s, что в точке 1 "
        "(на 1000 и на 500 поколений выбор заново был другим — таблица §1). Запись прогона у `isoR_l0.25` и `iso_l0.25` одна и та же, "
        "у `isoR_l4` и `iso_l4` — тоже; потоки случайных чисел зависят от сида и записи прогона, а не от имени условия "
        "(`orbit_core.py`, функции `make_theta0` и `run`). В пилоте Б у этих пар совпали хеш итоговых весов и записанные кривые правды: "
        "%d из %d и %d из %d сидов. "
        "Поэтому **K3 и K4 в тесте повторяют K1 и K2 по построению** и отдельного ответа о настройке заново не дают. "
        "Семья остаётся из восьми проверок, как записано до данных; различных проверок в ней шесть."
        % (g(cur["hp"]["iso_l1"][0]), g(cur["hp"]["iso_l1"][1]), tw025["identical"], tw025["pairs"], tw4["identical"], tw4["pairs"]))

twin_short = ("- **K3 и K4 повторяют K1 и K2 по построению** (условия-близнецы, §2). Семья остаётся из восьми проверок, как записано до данных; "
              "различных проверок в ней шесть." if RETUNE_SAME else "")
v4 = PB["checks"]["positive"]["V4"]
v2, v3 = PB["checks"]["gates"]["V2"], PB["checks"]["gates"]["V3"]
ident = PB["checks"]["identity"]
dist = PB["checks"]["distinct"]
adapt = PB["checks"]["adapt"]
d = THR["detail"]
V4_WEAK = (cs["iso_l1"]["solved_share"] - cs["iso_bad"]["solved_share"]) < 0.3
iso1 = cs["iso_l1"]
curve = " → ".join("%s (поколение %d)" % (n(v, 3), gg) for gg, v in zip(iso1["curve_g"], iso1["curve_solved_share"]))

TEXT = f"""# PREREG-ORBIT-01 — точка орбиты масштаба и правило мутации: меняет ли успех поиска другая запись той же функции (опыт начат 07.12.2026; текст регистрации собран {REG_DATE}, UTC)

Сгенерировано `make_prereg.py`: текст — из скрипта, числа — из json раннеров и замороженных файлов теста. Руками не правится.

**Слова автора (дословно, 07.12.2026):** «Да, делай КВ-1 и КВ-2». КВ-2 — опыт «симметрия × алгоритм» из описи «квант изменения» (`docs/2026-12-03_quantum_of_change.md`, §6); имя опыта — ORBIT-01.

**Статус.** Регистрация до первого прогона на сидах теста ({FIRST_TEST_SEED}–{LAST_TEST_SEED}). Сделано до регистрации:
- **правила** записаны до данных (`RULES_BEFORE_DATA.md`, коммит 1539d384, 06:58 UTC) и шесть раз дополнены (все коммиты правил и поправок — 07.12.2026); каждая поправка записана до данных, которых она касается:
  - поправка 1 (01bfdf8f, 07:05 UTC), до разбора пилота А: правило порога отвечает отказом на одногорбой мере (ERRORS № 360);
  - поправка 2 (ec08e29d, 07:25 UTC), до разбора пилота А: определение расходимости, сверка тождеств без расходившихся пар, части по сидам, пересчёт пилота А исправленным ядром (ERRORS № 361);
  - поправка 3 (a47fa11a, 14:54 UTC), до пилота Б: сиды повторных пилотов и порядок правила «пол и потолок»;
  - поправка 4 (ab985b3b, 16:13 UTC), после пилота Б на 1000 поколений: «потолок» сработал, бюджет — 500 поколений (ERRORS № 364 — падение расчёта мощности на доле 1,0);
  - поправка 5 (654ddcc1, 17:03 UTC), после пилота Б на 500 поколений: «потолок» сработал второй раз, бюджет — {GEN} поколений; это последнее срабатывание;
  - поправка 6 ({A6}), после совета 88 и независимой проверки кода, до данных теста: повтор сбойной части, утверждения реестра по точкам, дополнения к чтению исходов и контролей (§4, §6, §7);
- **ядро и правда** — сухой прогон на раннере (`gha_out/{DRY_CORE}/checks.json`): {yes(CORE)} проверок. Динамика и награда совпали с gymnasium Pendulum-v1 шаг в шаг (наибольшее расхождение награды {g(CORE['info']['gym']['max_abs_reward_diff'])}). Контроли правды: ручной регулятор набирает {n(tc['good_controller'], 1)}; четыре заведомо плохих — от {n(min(bad.values()), 1)} до {n(max(bad.values()), 1)}; 20 случайных сетей — от {n(rn[0], 1)} до {n(rn[2], 1)};
- **пилоты** на трёх бюджетах, все на сидах вне теста (§1);
- **мощность** — функцией вердикта, на раннере (`gha_out/{STAGE_B}/power.json`, {REPS} повторов на сценарий; оценка Монте-Карло);
- **цепочка теста** — сухой прогон на раннере (`gha_out/{DRY_TEST}/`; четвёртый повтор — после правок кода по итогам совета и независимой проверки и после правки допуска пересчёта, §11): проверки разбора и чтения исходов — {yes(DA)}; обвязка заданий теста — {yes(DC)}; пересчёт вторым способом сверил {keys_word(DA['recheck']['compared'])} без расхождений, испорченный разбор вернул с кодом {DA['recheck']['mutant_exit']}; {len(MUT_NEW)} мутантов новых ключей пересчёта (контроль V5, сдвиг ρ, подстройка σ, параметры разбора) — каждый с кодом 1;
- **сверка с архивом** (тот же сухой прогон): сегодняшний разбор на частях пилота Б дал `threshold.json`, `pilotB.json` и `pilotB.md` байт в байт те же, что задание `{STAGE_B}` (тем разбором считалась мощность); пересчёт вторым способом на настоящих частях пилота Б сверил {keys_word(ARC_RC['compared'])} без расхождений. Прошлый сухой прогон (`gha_out/{DRY_TEST_FAILED}/`) этот шаг не прошёл: при равном архиву разборе пересчёт дал {len(ARC_RC_FAILED['mismatches'])} расхождение из {ARC_RC_FAILED['compared']} ключей — «{ARC_RC_FAILED['mismatches'][0]}». Расхождение ложное: пересчёт сравнивал своё неокруглённое число с числом разбора, округлённым до 6 знаков, с допуском ровно в полшага округления, а медиана {PB['conditions']['diag_l4']['n']} сдвигов — полусумма двух записей — легла ровно на полшага. Допуск исправлен на «полшага плюс 1e-9»; проверка А29 подкладывает эти числа: новая версия отвечает кодом {HS.get('recheck_exit')}, версия с прежним допуском — кодом {HS.get('old_tolerance_exit')}, сдвиг медианы на два шага округления пойман (ERRORS № 368, п. «л»). Шаги задания разбора, идущие после пересчёта (`outcome_orbit.py`, `sens_seed.py`), на настоящем разборе пилота Б дочитали до конца с кодом 0; их вывод не сохранялся и не печатался;
- **независимая проверка кода** двумя агентами (вторая линза, §11; отчёты — `review_code_A.md`, `review_code_B.md`): ошибок, меняющих вердикты, число сидов или ярлыки K1–K6, они не нашли; найденные пробелы закрыты до регистрации (ERRORS № 368; список — §11 и §12);
- **литература** — блок ORBIT-01 в `docs/PRIORITY.md`; полный поиск — заметка КВ-1 (`docs/2026-12-07_mutation_strength_regulator.md`);
- **три линзы** — совет, §11;
- **перерыв перед регистрацией.** Сухой прогон `{DRY_TEST}` кончился {DRY_END} UTC. После него работа стояла: у автора закончился лимит использования. За это время ничего не считалось; в ветке между коммитом вывода этого прогона и коммитом регистрации других коммитов нет.

## 0. Зачем
- **Гипотеза** записана 03.12.2026, до полного поиска (`docs/2026-12-03_quantum_of_change.md`, §4.2, п. 5): «При изотропном алгоритме результат на ReLU должен зависеть от начального баланса слоёв (λ); при диагональном — слабее; при мутациях с делением на чувствительность (SM-G) — не должен. На tanh отражение знаков не должно менять распределение результата (точный контроль).»
- **Что изменила заметка КВ-1** (её §6): у правил, ковариантных к масштабу (`smg`, `mult`, `norm`), независимость от λ — тождество кода, а не статистический результат; отражение знаков и перестановка нейронов — ортогональные преобразования, ноль там гарантирован теорией, это контроль цепочки. Содержательными остались три вопроса.
- **Вопрос опыта:** зависит ли успех изотропного поиска от точки орбиты масштаба при той же функции сети; возвращает ли его настройка заново общих σ и α; слабее ли зависимость при покоординатной σ.
- **Связь с главным вопросом программы** (оценщик, который не обманывается под давлением отбора) — косвенная, и я называю это прямо: опыт о мутации, а не об оценщике. Он поставлен по слову автора как пункт КВ-2. Программе он даёт одно: если успех поиска зависит от записи одной и той же функции, то «сила мутации» — свойство пары «правило и точка орбиты», и сравнение правил мутации без записи точки орбиты сравнивает разные вещи.

## 1. Что я видел до регистрации
- Сухие прогоны ядра и цепочек на раннере; отладку в сессии на отдельных сидах (`RULES_BEFORE_DATA.md`, §0) — это не данные опыта.
- Три пилота А (подбор настроек, по 12 сидов) и три пилота Б (по 40 сидов) — на 1000, 500 и {GEN} поколений. Сводки и разборы я видел целиком: доли решённых, ярлыки уровня пилота, ход по поколениям.
- **Правило «пол и потолок»** (`RULES_BEFORE_DATA.md`, §5, поправки 3–5): доля решённых у `iso_l1` в пилоте Б должна лежать от 0,3 до 0,97; иначе бюджет поколений меняется вдвое и пилоты повторяются, не больше двух раз. Сработало дважды, оба раза «потолок».

{pilot_history.table(HIST)}

- **Что выбрано по данным пилотов** (правилами, записанными до этих данных): бюджет {GEN} поколений; настройки (σ, α) каждого правила — пилот А на {GEN} поколений; заведомо плохая клетка для V4; порог T; число сидов теста.
- **Пилоты опорой не считаются.** Они породили мои ожидания (§10) и выбрали параметры. Вес утверждениям даёт тест на новых сидах.
- **Ярлыки уровня пилота** я видел на всех трёх бюджетах; на бюджете теста они такие (40 сидов; уровень проверки {n(ALPHA, 5)}; вердиктами опыта не являются):

{pilot_labels_table()}

- **Что в пилоте Б на {GEN} поколений вышло не так, как я ждал.** Точка 1, где выбирались настройки, не оказалась лучшей точкой орбиты: у `iso` в точке 1 решено {share('iso_l1')} (у контроля `perm` — {share('perm')}), в точке 1/4 — {share('iso_l0.25')}, в точке 2 — {share('iso_l2')}, в точке 4 — {share('iso_l4')}. Ставки С1 и С2 (записаны до пилотов) ждали падения вдали от точки настройки. Ставки не правятся; ожидания после пилотов записаны отдельно (§10).
- **Пилот А на {GEN} поколений** (12 сидов 9400–9411; выбор — наибольшее среднее итога; описание, не вердикт):

{pilot_a_table()}

- **Порядок по git** виден по коммитам правил (выше) и записям `journal/DECISIONS.md` за 07.12.2026 и 08.12.2026: каждая сводка пилота открывалась после коммита правила или поправки, которые к ней применялись. Там, где порядок держится на моём слове (вывод лежал в ветке, а я его не открывал), это записано в самой поправке.

## 2. Задача, сеть, поиск; условия
- **Задача.** Маятник с подъёмом, динамика gymnasium Pendulum-v1; эпизод 200 шагов.
- **Правда** — средняя суммарная награда на закрытом наборе 64 начальных состояний; в обучении набор не участвует; он один в пилотах и в тесте.
- **Сеть** 3–16–16–1, 353 параметра; начало U(±1/√(число входов)).
- **Поиск.** Зеркальные пары: {CFG['common']['pairs']} пар, {CFG['common']['episodes']} эпизода на оценку, **{GEN} поколений**; шаг среднего один для всех правил, награды без нормировки. Итог прогона — веса после последнего поколения (выбор лучших по правде был бы отбором по правде). Правда пишется каждые {CFG['common']['eval_every']} поколений.
- **Точка орбиты.** Преобразование T_λ умножает веса и сдвиги первого слоя на λ и делит веса второго слоя на λ; функция сети у ReLU при этом та же (сухой прогон ядра, проверка 4: награда на закрытом наборе не меняется ни на бит). λ — степени двойки.
- **Пара** — два условия на одном сиде: одна начальная функция сети, одни потоки шума мутаций и начальных состояний обучения.
- **Условия и настройки** (условий на всех сидах — {len(full_conds)}; настройки — из `config_test.json`, они же в пилоте Б):

{settings_table()}

- Ещё {len(id_conds)} условий-тождеств идут на первых {id_conds[0]['seeds'][1]} сидах: `smg`, `mult`, `norm` и `diag` с преобразованной σ в точках λ = 1/4 и 4 (контроль V1).
{twin_line}
- **Сиды теста** — {FIRST_TEST_SEED}–{LAST_TEST_SEED} ({N} сидов); всего {RUNS} прогонов. Пилоты шли на сидах 9000–9539, проверки ядра (`checks_orbit.py`) — на сидах от 9000 до 9107.
- **Сид {FIRST_TEST_SEED} считался заглушкой до регистрации — моя небрежность (ERRORS № 367).** Проверка Т5 сухого прогона обвязки (`checks_test_chain.py`) запускает задание счёта на малом плане этапа `test`: 29 прогонов сида {FIRST_TEST_SEED} по 6 поколений, 4 пары, 1 эпизод, с настройками-заглушками. Она шла на раннере дважды (`orbit01_dry_test`, `orbit01_dry_test2`) и в сессии при отладке. Проверка читает код выхода, число прогонов и поле `error`; значения правды этих прогонов не выводились и не сохранялись. Начальная сеть и начало потока шума у сида {FIRST_TEST_SEED} там те же, что будут в тесте; бюджет и настройки другие. Остальные сиды теста не запускались (поиск по коду проверок и по стенограмме сессии). Искусственный вывод для проверки разбора носил номера сидов теста, но это выдуманные числа, а не счёт. После находки заглушке даны сиды 9900 и 9901; с ними сухой прогон шёл на раннере трижды (`orbit01_dry_test3`, `{DRY_TEST_FAILED}`, `{DRY_TEST}`) и в сессии при отладке. Сиды теста не меняю: правило «от {FIRST_TEST_SEED}» записано до данных. По правке совета 88 задание разбора последним шагом повторяет те же проверки без сида {FIRST_TEST_SEED} (§5).
- **Бюджет поколений выбран правилом «пол и потолок», а не мной.** На 1000 и на 500 поколений `iso_l1` решал 40 из 40. Следствие для чтения — в §9: при {GEN} поколениях «решено» значит «дошёл до уровня T за {GEN} поколений».

## 3. Проверки с вердиктом
- **«Решено»** — итог прогона не ниже порога T. Расходившийся прогон — «не решено». Прогон без расходимости с итогом «не число» (переполнение при расчёте награды при конечных весах) — тоже «не решено» и остаётся в паре (проверка А27 сухого прогона). Итог записан с 7 значащими цифрами; «решено» считается по записанному числу. Мера двугорбая, поэтому проверки идут по доле решённых, а не по средней награде.
- **Порог T = {g(T)}** — по правилу наибольшего разрыва на пилоте Б ({THR['stage']}): разрыв {n(d['gap'], 1)} между итогами {n(d['below'], 1)} и {n(d['above'], 1)}; не ниже порога {n(d['share_at_or_above_T'], 3)} всех {d['values']} итогов; итогов в полосе ±50 у порога — {d['in_band']} при горбах {d['hump_below']} и {d['hump_above']} (правило отказа, поправка 1, не сработало). Окно правила — от {g(d['window'][0])} до {g(d['window'][1])}.
- **Наименьший интересный эффект** — {n(MARGIN, 2)} в доле решённых (моё суждение, записано до данных). В единицах ошибки разности при {N} сидах (пересчёт: ошибка парной разности долей — √(доля несогласных пар / n); при независимых исходах и долях {n(gate_pw["share_a"], 2)} доля несогласных — {n(DISC_IND, 3)}): {n(MARGIN, 2)} / {n(SE_PAIR, 4)} = {n(MARGIN / SE_PAIR, 1)} для парной проверки и около {n(MARGIN / (SE_PAIR * math.sqrt(2.0)), 1)} для разности разностей (ошибка в √2 раз больше).
- **Один выброс вердикт не двигает.** Мера — доля решённых: один прогон меняет долю на 1/{N}; величина награды выше или ниже порога в проверки не входит.
- **Функция вердикта** (`analyze_orbit.py`, одна для пилота Б, мощности и теста). Для пары условий: точный двусторонний тест Мак-Немара по несогласным парам и интервал Agresti–Min для разности долей (ссылка на метод — по памяти). «Различие» — p ниже уровня проверки; «эквивалентно» — интервал уровня 1 − 2·(уровень проверки) целиком внутри ±{n(MARGIN, 2)}; оба сразу — «различие меньше интересного»; иначе «не установлено».
- **Семья из {len(CONF)} проверок, уровень каждой {n(PT['alpha_family'], 2)} / {len(CONF)} = {n(ALPHA, 5)}:**

| имя | что сравнивается | вопрос | вердикт в тесте |
|---|---|---|---|
| K1, K2 | `iso_l4` и `iso_l0.25` против `iso_l1` | зависит ли изотропный поиск от точки орбиты при настройках из точки 1 | да |
| K3, K4 | `isoR_l4` и `isoR_l0.25` против `iso_l1` | возвращает ли уровень настройка заново общих σ и α | {'повторяют K1 и K2 по построению' if RETUNE_SAME else 'да'} |
| K5, K6 | `diag_l4` и `diag_l0.25` против `diag_l1` | зависит ли от точки орбиты поиск с покоординатной σ | да |
| K7, K8 | (`iso_lλ` − `iso_l1`) − (`diag_lλ` − `diag_l1`), λ = 4 и 1/4 | слабее ли зависимость при покоординатной σ | {'да' if INTER_VERDICT else 'нет: описание с интервалом (правило мощности)'} |

- K7 и K8 — разность разностей на шкале долей (нормальное приближение). По правилу, записанному до данных, они получают вердикт, если их мощность на взаимодействии {n(MARGIN, 2)} не ниже 0,8. По расчёту на раннере она {n(INT_POW)} при {N} сидах и независимых исходах пары: **{'вердикт выносится' if INTER_VERDICT else 'вердикта нет, K7 и K8 идут в описание; машинный вывод ярлыка им не ставит'}**. Уровень остальных проверок от этого не меняется.
{twin_short}
- **Число сидов — {N}.** Правило (до данных): наименьшее из {', '.join(str(k) for k in sorted(int(x) for x in PW['min_power_by_n_r0']))}, при котором мощность парной проверки на эффекте ±{n(MARGIN, 2)} не ниже 0,9 при независимых исходах пары (r = 0), для каждой базовой доли ({', '.join(n(b, 4) for b in PW['bases'])}: 0,5 и доли решённых у `diag_l1` и `iso_l1` в пилоте Б) и каждого направления.

{power_table()}

- Доли вердиктов парной проверки при {N} сидах и r = 0 ({REPS} повторов на сценарий; в столбцах — два ярлыка вместе, как в `power.json`, пояснение — ниже, у веса опоры):

{effect_table()}

- Проверка взаимодействия при {N} сидах и r = 0:

{inter_table()}

- **Связь исходов пары.** {R_TEXT}
- **Ложный уровень семьи.** Номинал: {len(CONF)} проверок по {n(ALPHA, 5)} — общий уровень не выше {n(PT['alpha_family'], 2)} (вывод: вероятность объединения событий не больше суммы их вероятностей; при близнецах и общей базе `iso_l1` события пересекаются, и сумма остаётся оценкой сверху).
  - Доля ложных «различий» одной парной проверки при нулевом эффекте (оценка Монте-Карло, {N} сидов): до {n(FALSE_DIFF_SIM, 5)} — наибольшая по базам и по значениям связи r из расчёта ({', '.join(n(x, 2) for x in R_LIST)}); при r = 0 — {n(FALSE_DIFF_SIM_R0, 5)}. По всей сетке расчёта (все числа сидов) она выше уровня проверки в {ZERO_ABOVE} из {len(ZERO_ALL)} клеток, наибольшая — {n(ZERO_MAX, 5)} (пересчёт по `power.json`).{' Одной проверки взаимодействия без взаимодействия — ' + n(INT_FALSE_SIM, 4) + '.' if INTER_VERDICT else ''}
  - Доля ложных «эквивалентно» при истинной разности ровно {n(MARGIN, 2)} ({N} сидов): до {n(EQ_AT_EDGE_SIM, 5)} (база {n(WORST_EQ['base'], 2)}, r = {n(WORST_EQ['r'], 2)}); при r = 0 — {n(EQ_AT_EDGE_SIM_R0, 5)}. По всей сетке она выше уровня проверки {n(ALPHA, 5)} в {EDGE_ABOVE} из {len(EDGE_ALL)} клеток, наибольшая — {n(EDGE_MAX, 5)}; превышение {n(EDGE_MAX - ALPHA, 5)} при трёх ошибках счёта {n(MC3, 5)} (пересчёт). Точный перебор проверяющего B (его сессия, r = 0; на раннере не повторялся — статус «счёт агента»): уровень на границе 0,00626–0,00656 при 200 и 400 сидах, то есть немного выше номинала; ложное «различие» при нулевом эффекте — 0,0047–0,0051. Для веса «эквивалентно» берётся наибольшая доля из таблицы раннера.
  - **Проверки расчёта мощности М2 и М3 слабее, чем записано в их строках «чем может провалиться»** (находка проверяющего B; `power_orbit.py` уже отработал и не правится). М2 сравнивает долю ложных «различий» с тем же уровнем, с которым считает функция вердикта (одна переменная): ошибку в самом уровне она не поймала бы. М3 ставит порог «уровень + 0,01 + запас на разброс счёта»: интервал уровня 2·α вместо α она бы пропустила (счёт агента: доля была бы около 0,013 при пороге 0,018). Числа этого раздела на М2 и М3 не опираются: уровень проверки — из `params_test.json`, доли — прямо из таблицы `power.json`.
  - В сетке расчёта базовые доли ограничены отрезком 0,05–0,95, сценарии с долей вне 0,02–0,98 пропускаются (`power_orbit.py`); на базах этого расчёта ({', '.join(n(b, 4) for b in PW['bases'])}) при эффектах до {n(max(PW['effects']), 2)} пропущенных сценариев при {N} сидах нет: строк с эффектом ±{n(MARGIN, 2)} — {len(rows_any_r(MARGIN))} (пересчёт: {len(PW['bases'])} базы × 2 направления × {len(R_LIST)} значения r).
- **Вес опоры** по правилу проекта — log₂(мощность / ложный уровень); ложный уровень — не меньше уровня проверки {n(ALPHA, 5)} и не меньше доли из симуляции. **Вес относится к одной проверке в одной точке** (правка совета 88): утверждения реестра записаны по точкам (§6).
  - В `power.json` доля «различие» (`p_differs`) — это выборки с p ниже уровня проверки, то есть два ярлыка вместе: «различие» и «различие меньше интересного»; доля «эквивалентно» (`p_equivalent`) — два ярлыка с интервалом внутри ±{n(MARGIN, 2)}. Правило числа сидов записано для первой из них. Для веса берётся доля одного ярлыка (пересчёт из трёх долей строки `power.json`: «различие» = 1 − `p_equivalent` − `p_undetermined`; «эквивалентно» = 1 − `p_differs` − `p_undetermined`) — наименьшая по базам, направлениям и обоим значениям r.
  - «Различие» у парной проверки: доля ярлыка {n(POW_DIFF_LABEL, 5)} (пересчёт; эффект ±{n(MARGIN, 2)}), ложный уровень {n(FALSE_DIFF, 5)} — **{n(W_DIFF, 2)} бита**.
  - «Эквивалентно» у парной проверки: доля ярлыка при нулевой разности {n(EQ_LABEL_AT_0, 5)} (пересчёт), ложный уровень {n(FALSE_EQ, 5)} (наибольшее из уровня проверки, доли «эквивалентно» при разности ровно {n(MARGIN, 2)} и 3/{REPS} по правилу трёх) — **{n(W_EQ, 2) if W_EQ is not None else '—'} бита**. В черновике до совета стояло 7,02: там доля ложных «эквивалентно» бралась при r = 0.
  - Утверждение «различие хотя бы в одной из двух точек» стоило бы меньше: ложный уровень объединения двух проверок — до 2 · {n(FALSE_DIFF, 5)}, вес log₂({n(POW_DIFF_LABEL, 5)} / {n(2.0 * FALSE_DIFF, 4)}) = {n(W_DIFF_UNION, 2)} бита (пересчёт). Таких утверждений в реестр не ставлю.
  - {'«Различие» у проверки взаимодействия: доля ярлыка ' + n(INT_POW_LABEL) + ' (пересчёт), ложный уровень ' + n(INT_FALSE, 5) + ' — **' + n(W_INT, 2) + ' бита**.' if INTER_VERDICT else 'K7 и K8 — без веса (описание).'}
  - «Различие меньше интересного» и «не установлено» — без веса: мощность для эффектов меньше {n(MARGIN, 2)} в правило не входит.
  - **Весь опыт — одна группа опор «ORBIT-01».** Все условия идут на одних сидах, а база `iso_l1` общая у K1–K4 и у взаимодействий; веса проверок не складываются. На утверждение — один вес от этого опыта (§6).
- Мощность — оценка Монте-Карло на модели скрытой нормальной величины с заданными долями и связью; доли пилота Б (40 сидов) входят в неё как базы. Насколько модель близка к настоящим исходам, не проверялось.

## 4. Контроли
**Если любой из V1–V3 или V5 не прошёл, вердикты K1–K8 не выносятся; сначала ищется причина, отчёт называет это сбоем цепочки.** Машинное чтение (`outcome_orbit.py`) ставит тогда «не выносится: сбой цепочки».
- **Что значит «совпали».** У тождеств V1 и у близнецов сверяются хеш итоговых весов (полная точность) и записанные кривые правды (7 значащих цифр). Слова «бит в бит» в правилах, ставках и машинном выводе читаются так: хеш весов совпал бит в бит, записанные кривые равны.
- **V1, точные тождества.** У `smg`, `mult`, `norm` и у `diag` с преобразованной σ хеш итоговых весов и записанные кривые правды в точках λ = 1/4 и 4 совпадают с точкой 1 (8 сверок по {id_conds[0]['seeds'][1]} пар). Пара с расходившимся прогоном не сверяется; сверка засчитана, если сверено не меньше половины пар и все они совпали (поправка 2). В пилоте Б: {sum(1 for r in ident.values() if r['ok'])} сверок из {len(ident)}, сверено пар {sum(r['compared'] for r in ident.values())} из {sum(r['pairs'] for r in ident.values())}.
- **V2, V3, контроль цепочки.** `perm` против `iso_l1` и `tanh_flip` против `tanh_l1`: p Мак-Немара не ниже 0,01 у каждой (ложная тревога каждой — до 0,01). В пилоте Б: {share('perm')} и {share('iso_l1')}, p = {n(v2['p_mcnemar_exact'], 3)}; {share('tanh_flip')} и {share('tanh_l1')}, p = {n(v3['p_mcnemar_exact'], 3)}.
- **V4, положительный контроль чувствительности.** `iso_bad` (σ {g(hp_test['iso_bad'][0])}, α {g(hp_test['iso_bad'][1])}) против `iso_l1`: «различие» на уровне 0,01. Если его нет, «эквивалентно» у K1–K8 в отчёте не читается как «разницы нет». В пилоте Б: {share('iso_bad')} против {share('iso_l1')}, разность {n(v4['diff'])}; {'по правилу §5 правил V4 объявляется **слабым контролем**: разность меньше 0,3' if V4_WEAK else 'слабым контролем V4 не объявляется (граница правила — 0,3)'}.
  - **Знак у V4** (находка проверяющего B, поправка 6). Машинное чтение знак не смотрит: V4 засчитан при ярлыке «различие» любого знака. Правило чтения: если у заведомо плохой клетки доля решённых выйдет выше, чем у `iso_l1`, V4 читается как не пройденный, и отчёт пишет это рядом с машинным чтением.
- **V5, условия разные.** У пар K1, K2, K5, K6, V2, V3 нет ни одного сида с равными записанными кривыми правды. В пилоте Б: {sum(1 for r in dist.values() if r['ok'])} из {len(dist)}.
  - **Известное свойство V5** (находка проверяющего A; код не менялся — правило записано до данных). Если оба прогона пары разошлись раньше поколения {CFG['common']['eval_every']}, в записи у каждого одна точка (поколение 0), кривые равны, и V5 даст сбой цепочки без ошибки в коде. Сторона безопасная: вердикты тогда не выносятся. В пилоте Б расходившихся прогонов {DIV_B} из {PILOT_RUNS}.
- **Близнецы (описание, не ворота).** Разбор пишет пары условий с одной записью прогона и число совпавших пар. Если пара записана как близнецы, а совпали не все сиды, чтение K3 или K4 откладывается до выяснения причины (`outcome_orbit.py`, `repeats_of`).
- **Сверка частей с регистрацией** (находка обоих проверяющих; новый шаг задания разбора, `parts_check.py`). Суммы sha256 плана и ядра, которые счёт записал в каждый файл части, равны суммам `frozen.json`; этап — `test`; части 0…{PARTS - 1} встречаются по одному разу. Без этого шага разбор принял бы полный набор частей, посчитанный другим ядром или по другому плану с теми же номерами прогонов: сам он сверяет, что суммы одинаковы во всех частях, но не с регистрацией (проверки Т8 и Т9 сухого прогона).
- **Сбой счёта и повтор части** (правка совета 88, поправка 6).
  - Часть сбойная, если её задание вернуло ненулевой код, в файле части непустое поле `error`, файла `runs_part*.json` нет или вывод не закоммичен.
  - Сбойная часть считается заново целиком под новым именем задания (`orbit01_test_pNNb`; тот же вызов `test_part.sh` с тем же номером части). Отдельные прогоны не пересчитываются.
  - Решение о повторе принимается до разбора и до того, как я вижу значения правды: я смотрю `steps.txt` и поля белого списка `tools/raw_status.py` (наличие, `error`, версии, время).
  - Папка сбойной части переносится коммитом в `gha_out/orbit01_test_failed_pNN/`: маска разбора `orbit01_test_p*` её не берёт. Пока она на месте, разбор останавливается на шаге сверки частей.
  - Каждый повтор записывается в `DEVIATIONS.md` и в отчёт. Если ошибка повторилась, тест останавливается; вердикты не выносятся, пока решение не записано.
  - Счёт одного прогона задан сидом и записью прогона; все условия одного сида лежат в одной части, так что повтор части не разрывает пары (на другом процессоре числа могут отличаться в последних разрядах, §9).
- Часть с непустым полем `error` или пропавшая часть останавливают разбор (код 1); сверка сумм замороженных файлов стоит первым шагом каждого задания теста.

## 5. Описание без вердикта
Интервалы 95 %; в реестр как утверждения не идут:
- доли решённых по всем точкам λ у `iso` и `diag`; крайние точки 1/16 и 16 (S0a, S0b, S1c, S1d); точки 2 и 1/2 (S1a, S1b);
- `smg`, `mult`, `norm`, `diag` против `iso` в точке 1 (S2a–S2d);
- настройка заново против настроек из точки 1 в той же точке (S3a, S3b){' — на этом бюджете условия-близнецы: разность равна нулю по построению' if RETUNE_SAME else ''};
- `diag` против `iso` в точках 4 и 1/4 (S4a, S4b);
- сдвиг баланса слоёв ρ за прогон и его знак; показатель подстройки покоординатной σ (в пилоте Б медианы: {ADAPT_TXT}; полная подстройка — 1);
- первое поколение с правдой не ниже T; ход доли решённых по поколениям (прогон с «не число» в записи кривой в кривые не входит; поле `diverged` сводки условия считает прогоны без числового итога);
- **те же проверки без сида {FIRST_TEST_SEED}** (правка совета 88; `sens_seed.py`, последний шаг задания разбора): ярлыки, разности и числа несогласных пар K1–K8, V2–V4 и вторичных сравнений без этого сида рядом с числами полного разбора. Вердикты выносит разбор на всех сидах; если без сида ярлык меняется, отчёт называет это рядом с вердиктом. Пересчётом вторым способом этот шаг не покрыт; его проверяет Т7 сухого прогона (счёт пар по сырым частям);
- **ярлыки у вторичных сравнений S0–S4 в `test.md` — не вердикты** (находка проверяющего A): функция вердикта ставит им ярлык на уровне 0,05 без поправки на число сравнений; отчёт даёт у них разность и интервал, ярлык не печатает;
- пересчётом вторым способом не покрыты (описание): интервалы Уилсона у долей, первое поколение с правдой не ниже T, кривые по поколениям, квартили показателя подстройки. Покрыты: проверки K1–K8, V2–V4, вторичные сравнения, тождества V1, контроль V5, доли решённых, сдвиг ρ и знаковый тест (вход ставки С12), медиана показателя подстройки (вход ставки С13), близнецы, равенство параметров разбора;
- чувствительность K1–K8 к порогу: разбор повторяется при T − 50 и T + 50 (`sens_params.py`). Вердикт выносится при T = {g(T)}; если при сдвиге ярлык меняется, отчёт называет это рядом с вердиктом.
{'- K7 и K8 — разность разностей с интервалом, без ярлыка.' if not INTER_VERDICT else ''}

## 6. Что опыт даёт реестру (записано заранее)
Правило проекта: «установлено» — после повтора с контролем на неспецифичность. Один опыт без повтора даёт «подтверждено (первая проверка)» или запись об отсутствии различия в названных пределах. Область каждой записи: маятник, сеть 3–16–16–1, поиск зеркальными парами без нормировки наград, {GEN} поколений, порог T = {g(T)}, сдвиг баланса слоёв в 4 раза.
- **Мера в каждой записи называется полностью** (правка совета 88): «доля прогонов, дошедших до T = {g(T)} за {GEN} поколений». Слово «решено» без этого уточнения в запись реестра не ставится: на 1000 и на 500 поколений в точках 1/2, 1 и 2 дошли 40 прогонов из 40 (§7), так что на этом бюджете мера говорит о скорости.
- **Утверждения — по точкам, по одному на проверку** (правка совета 88): K1 — `iso`, λ = 4; K2 — `iso`, λ = 1/4; K5 — `diag`, λ = 4; K6 — `diag`, λ = 1/4. Составных утверждений («хотя бы в одной из двух точек») в реестр не ставлю: вес одной проверки к объединению двух не относится (§3).
- **Ветви для каждой из четырёх проверок.** Точка и знак берутся из поля `by_point` машинного чтения (`outcome_orbit.py`):
  - «различие» — новое утверждение «у [правила] с настройками из точки 1 доля прогонов, дошедших до T = {g(T)} за {GEN} поколений, в точке λ [ниже или выше], чем в точке 1», статус «подтверждено», в тексте — «первая проверка, повтора нет»; вес +{n(W_DIFF, 2)} бита;
  - «эквивалентно» — новое утверждение «… в точке λ та же, что в точке 1, в пределах ±{n(MARGIN, 2)}», статус «разницы нет»; вес {n(W_EQ, 2) if W_EQ is not None else '—'} бита. Если V4 не дал «различие» или читается как не пройденный (§4), этот статус не ставится: запись исхода, без веса;
  - «различие меньше интересного» — запись исхода «отличие есть, но меньше {n(MARGIN, 2)}», статус «гипотеза», без веса;
  - «не установлено» — запись исхода, статус «гипотеза», без веса.
- **Записи о `diag` (K5, K6)** несут оговорку в самом тексте: покоординатная σ на этом бюджете почти не подстраивается (§7, §9), так что это записи о поиске с покоординатной записью σ при своих настройках, а не о подстроившейся σ.
- **Гипотеза 03.12** в реестре утверждением не стоит. Её чтение по двум точкам — в §7; веса оно не несёт.
- **K7, K8 («слабее»):** {'«различие» со знаком «у `iso` потеря больше» — новое утверждение по своей точке «зависимость от точки орбиты у покоординатной σ слабее, чем у изотропного поиска», статус «подтверждено», первая проверка; вес +' + n(W_INT, 2) + ' бита. «Различие» обратного знака — утверждение обратного знака. Иначе — запись исхода, без веса.' if INTER_VERDICT else 'вердикта нет (правило мощности): утверждение в реестр не ставится; разность разностей с интервалом идёт в отчёт описанием.'}
- **K3, K4 (настройка заново):** {'условия-близнецы, проверки повторяют K1 и K2; отдельного утверждения нет. В отчёт идёт описание пилота А: правило настройки на 12 сидах выбрало в точках 1/4 и 4 тот же набор, что в точке 1.' if RETUNE_SAME else '«эквивалентно» — к записи о своей точке дописывается «после настройки заново уровень тот же»; «различие» вниз — «общими σ и α уровень не возвращается (в пределах той же сетки и правила настройки)».'}
- **Сбой цепочки** (V1–V3 или V5) — в реестр ничего не идёт; отчёт — о сбое.
- Описательные блоки (§5) статусов не меняют. Окончательные формулировки — после оценки совета по отчёту.

## 7. Как читать исход (записано до прогона)
- **Чтение по точкам (K1 и K2 у `iso`, K5 и K6 у `diag`).** Каждая проверка читается в своей точке: «различие» — доля прогонов, дошедших до T, в этой точке ниже или выше, чем в точке 1; «эквивалентно» — та же в пределах ±{n(MARGIN, 2)}; иначе — «отличие меньше интересного» или «не установлено».
- **Чтение гипотезы по двум точкам** (как в правилах до данных, §6 правил; веса не несёт). «Различие» хотя бы в одной точке — зависимость от точки орбиты подтверждена для этой точки, с направлением. «Эквивалентно» в обеих — гипотеза в этом диапазоне опровергнута. Иначе — не установлено. Соперничающие прогнозы из правил: (а) зависит, и вдали от точки настройки доля решённых ниже; (б) плато настроек шире сдвига в 16 раз по шагу в функции, различия в пределах ±{n(MARGIN, 2)} нет.
  - Машинное чтение (`outcome_orbit.py`) пишет ещё одну категорию, которой в правилах нет (находка проверяющего B): «в обеих точках отличие не больше интересного; хотя бы в одной оно есть» — когда в обеих точках интервал внутри ±{n(MARGIN, 2)}, а «эквивалентно» не в обеих. По правилам это «не установлено»; в отчёте категория идёт уточнением к «не установлено», без веса.
- **Что записано до данных и что добавлено после пилота** (правка совета 88).
  - Гипотеза 03.12 записана без направления: «результат на ReLU должен зависеть от начального баланса слоёв (λ)» (§0). Падения вдали от точки настройки ждали прогноз (а) правил 07.12 и ставки С1, С2.
  - Чтение **«различие вверх»** (в точке λ дошло больше прогонов, чем в точке 1) добавлено после пилота Б на {GEN} поколений и до теста. По отношению к пилоту оно пост-хок; по отношению к тесту записано заранее. Пилот Б показывает на этот исход в точке 1/4 (§1).
  - «Различие вверх» исполняет гипотезу 03.12 в её записи («зависит») и не исполняет прогноз (а). Рассуждение, из которого я ждал зависимости (вдали от точки настройки шаг в функции неудачен), знаком «вверх» не подтверждается.
  - Совет 88 записал это иначе: «гипотеза 03.12 ждала падения». По тексту гипотезы это неточно; расхождение и его основание — в §11.
- **Скорость, а не достижимость** (правка совета 88). Сколько прогонов `iso` дошло до порога своего бюджета в трёх пилотах Б (по 40 сидов; пороги у бюджетов свои — {T_BY_GEN}):

{speed_table()}

  - На 1000 и на 500 поколений в точках 1/2, 1 и 2 дошли все 40 прогонов. Поэтому «ниже» или «выше» при {GEN} поколениях читается как «меньше» или «больше прогонов дошло до уровня T за {GEN} поколений». Ход доли у `iso_l1` в пилоте Б на {GEN} поколений: {curve}.
  - Сохранится ли разность на длинном бюджете, этот тест не отвечает.
- **Провал в точке настройки: два чтения** (правка совета 88). В пилоте Б на {GEN} поколений в точке 1 дошли {share('iso_l1')} (у контроля `perm` — {share('perm')}), в соседних точках 1/2 и 2 — {share('iso_l0.5')} и {share('iso_l2')}, в точке 1/4 — {share('iso_l0.25')}.
  - Чтение 1 (интуит совета 88): точка 1 особая по начальному состоянию сети, а не по настройке.
  - Чтение 2 (скептик совета 88): неудачный выбор настроек — отбор шёл по среднему двугорбой меры на 12 сидах (§9).
  - У обоих чтений статус один: объяснение не проверялось. Тест их не различает: величины с вердиктом, которая их разделила бы, в плане нет; контроль `perm` повторяет провал и чтений не разделяет. «Различие» у K2 совместимо с обоими.
  - Мнение интуита при голосовании: `iso` в точке λ — это в координатах точки 1 анизотропная мутация; больше дошедших и в точке 1/4, и в точке 2 — немонотонность по λ, и она говорит скорее за чтение 2. Записано как мнение; не проверено.
  - Опыт, который разделил бы чтения (точка 1 со вторым по среднему набором настроек; настройка на большем числе сидов), записан в опись как КВ-8 (`docs/PROPOSALS_INVENTORY.md`) и ставится по слову автора.
- **Настройка заново (K3, K4).** {'На этом бюджете проверки повторяют K1 и K2. Чтение «уровень возвращён» или «не возвращён» к ним не применяется; машинное чтение пишет «повторяет по построению». Соперничающие прогнозы из правил (возвращает или нет) тест не различает.' if RETUNE_SAME else '«Эквивалентно» — зависимость сводится к общим σ и α. «Различие» вниз — общими σ и α уровень не возвращается (настройка шла той же сеткой и тем же правилом на 12 сидах; о других способах настройки опыт не говорит).'}
- **Покоординатная σ (K5, K6)** — по точкам, как у K1 и K2, с оговоркой (находка проверяющего A). Показатель подстройки σ в пилоте Б близок к нулю: медианы {ADAPT_TXT} при полной подстройке 1. На этом бюджете `diag` ведёт себя как почти изотропный поиск со своим шагом (σ {g(CH_DIAG['sigma'])}, α {g(CH_DIAG['alpha'])} против σ {g(CH_ISO['sigma'])}, α {g(CH_ISO['alpha'])} у `iso`). Поэтому K5 и K6 отвечают на вопрос «зависит ли от точки орбиты поиск с покоординатной записью σ при своих настройках», а не на вопрос «снимает ли подстройка σ зависимость»: до подстройки на этом бюджете дело не доходит. **«Слабее» (K7, K8):** {'подтверждается, если K7 или K8 дали «различие» со знаком «у `iso` потеря больше».' if INTER_VERDICT else 'вердикта нет; сравнение идёт описанием, слово «слабее» в выводы не ставится.'}
- **V4.** Если положительный контроль не дал «различие» или дал его с обратным знаком (§4), ни один ярлык «эквивалентно» не читается как «разницы нет».
- **Чего ждать.** Ярлыки уровня пилота — в §1. При истинной разности ±{n(MARGIN, 2)} ярлык «различие» выходит с долей {n(POW_DIFF_LABEL)} (пересчёт, наименьшая по базам); при нулевой разности ярлык «эквивалентно» — с долей {n(EQ_LABEL_AT_0)}. Исход «не установлено» опровержением не является.
- **Причины.** Почему доля решённых зависит или не зависит от точки орбиты, опыт не проверяет: объяснение через шаг в функции (под T_λ шаг второго слоя растёт в λ² раз, первого — падает) — вывод, не проверен. Сдвиг ρ и показатель подстройки σ — описание.
- **Статус.** «Подтверждено (первая проверка)» или «опровергнуто»; «установлено» этот опыт не даёт.

## 8. Кто раньше
Блок «ORBIT-01 (до прогона)» в `docs/PRIORITY.md`; полный поиск и статусы чтения — в заметке КВ-1 (`docs/2026-12-07_mutation_strength_regulator.md`, §2). Коротко: у покоординатной σ готовое предсказание есть у Hansen (arXiv 1604.00772, полный текст): инвариантность — после подстройки или при согласованном начале; мутации с делением на чувствительность — Lehman и др. (arXiv 1712.06563, полный текст); масштабная симметрия ReLU в оптимизации — известна (Path-SGD, G-SGD; статусы чтения — в заметке). Прямого сравнения «точка орбиты масштаба × правило мутации» по доле решённых в 30 полных текстах об ES и нейроэволюции поиск не нашёл; это «не найдено», а не «этого нет».

## 9. Ограничения
- Одна задача, одна сеть, один бюджет. На другие задачи, сети и алгоритмы (ранговая нормировка наград, Adam поверх оценки градиента) вывод не переносится.
- **Бюджет {GEN} поколений короткий и выбран правилом «пол и потолок».** Мера «решено» здесь — «дошёл до T за {GEN} поколений». На 1000 и 500 поколений у `iso_l1` потолок (40 из 40), и правило сочло эти бюджеты негодными для проверки падения.
- **Порог T выбран по пилоту Б правилом разрыва** и у трёх бюджетов разный и немонотонный: {T_BY_GEN} (замечание формалиста совета 88). Порог — статистика распределения итогов на своём бюджете, а не свойство задачи. Чувствительность к T ± 50 покрывает окрестность порога, а не разброс между бюджетами; она идёт в отчёт.
- **Настройки выбраны на 12 сидах** правилом наибольшего среднего итога (записано до данных). Мера двугорбая, и среднее на 12 сидах задаётся в первую очередь числом сидов, попавших в верхний горб: у `iso_l1` среднее {n(CH_ISO['mean_final'], 1)} при медиане {n(CH_ISO['median_final'], 1)} (замечание формалиста совета 88). Второй по среднему набор у части условий близок (таблица пилота А, §1). Другой набор дал бы другие доли.
- **Настройки и порог выбраны по той же мере, что судит тест:** правда на закрытом наборе 64 начальных состояний, на сидах пилотов; набор в тесте тот же (так записано в правилах до данных). Отбор настроек `iso` шёл в точке 1, для других точек отбора не было. В какую сторону это смещает разности «точка λ минус точка 1», **направление не проверялось** (правка совета 88: в черновике стояло «работает в пользу точки 1» и «различие вниз может быть завышено» без вывода и без теста на заглушке). В пилоте Б на {GEN} поколений точка настройки лучшей не оказалась: {share('iso_l1')} против {share('iso_l0.25')} в точке 1/4 и {share('iso_l2')} в точке 2 — довод «подгонка в пользу точки 1» этим пилотом не поддержан.
- **Покоординатная σ на этом бюджете почти не подстраивается** (находка проверяющего A): медианы показателя подстройки в пилоте Б — {ADAPT_TXT} при полной подстройке 1. K5 и K6 судят поиск с покоординатной записью σ при своих настройках; вопрос «снимает ли подстройка σ зависимость от точки орбиты» этот тест не закрывает.
- **Поток закрытого набора и сид 777** (замечание интуита совета 88). Закрытый набор 64 состояний строится из `SeedSequence([SEED_BASE, 777])`; начальная сеть сида s — из `SeedSequence([SEED_BASE, s, 0])`. Хвостовой ноль состояние генератора не меняет (сверено в сессии: состояния равны), так что поток закрытого набора совпал бы с потоком начальной сети сида 777. Сид 777 не используется ни в пилотах (9000–9539), ни в заглушках (9900, 9901), ни в тесте ({FIRST_TEST_SEED}–{LAST_TEST_SEED}).
- {'**K3 и K4 повторяют K1 и K2** — вопрос о настройке заново тест не закрывает.' if RETUNE_SAME else 'Настройка заново шла той же сеткой и тем же правилом на 12 сидах.'}
- {'K7 и K8 без вердикта: вопрос «слабее ли» остаётся описанием.' if not INTER_VERDICT else 'K7 и K8 — нормальное приближение для разности разностей.'}
- Сдвиг баланса в проверках с вердиктом — в 4 раза в каждую сторону; точки 1/16 и 16 — описание.
- Побитовое совпадение счёта между раннерами с разными процессорами не выполняется (`journal/DECISIONS.md`, 14:54 UTC); пары одного сида считаются на одной машине (части по остатку от деления сида на {PARTS}).
- Причины различий опыт не проверяет.

## 10. Ставки (в таблицу калибровки; все — по тесту)
Тексты и вероятности — из `RULES_BEFORE_DATA.md`, §7 (записаны до данных пилотов); машинные правила — `bets.json`, исход считает `outcome_orbit.py`.

{bets_table()}

- Ярлык «различие» в ставках — именно этот ярлык: «различие меньше интересного» — другой ярлык, ставку С1, С2, С4–С7 он не исполняет.
- {'**С4 и С5 привязаны к С1 и С2:** K3 и K4 повторяют K1 и K2, так что исходы совпадут. Вероятности (0,3 против 0,65 и 0,6) записаны до пилотов и задним числом не правятся; противоречие между ними — моя ошибка (ERRORS № 366).' if RETUNE_SAME else ''}
- {'**С7 не разыгрывается:** K7 и K8 ушли в описание (правило мощности).' if not INTER_VERDICT else ''}
- При сбое цепочки ставки на ярлыки не разыгрываются; С8 тогда не сбылась.
- **Зависимые строки** (правка совета 88). {'С4 и С5 повторяют С1 и С2 (близнецы). ' if RETUNE_SAME else ''}П7 — тождество кода при детерминированном счёте, а не прогноз об опыте. В таблице калибровки эти строки получают пометку «в счёт Брайера не идёт». Машинный счёт Брайера (`outcome_orbit.py`, поле `bets_brier`) считает все разыгранные ставки; отчёт даёт рядом счёт без С4 и С5 (пересчёт).
- П1 закрывает исход «K2 — различие вверх»; отдельной строки для него нет (сверено тремя головами совета 88).

**Ожидания после пилотов** (записаны до теста, после пилота Б на {GEN} поколений; файл `expectations_after_pilot.json`; в `bets.json` не входят, исход считает `make_report.py` по `test.json` и `outcome.json` правилом из последнего столбца; при сбое цепочки П1–П4 и П9 не разыгрываются):

{after_table()}

{council_section()}

## 12. Регистрация: файлы, порядок команд, место счёта, цена
- **Регистрация — коммит с этим файлом и `frozen.json`.** Отчёт ссылается на его хеш. Суммы sha256 замороженных файлов (`frozen.json`, считает `make_frozen.py`):

{frozen_table()}

- Сумма самого `frozen.json` — в сообщении коммита регистрации. Список сверяет файлы, но не себя, поэтому задания печатают его сумму: задание счёта — в `frozen_check.txt` каждой части, задание разбора — в `machine.txt`.
- **Что менялось в замороженном коде после расчёта мощности** (правки по находкам независимой проверки, ERRORS № 368).
  - `analyze_orbit.py`: на расчёте мощности сумма {AN_SHA_POWER[:12]}…, сейчас {AN_SHA_NOW[:12]}…. Изменена одна строка кода в сводке условия (`cond_summary`, отбор прогонов для кривых по поколениям): прогон без расходимости с «не число» в записи правды в кривые не входит; раньше разбор на таком прогоне падал. Изменившиеся разделы кода: {', '.join('«' + x + '»' for x in (AN_CHANGED or []))}; разделы «статистика» (функции вердикта), «порог по правилу наибольшего разрыва» и «разбор» посимвольно те же, что в версии расчёта мощности (сверяет этот генератор). Сухой прогон `{DRY_TEST}`: сегодняшний разбор даёт на частях пилота Б вывод, равный архиву байт в байт.
  - `recheck_orbit.py` дополнен (контроль V5, сдвиг ρ, подстройка σ, равенство параметров; допуск для ключей, округлённых разбором до 6 знаков, — половина шага округления плюс 1e-9); `jobs/test_an.sh` — два новых шага; `jobs/test_part.sh` печатает сумму `frozen.json`; `parts_check.py` и `sens_seed.py` — новые; `make_frozen.py` — в списке 21 файл.
  - `power_orbit.py` не менялся; расчёт мощности не повторялся: функции вердикта, которые он зовёт, не менялись.
- **Порядок команд:**
  1. Коммит регистрации: этот файл в окончательной редакции (с разбором «нужно» совета) и `frozen.json`. Файлы теста (`config_test.json`, `plan_test.json`, `params_test.json`) лежат в ветке с коммита черновика; их суммы — в `frozen.json`. Заданий теста (`gha_par/orbit01_test_*.sh`) до коммита регистрации в ветке нет.
  2. Следующий коммит: {PARTS} заданий `gha_par/orbit01_test_pNN.sh`, каждое — `bash experiments/2026-12-07_ORBIT-01/jobs/test_part.sh <i> {PARTS} <папка вывода>`. Часть i — сиды с остатком i от деления на {PARTS}. Первый шаг задания — сверка сумм `frozen.json`; при расхождении счёт не идёт.
  3. Вывод частей коммитит сам workflow (`gha_out/orbit01_test_pNN/`). До разбора я смотрю его через `tools/raw_status.py`: наличие, поле `error`, версии, время. Сбойная часть повторяется целиком под новым именем по правилу §4 — до разбора.
  4. Один раз: задание `gha_par/orbit01_test_an.sh` — `bash experiments/2026-12-07_ORBIT-01/jobs/test_an.sh <папка вывода>`, 13 шагов: сверка сумм замороженных файлов; служебные поля частей; сверка хешей плана и ядра частей с регистрацией; разбор; пересчёт вторым способом; исход и ставки; параметры, разбор и исход при T − 50; то же при T + 50; те же проверки без сида {FIRST_TEST_SEED}. Любая ошибка останавливает цепочку.
  5. Отчёт — из `test.json` и `outcome.json` этого задания. **Отчёт сверяет** (правка совета 88 и находки проверяющих):
     - сумму `frozen.json` в `machine.txt` задания разбора и в `frozen_check.txt` каждой части — с суммой из сообщения коммита регистрации;
     - суммы плана и ядра в `test.json` (поле `input`) — с `frozen.json`;
     - текст обёрток `gha_par/orbit01_test_*.sh`: одна строка вызова `jobs/test_part.sh` или `jobs/test_an.sh` (обёртки в список регистрации не входят);
     - первую строку `steps.txt` каждой части: «сверка замороженных файлов: код 0».
- **Место счёта.** GitHub Actions, `.github/workflows/neu-par.yml`, `ubuntu-latest`; Python 3.13 (в пилоте Б — {PY_VER}), numpy {NP_VER} (счёт и разбор), scipy {SP_VER} (пересчёт вторым способом); версии numpy и scipy закреплены в заданиях. В сессии — код, текст, совет и отладка на заглушках.
- **Случайность.** Потоки каждого прогона — `SeedSequence([SEED_BASE, сид, номер потока])` в `orbit_core.py`; соль расчёта мощности — {PW['salt']}.
- **Цена.** Пилот Б на {GEN} поколений: {PILOT_RUNS} прогонов, части шли от {min(part_secs)} до {max(part_secs)} с (журналы `gha_out/orbit01_pilotB_g250_pNN/steps.txt`). Пересчёт на тест (оценка, не замер): {RUNS} прогонов в {PARTS} частях, до {test_part_runs} прогонов в части — около {n(EST_PART / 60.0, 0)} минут на часть при средней скорости пилота и от {n(EST_LO / 60.0, 0)} до {n(EST_HI / 60.0, 0)} минут при скорости самой быстрой и самой медленной части пилота (раннеры разные); всего около {n(SEC_PER_RUN * RUNS / 3600.0, 1)} часа счёта раннеров. Предел шага раннера — {STEP_LIMIT_MIN} минут, задания — 355 (`neu-par.yml`): запас к медленной оценке — в {n(STEP_LIMIT_MIN * 60.0 / EST_HI, 0)} раз. Токены: заседание совета стоит 1–1,6 млн токенов (числа прежних заседаний, `PREPROMPT.md` §5); заседаний два — три линзы и оценка отчёта. Свой расход на подготовку я не замерял.
"""

with open(os.path.join(H, "prereg_numbers.json"), "w", encoding="utf-8") as f:
    json.dump({"note": "ORBIT-01: числа регистрации, которые читает make_report.py; пишет make_prereg.py из json раннеров",
               "T": T, "n_seeds": N, "runs": RUNS, "parts": PARTS, "generations": GEN, "alpha_per_test": ALPHA, "margin": MARGIN,
               "power_differs_label": POW_DIFF_LABEL, "equivalent_label_at_zero": EQ_LABEL_AT_0,
               "false_differs": FALSE_DIFF, "false_equivalent": FALSE_EQ,
               "w_diff": round(W_DIFF, 4), "w_eq": None if W_EQ is None else round(W_EQ, 4), "w_diff_union_of_two": round(W_DIFF_UNION, 4),
               "interaction_gets_verdict": INTER_VERDICT, "retune_same": RETUNE_SAME, "first_test_seed": FIRST_TEST_SEED,
               "frozen_json_sha256": sha(os.path.join(H, "frozen.json")), "dry_test": DRY_TEST, "draft": DRAFT}, f, ensure_ascii=False, indent=1)
out = os.path.join(H, "PREREG-ORBIT-01.md")
with open(out, "w", encoding="utf-8") as f:
    f.write(TEXT)
print("PREREG-ORBIT-01.md: %d строк%s; сидов %d, прогонов %d, T = %g; K7 и K8 %s; близнецы: %s" % (
    TEXT.count("\n"), " (черновик)" if DRAFT else "", N, RUNS, T, "с вердиктом" if INTER_VERDICT else "в описании",
    "да" if RETUNE_SAME else "нет"))
