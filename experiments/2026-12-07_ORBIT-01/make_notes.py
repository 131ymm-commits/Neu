#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: заметки к отчёту (report_notes.json). Слова пишутся руками, числа — из json и git.

Запуск (из корня репозитория, после checks_report.py и mutants_report.py — заметка называет их счёт):
  python3 experiments/2026-12-07_ORBIT-01/make_notes.py

Зачем скрипт: `tools/ledger.py audit` на этом отчёте помечает почти все совпадения как неинформативные — в файлах данных
чисел так много, что совпадение по значению слабо отличает верное число от случайного. Поэтому числа заметок не набираются
руками, а подставляются из названных ключей; у каждой подстановки ниже стоит источник. Из транскрипта сессии взяты два
факта, которых в файлах репозитория нет: время отладки пост-хок скрипта и её счёт (помечены в тексте).
"""
import json
import os
import subprocess
import time

H = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(H))
REL = "experiments/2026-12-07_ORBIT-01"
J = lambda *p: json.load(open(os.path.join(*p), encoding="utf-8"))
AN = os.path.join(ROOT, "gha_out", "orbit01_test_an")
PH = os.path.join(ROOT, "gha_out", "orbit01_posthoc_ever")
GEN_COMMIT, FIRST_PART_COMMIT, DRAFT_COMMIT = "6ba4c84d", "908ab33f", "a2422fa9"   # генератор до разбора; первая часть теста в ветке; первый черновик


def git(*a):
    r = subprocess.run(["git"] + list(a), cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def utc(sha, fmt="%H:%M:%S"):
    return time.strftime(fmt, time.gmtime(int(git("log", "-1", "--format=%ct", sha).strip())))


def ru(x, d=4, sign=False):
    t = "%.*f" % (d, x)
    if "." in t:                                   # нули срезаются только после запятой: «−470» остаётся «−470»
        t = t.rstrip("0").rstrip(".")
    t = "0" if t in ("-0", "") else t
    if sign and not t.startswith("-") and t != "0":
        t = "+" + t
    return t.replace(".", ",").replace("-", "−")


T, O, P = J(AN, "test.json"), J(AN, "outcome.json"), J(PH, "posthoc_ever.json")
ACC = J(H, "pre_analysis_access.json")
CR, MU = J(H, "checks_report.json"), J(H, "checks_report_mutants.json")
MU1 = J(H, "checks_report_mutants_run1.json")        # первый прогон мутантов: один выжил, проверка после него усилена
survived1 = [k for k, v in MU1["mutants"].items() if not v["caught"]]
assert survived1 == ["m15b_dip_s5"] and MU1["generator_sha256"] == MU["generator_sha256"] and MU1["checks_sha256"] != MU["checks_sha256"]
assert MU["caught"] == MU["total"] == MU1["total"], "после усиления проверки мутант всё ещё жив"
old_cr = json.loads(git("show", "%s:%s/checks_report.json" % (GEN_COMMIT, REL)))
old_mu = json.loads(git("show", "%s:%s/checks_report_mutants.json" % (GEN_COMMIT, REL)))
old_nums = json.loads(git("show", "%s:%s/report_numbers.json" % (DRAFT_COMMIT, REL)))
new_nums = J(H, "report_numbers.json")

# --- сверки, без которых заметки писать нельзя
assert CR["passed"] == CR["total"], "проверка генератора на заглушках не чистая"
assert MU["generator_sha256"] == CR["generator_sha256"] == __import__("hashlib").sha256(open(os.path.join(H, "make_report.py"), "rb").read()).hexdigest(), \
    "проверка и мутанты считаны не для этой версии генератора"
raw_calls = [r for r in ACC["rows"] if r.get("runs_raw_status_py")]
assert len(raw_calls) == 1, raw_calls
raw_time = raw_calls[0]["time_utc"][11:19]
an_start = [l for l in open(os.path.join(AN, "machine.txt"), encoding="utf-8").read().splitlines() if l.startswith("начало: ")][0][8:]
assert an_start.endswith("Z") and git("merge-base", "--is-ancestor", GEN_COMMIT, "HEAD") == ""
reg = lambda nn: {r["check"]: (r["branch"], r["status"], r["weight"], r["line"]) for r in nn["registry"]}
same_keys = ("V4_read_as_passed", "expectations_brier_without_P7", "expectations_brier_all_played", "bets_brier_without_C4_C5")
assert reg(old_nums) == reg(new_nums) and all(old_nums[k] == new_nums[k] for k in same_keys) \
    and {r["id"]: r["outcome"] for r in old_nums["expectations"]} == {r["id"]: r["outcome"] for r in new_nums["expectations"]}, \
    "ветви реестра, исходы ожиданий или счёт Брайера отличаются от первого черновика"

k6, k6e = O["labels"]["K6"], P["checks"]["confirmatory"]["K6"]["ever"]
margin = T["params"]["margin"]
assert k6["label"] == "эквивалентно" and k6e["verdict"] == "не установлено" and not P["checks"]["confirmatory"]["K6"]["same_verdict"]
reserve = round(min(k6["ci_tost"][0] + margin, margin - k6["ci_tost"][1]), 4)
assert reserve == new_nums["reserve_to_margin_K6"] and k6["ci_tost"][0] + margin < margin - k6["ci_tost"][1]
labels_T = [J(AN, f)["labels"]["K6"]["label"] for f in ("outcome_Tm50.json", "outcome.json", "outcome_Tp50.json")]
assert labels_T == ["эквивалентно"] * 3 and "K6" not in new_nums["labels_changed_without_first_seed"]

PTS = [("1/16", "iso_l0.0625"), ("1/4", "iso_l0.25"), ("1/2", "iso_l0.5"), ("1", "iso_l1"), ("2", "iso_l2"), ("4", "iso_l4"), ("16", "iso_l16")]
cs = T["conditions"]
shares = [cs[c]["solved_share"] for _, c in PTS]
i1 = [p for p, _ in PTS].index("1")
mono = all(a <= b for a, b in zip(shares, shares[1:])) or all(a >= b for a, b in zip(shares, shares[1:]))
one_peak = all(a <= b for a, b in zip(shares[:i1 + 1], shares[1:i1 + 1])) and all(a >= b for a, b in zip(shares[i1:], shares[i1 + 1:]))
assert not mono and not one_peak, "слова «не монотонна ни в одну сторону от точки 1» не подтверждаются"
pos = [p for p, c in PTS if cs[c]["drift_median"] > 0]
neg = [p for p, c in PTS if cs[c]["drift_median"] < 0]
assert len(pos) + len(neg) == len(PTS)
join = lambda xs: ", ".join(xs[:-1]) + " и " + xs[-1] if len(xs) > 1 else xs[0]
sec_vs_1 = [k for k, v in T["checks"]["secondary"].items() if v["spec"]["b"] == "iso_l1" and v["spec"]["a"] in dict((c, p) for p, c in PTS)]
conf_vs_1 = [k for k in ("K1", "K2") if T["checks"]["confirmatory"][k]["spec"]["b"] == "iso_l1"]
assert len(conf_vs_1) == 2 and len(sec_vs_1) == 4, (conf_vs_1, sec_vs_1)
dips = {c: v["ever_not_final"] for c, v in P["conditions"].items()}

# --- числа таблицы независимой проверки (report_check.json набрана руками): каждое названное ниже сверяется с json или git
RC = {r["no"]: r for r in J(H, "report_check.json")["findings"]}
PIL = J(H, "pilot_numbers.json")
long_ = [r for r in PIL["pilots"] if r["generations"] in (1000, 500)]
assert [r["generations"] for r in long_] == [1000, 500]
conf, sec = T["checks"]["confirmatory"], T["checks"]["secondary"]
diag4 = [conf["K5"], conf["K6"], sec["S1c"], sec["S1d"]]
RC_CHECKS = [
    (2, "verdict", "λ = 4 — %d и %d из 40; λ = 1/4 — %d и %d из 40" % (
        long_[0]["iso"]["4"]["solved"], long_[1]["iso"]["4"]["solved"], long_[0]["iso"]["1/4"]["solved"], long_[1]["iso"]["1/4"]["solved"])),
    (2, "finding", "(%s; %s)" % (ru(long_[0]["T"], 0), ru(long_[1]["T"], 0))),
    (6, "verdict", "разности K5, K6, S1c, S1d все отрицательны, у трёх интервал 95 % не содержит нуля"
        if all(x["diff"] < 0 for x in diag4) and sum(1 for x in diag4 if x["ci95"][1] < 0) == 3 else None),
    (7, "finding", ru(T["alpha_per_confirmatory"], 5)),
    (8, "verdict", "K1 %s и K5 %s; K2 %s и K6 %s" % tuple(ru(conf[k]["diff"], sign=True) for k in ("K1", "K5", "K2", "K6"))),
    (9, "verdict", "части в ветке с %s UTC, генератор закоммичен в %s UTC" % (utc(FIRST_PART_COMMIT, "%H:%M"), utc(GEN_COMMIT))),
    (13, "finding", "баз %s, а база `iso_l1` в тесте — %s" % ("; ".join(ru(b, 2) for b in PIL["power"]["bases"]), ru(cs["iso_l1"]["solved_share"]))),
    (15, "verdict", "пять моделей" if len(new_nums["processors"]) == 5 else None),
    (16, "finding", ru(T["checks"]["positive"]["V4"]["diff"])),
    (18, "done", "сверено ключей — %d" % J(AN, "recheck.json")["compared"]),
    (19, "done", "Уровень %s %%" % ru(100.0 * (1.0 - 2.0 * T["alpha_per_confirmatory"]), 2)),
    (22, "done", "вызов скрипта на выводе теста один — в %s UTC" % raw_time),
    (22, "finding", "среди %d вызовов" % len(ACC["rows"])),
]
for no, field, want in RC_CHECKS:
    assert want is not None and want in RC[no][field], "report_check.json, находка %s, поле %s: нет «%s»" % (no, field, want)

# какие пары «проверка — статус» этого теста встречались в сценариях заглушек (поле notes в checks_report.json)
test_reg = {r["check"]: r["status"] for r in new_nums["registry"]}
assert test_reg == {"K1": "гипотеза", "K2": "подтверждено", "K5": "гипотеза", "K6": "разницы нет"}
scen_reg = {name: {k: v[0] for k, v in val["registry"].items()} for name, val in CR["notes"].items()
            if isinstance(val, dict) and "registry" in val}
assert len(scen_reg) == 5 and all(set(v) == set(test_reg) for v in scen_reg.values())
assert not any(v == test_reg for v in scen_reg.values()), "сочетание ветвей теста встречалось в сценариях: заметку переписать"
seen = {k: sorted(name.split(",")[0] for name, v in scen_reg.items() if v[k] == test_reg[k]) for k in test_reg}
UP_CHECK = "А: «различие вверх» у K2 названо с оговоркой о времени записи чтения"
assert CR["checks"][UP_CHECK] is True and "А" in seen["K2"]
assert seen["K1"] == [] and seen["K5"] == [] and seen["K6"] and seen["K2"]
hyp_at_k6 = sorted(name.split(",")[0] for name, v in scen_reg.items() if v["K6"] == "гипотеза")
assert hyp_at_k6
COVER = ("«различие» вверх у K2 было (сценарий А; отдельная проверка в `checks_report.json`); «эквивалентно» у K6 было (сценарии: %s); "
         "«не установлено» у K1 и у K5 в сценариях не встречалось — эта ветвь была у K6 (сценарии: %s); записи всех четырёх проверок пишет одна функция "
         "генератора (`registry_point`), тексты записей K1 и K5 я читал в самом отчёте" % (", ".join(seen["K6"]), ", ".join(hyp_at_k6)))

notes = [
    "**Что я видел до разбора.** Из вывода теста до задания разбора я читал список файлов частей, `steps.txt` частей (коды и секунды шагов) "
    "и вывод `tools/raw_status.py` (белый список полей) — как записано в PREREG §4 (правило повтора сбойной части). Скрипт `tools/raw_status.py` "
    "на выводе теста вызывался один раз, в %s UTC (поле `runs_raw_status_py` в `pre_analysis_access.json`): он открывает `runs_part*.json` "
    "и печатает поля белого списка. Помимо этого вызова содержимое `runs_part*.json` и `log.txt` частей до разбора не читалось. Основание: поиск по "
    "транскрипту сессии (`pre_analysis_access.json`) — %d вызовов инструментов с путями вывода теста от регистрации до конца задания разбора; "
    "имена этих файлов встречаются в коде генератора и его проверки, в отладке на выдуманных числах в отдельной копии, в вызове `raw_status.py`, "
    "в самом поиске и в тексте записи `journal/DECISIONS.md` (08.12.2026, 05:13 UTC)." % (raw_time, len(ACC["rows"])),

    "**Генератор отчёта** написан после регистрации и закоммичен до задания разбора (`%s`, %s UTC; задание разбора началось в %s UTC). "
    "Сырой вывод частей к этому времени уже лежал в ветке (первая часть — с %s UTC); помимо вызова `raw_status.py` (заметка выше) он не читался. "
    "В прежней редакции этой заметки стояло «до данных» — это неточно, верно «до разбора» (ERRORS № 369). До разбора генератор проверяли на заглушках "
    "с выдуманными числами: %d проверки из %d, мутантов генератора поймано %d из %d (файлы — в коммите `%s`). **После разбора генератор правился** — "
    "по находкам независимой проверки черновика (таблица ниже) и под пост-хок задание: тексты и оговорки, число знаков после запятой, столбец «хоть раз», "
    "блок §4, сверки с `pilot_numbers.json` и с выводом пост-хок задания. Ветви реестра, статусы, веса, строки PREREG, исходы ожиданий и счёт Брайера "
    "в `report_numbers.json` при этом те же, что в черновике коммита `%s` (сверяет `make_notes.py`). Новая версия проверена на заглушках: "
    "%d проверок из %d (`checks_report.json`), мутантов генератора поймано %d из %d (`checks_report_mutants.json`, запускатель — `mutants_report.py`). "
    "В первом прогоне мутантов поймано %d из %d (`checks_report_mutants_run1.json`): выжил мутант «абзац §5 о точке 1 пишет „провал есть“ при любых "
    "интервалах» — проверка смотрела строку §1 и не смотрела абзац §5; проверка усилена, прогон повторён. Проверкой на заглушках не покрыты строка §2 "
    "о правках генератора после разбора и фраза §9 о сетке баз расчёта мощности: их я читаю в самом отчёте. Сочетание ветвей этого теста "
    "(K1 и K5 — «не установлено», K2 — «различие» вверх, K6 — «эквивалентно») среди сценариев заглушек не встречалось (поле `notes` в `checks_report.json`); "
    "по отдельности: %s. Формат логов частей в заглушке писала сама проверка, а не раннер; на выводе раннера "
    "генератор первой версии отработал с первого запуска, код 0." % (
        GEN_COMMIT, utc(GEN_COMMIT), an_start[11:19], utc(FIRST_PART_COMMIT, "%H:%M"), old_cr["passed"], old_cr["total"], old_mu["caught"], old_mu["total"],
        GEN_COMMIT, DRAFT_COMMIT, CR["passed"], CR["total"], MU["caught"], MU["total"], MU1["caught"], MU1["total"], COVER),

    "**K6 — у границы правила.** Нижний край интервала вердикта K6 — %s при границе %s (`outcome.json`, `labels.K6.ci_tost`): запас до границы — "
    "%s (§1). При T − 50, при T + 50 и без сида 100000 ярлык тот же (§4). По второму чтению меры («хоть раз», пост-хок, §4) интервал вердикта "
    "%s…%s выходит за границу, и ярлык — «%s». Устойчивость к другому набору сидов не проверялась. Статус «разницы нет» и вес "
    "поставлены по правилу, записанному до данных (PREREG §6), для меры регистрации — итога прогона; запас до границы и пост-хок чтение вписаны "
    "в запись реестра (§6). Вопрос «как записать K6» вынесен совету (§11)." % (
        ru(k6["ci_tost"][0]), ru(-margin, 2), ru(reserve), ru(k6e["ci_tost"][0]), ru(k6e["ci_tost"][1], sign=True), k6e["verdict"]),

    "**Пост-хок чтение таблиц §5** (после данных; вердиктов не меняет, в реестр не идёт). У `iso` доля по семи точкам орбиты не монотонна ни в одну "
    "сторону от точки 1: %s. Медиана сдвига ρ за прогон положительна в точках %s и отрицательна в точках %s. Ярлык правила есть у двух из шести "
    "сравнений с точкой 1 (K1, K2); остальные четыре — вторичные, без ярлыка. Форму кривой по этим числам вердиктом не читаю; объяснение не проверялось; "
    "опыт о точке 1 — КВ-8 описи, ставится по слову автора." % (
        "; ".join("%s — %s" % (p, ru(cs[c]["solved_share"])) for p, c in PTS), join(pos), join(neg)),

    "**Пост-хок задание `orbit01_posthoc_ever`** поставлено после чтения результатов теста — по находке 1 независимой проверки черновика: название меры "
    "(«дошедших до T за 250 поколений») допускает второе чтение — «хоть раз был не ниже T на записанном поколении», а регистрация определила меру как итог "
    "прогона (ERRORS № 369). Скрипт `posthoc_ever.py` в список регистрации не входит; функцию вердикта он берёт из `analyze_orbit.py` и считает те же "
    "проверки по обоим чтениям. До пуша задания скрипт прошёл в сессии проверку с известным ответом на выдуманных числах (по транскрипту сессии: 05:36 UTC, "
    "10 из 10 — подложенные 7 и 3 прогона «был не ниже T и закончил ниже» найдены, порча входа даёт код 1); тот же приём стоит в сценарии Е "
    "`checks_report.py`. На раннере самопроверка скрипта сверила %d ключей по мере регистрации с `test.json`: расхождений %d. Прогонов, которые были "
    "не ниже T на записанном поколении и закончили ниже, у `diag` по пяти точкам орбиты — от %d до %d из 400, у `iso` по семи точкам — от %d до %d. "
    "Вердиктов опыта задание не меняет (CLAUDE.md, пункт 3: пост-хок анализ записывается и вердикт не меняет)." % (
        P["self_check"]["compared"], len(P["self_check"]["mismatches"]),
        min(dips[c] for c in dips if c.startswith("diag_l")), max(dips[c] for c in dips if c.startswith("diag_l")),
        min(dips[c] for _, c in PTS), max(dips[c] for _, c in PTS)),

    "**Сверка чисел.** После сборки отчёта запускается `tools/ledger.py audit` по тексту отчёта и файлам данных; первая строка его вывода — "
    "в `report_audit.txt`. Числа, которых в данных нет, аудит называет «не найдено»; условие — ни одного такого. Большую часть совпадений аудит "
    "помечает как неинформативные: чисел в файлах данных так много, что совпадение по значению слабо отличает верное число от случайного. Поэтому "
    "опора чисел отчёта — не аудит, а то, что их печатает скрипт из json (`make_report.py`; заметки — `make_notes.py`), и сверка вторым способом "
    "на заглушках (`checks_report.json`). Таблицу независимой проверки (`report_check.json`) я набирал руками; %d её чисел и перечней "
    "`make_notes.py` сверяет с json и с временем коммитов, номера строк PREREG в ней — нет." % len(RC_CHECKS),
]
json.dump({"notes": notes, "made_by": REL + "/make_notes.py"}, open(os.path.join(H, "report_notes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("заметок %d; проверка генератора %d из %d; мутантов %d из %d" % (len(notes), CR["passed"], CR["total"], MU["caught"], MU["total"]))
